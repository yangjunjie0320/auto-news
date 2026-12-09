"""日报编排与调度。

每天 report_send_time（北京时间）生成当天日报：两篇文档 + 一张群卡片。
state/report.json 按天记录已建好的文档链接和卡片是否已发，所以重启、重跑、
中途失败后再跑都不会重复建文档或重复发卡片。
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
from pathlib import Path
from typing import Protocol

import httpx

from ..archive import CN_TZ, DigestStore
from ..atomic_json import atomic_write_json, load_json_object
from ..config import Settings
from .build import Report, build_sections, fallback_highlights
from .card import build_doc_link_card, build_quiet_card, build_report_card
from .doc import Lang, doc_outline, doc_title, outline_to_markdown, publish_doc
from .intro import write_highlights
from .weibo import attach_pool_quotes, posts_from_records

logger = logging.getLogger(__name__)

_KEEP_DAYS = 30
# 进程在发送时刻之后才启动（例如刚好重启），这个窗口内仍补发当天日报；
# 超过窗口就不补了，避免半夜收到一份迟到的日报。
_CATCH_UP = dt.timedelta(hours=2)
_SEND_ATTEMPTS = 3


class Publisher(Protocol):
    async def publish_doc(self, title: str, outline: list) -> str | None: ...
    async def send_card(self, card: dict, chat_id: str = "") -> bool: ...


class FeishuPublisher:
    """真实的飞书发布。lark SDK 是同步的，放进线程池调用。"""

    def __init__(self, settings: Settings) -> None:
        import lark_oapi as lark

        if not settings.feishu_app_id or not settings.feishu_app_secret:
            raise RuntimeError("feishu_app_id and feishu_app_secret must be configured")
        if not settings.report_chat_id:
            raise RuntimeError("report_chat_id must be configured")
        self._settings = settings
        self._client = (
            lark.Client.builder()
            .app_id(settings.feishu_app_id)
            .app_secret(settings.feishu_app_secret)
            .build()
        )

    async def publish_doc(self, title: str, outline: list) -> str | None:
        loop = asyncio.get_running_loop()
        try:
            return await loop.run_in_executor(
                None,
                lambda: publish_doc(
                    self._client,
                    title,
                    outline,
                    folder_token=self._settings.report_doc_folder_token,
                    domain=self._settings.report_doc_domain,
                ),
            )
        except Exception:
            logger.exception("report doc publish failed: %s", title)
            return None

    async def send_card(self, card: dict, chat_id: str = "") -> bool:
        """发到 chat_id；空则发到 report_chat_id。"""
        from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody

        request = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(
                CreateMessageRequestBody.builder()
                .receive_id(chat_id or self._settings.report_chat_id)
                .msg_type("interactive")
                .content(json.dumps(card, ensure_ascii=False))
                .build()
            )
            .build()
        )
        loop = asyncio.get_running_loop()
        for attempt in range(1, _SEND_ATTEMPTS + 1):
            try:
                response = await loop.run_in_executor(
                    None, lambda: self._client.im.v1.message.create(request)
                )
                if response.success():
                    return True
                logger.warning(
                    "report card send failed (attempt %d): chat=%s code=%s msg=%s",
                    attempt,
                    chat_id or self._settings.report_chat_id,
                    response.code,
                    response.msg,
                )
            except Exception:
                logger.exception("report card send crashed (attempt %d)", attempt)
            if attempt < _SEND_ATTEMPTS:
                await asyncio.sleep(2**attempt)
        return False


class DryRunPublisher:
    """--dry-run：把文档和卡片打印成 Markdown/JSON，不调飞书。"""

    async def publish_doc(self, title: str, outline: list) -> str | None:
        print(outline_to_markdown(title, outline))
        return f"https://example.invalid/dry-run/{title}"

    async def send_card(self, card: dict, chat_id: str = "") -> bool:
        if chat_id:
            print(f"--- card to {chat_id} ---")
        print(json.dumps(card, ensure_ascii=False, indent=1))
        return True


class ReportState:
    """{"days": {"2026-11-29": {"zh_url": "...", "en_url": "...", "card_sent": true,
    "count": 8, "doc_card_sent": true}}}"""

    def __init__(self, path: str | Path, *, read_only: bool = False) -> None:
        self._path = Path(path)
        self._read_only = read_only
        data = load_json_object(self._path, default={"days": {}})
        days = data.get("days", {})
        self._days: dict[str, dict] = days if isinstance(days, dict) else {}

    def get(self, day: dt.date) -> dict:
        return self._days.setdefault(day.isoformat(), {})

    def save(self) -> None:
        if self._read_only:
            return
        keep = sorted(self._days)[-_KEEP_DAYS:]
        self._days = {k: self._days[k] for k in keep}
        atomic_write_json(self._path, {"days": self._days})


def weibo_window(day: dt.date, send_time: str) -> tuple[dt.datetime, dt.datetime]:
    """这一期日报收哪段时间入库的微博：上一期发送时刻到本期发送时刻（北京时间）。

    按入库时间而不是发帖日期：22 点那次抓取在日报之后才入库，发帖日期却是当天，
    按发帖日期分的话这些微博永远进不了任何一期。
    """
    hour, _, minute = send_time.partition(":")
    end = dt.datetime(day.year, day.month, day.day, int(hour), int(minute), tzinfo=CN_TZ)
    return end - dt.timedelta(days=1), end


async def build_report(
    day: dt.date, settings: Settings, http_client: httpx.AsyncClient | None
) -> Report:
    store = DigestStore(settings.digest_dir)
    # 新闻仍按发帖日期收当天；微博按上期到本期的入库时间收，见 weibo_window
    records = store.load_day(day)
    report = Report(day=day, sections=build_sections(records))
    if not report.items:
        return report
    highlights = None
    if http_client is not None:
        start, end = weibo_window(day, settings.report_send_time)
        weibo_records = store.load_window(start, end, kind="weibo")
        # 先挂博主观点：新事件也是条目，看点要能选到它
        await attach_pool_quotes(report, posts_from_records(weibo_records), settings, http_client)
        highlights = await write_highlights(report, settings, http_client)
    if highlights is None:
        logger.info("report highlights fall back to section leads")
        highlights = fallback_highlights(report)
    report.highlights_zh, report.highlights_en = highlights
    return report


async def run_report(
    day: dt.date,
    settings: Settings,
    http_client: httpx.AsyncClient | None,
    publisher: Publisher,
    state: ReportState,
) -> Report:
    entry = state.get(day)
    if entry.get("card_sent"):
        # 主卡片已发，只可能还差文档链接卡片：用已存的链接补发，不重建日报
        await _send_doc_link_card(day, settings, publisher, state, entry)
        logger.info("report for %s already sent, skipping", day)
        return Report(day=day, sections=[])

    report = await build_report(day, settings, http_client)
    if not report.items:
        if await publisher.send_card(build_quiet_card(report)):
            entry["card_sent"] = True
            state.save()
        return report

    # 文档逐篇建，建好一篇就落盘，失败重跑时不会再建一篇重复的
    langs: list[Lang] = ["zh", "en"] if report.english_items else ["zh"]
    for lang in langs:
        key = f"{lang}_url"
        if entry.get(key):
            continue
        outline = doc_outline(report, lang, site_url=settings.report_site_url)
        url = await publisher.publish_doc(doc_title(report, lang), outline)
        if url:
            entry[key] = url
            state.save()

    card = build_report_card(report, entry.get("zh_url", ""), entry.get("en_url", ""))
    if await publisher.send_card(card):
        entry["card_sent"] = True
        entry["count"] = report.count
        state.save()
        await _send_doc_link_card(day, settings, publisher, state, entry)
        logger.info(
            "report card delivered via %s: day=%s items=%d english=%d",
            type(publisher).__name__,
            day,
            report.count,
            len(report.english_items),
        )
    else:
        logger.error("report card send failed: day=%s, will retry on next run", day)
    return report


async def _send_doc_link_card(
    day: dt.date, settings: Settings, publisher: Publisher, state: ReportState, entry: dict
) -> None:
    """文档链接卡片单独发到 report_doc_chat_id。失败不影响主卡片，下次运行补发。"""
    chat_id = settings.report_doc_chat_id.strip()
    if not chat_id or entry.get("doc_card_sent") or not entry.get("zh_url"):
        return
    card = build_doc_link_card(
        day, entry["zh_url"], entry.get("en_url", ""), int(entry.get("count", 0))
    )
    if await publisher.send_card(card, chat_id=chat_id):
        entry["doc_card_sent"] = True
        state.save()
        logger.info("report doc card sent to %s", chat_id)
    else:
        logger.error("report doc card send failed: chat=%s", chat_id)


def next_run(now: dt.datetime, send_time: str) -> dt.datetime:
    """下一个发送时刻（北京时间）。"""
    hour, _, minute = send_time.partition(":")
    local = now.astimezone(CN_TZ)
    target = local.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if target <= local:
        target += dt.timedelta(days=1)
    return target


def catch_up_day(now: dt.datetime, send_time: str) -> dt.date | None:
    """启动时若刚错过今天的发送时刻（窗口内），返回需要补发的日期。"""
    hour, _, minute = send_time.partition(":")
    local = now.astimezone(CN_TZ)
    today_target = local.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if today_target <= local <= today_target + _CATCH_UP:
        return local.date()
    return None


class ReportScheduler:
    """与抓取轮询并行跑在同一个事件循环里。"""

    def __init__(
        self, settings: Settings, http_client: httpx.AsyncClient, publisher: Publisher
    ) -> None:
        self._settings = settings
        self._http = http_client
        self._publisher = publisher

    async def _run_day(self, day: dt.date) -> None:
        try:
            state = ReportState(self._settings.report_state_file)
            await run_report(day, self._settings, self._http, self._publisher, state)
        except Exception:
            logger.exception("report run failed for %s", day)

    async def run_forever(self) -> None:
        missed = catch_up_day(dt.datetime.now(dt.UTC), self._settings.report_send_time)
        if missed is not None:
            logger.info("catching up report for %s", missed)
            await self._run_day(missed)
        while True:
            now = dt.datetime.now(dt.UTC)
            target = next_run(now, self._settings.report_send_time)
            delay = (target - now.astimezone(CN_TZ)).total_seconds()
            logger.info("next report at %s (in %.0fs)", target.isoformat(), delay)
            await asyncio.sleep(max(delay, 1))
            await self._run_day(target.date())
