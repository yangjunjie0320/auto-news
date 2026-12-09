"""每次定时抓取微博之后的简报卡片：列出这次新收录的博主微博。

微博账号池每天北京时间 6、14、22 点各抓一次（sources.yaml），每次抓完发一张，
让群里不用等到 22:00 日报就能看到博主在说什么。日报里的「博主观点」另按
上期到本期的入库时间合并、去重，见 runner.weibo_window。

只列标题和链接，不调 LLM：分类器在入库时已经给每条微博写好了中文标题。
"""

from __future__ import annotations

import datetime as dt
import logging

from ..archive import CN_TZ, DigestRecord, DigestStore
from ..config import Settings
from .runner import Publisher

logger = logging.getLogger(__name__)

# 飞书卡片有大小上限；一次抓取正常是几十条，超出的去网站看
MAX_BRIEF_ITEMS = 30


def _author(record: DigestRecord) -> str:
    _, _, author = record.source.partition("·")
    return author.strip() or record.source


def _link_text(text: str) -> str:
    # 方括号会打断 Markdown 链接
    return " ".join(text.split()).replace("[", "【").replace("]", "】")


def build_brief_card(
    records: list[DigestRecord], started_at: dt.datetime, *, site_url: str = ""
) -> dict | None:
    """没有新收录的微博时返回 None，不发空卡片。"""
    if not records:
        return None
    local = started_at.astimezone(CN_TZ)
    title = f"微博博主观点 · {local.month}月{local.day}日 {local:%H:%M}"
    ordered = sorted(records, key=lambda r: r.created_at, reverse=True)
    lines = []
    for record in ordered[:MAX_BRIEF_ITEMS]:
        posted = record.created_at.astimezone(CN_TZ).strftime("%H:%M")
        text = _link_text(record.title)
        item = f"[{text}]({record.url})" if record.url else text
        lines.append(f"- **@{_author(record)}** {posted}：{item}")
    elements: list[dict] = [{"tag": "markdown", "content": "\n".join(lines)}]
    rest = len(ordered) - MAX_BRIEF_ITEMS
    footer = f"本次新收录 {len(ordered)} 条"
    if rest > 0:
        footer += f"，另有 {rest} 条未列出"
    if site_url:
        footer += f"，全部见[网站]({site_url})"
    elements.append({"tag": "markdown", "content": f"<font color='grey'>{footer}</font>"})
    return {
        "schema": "2.0",
        "header": {"title": {"tag": "plain_text", "content": title}, "template": "orange"},
        "body": {"elements": elements},
    }


def make_brief_hook(settings: Settings, publisher: Publisher):
    """给 Monitor 的 on_scheduled_done：只对微博源发简报。"""

    async def hook(fetcher, started_at: dt.datetime) -> None:
        if getattr(fetcher, "kind", "web") != "weibo":
            return
        records = DigestStore(settings.digest_dir).load_window(
            started_at, dt.datetime.now(dt.UTC), kind="weibo"
        )
        card = build_brief_card(records, started_at, site_url=settings.report_site_url)
        if card is None:
            logger.info("weibo brief: nothing new from %s, not sent", fetcher.key)
            return
        chat_id = settings.weibo_brief_chat_id.strip()
        if await publisher.send_card(card, chat_id=chat_id):
            logger.info("weibo brief sent: source=%s items=%d", fetcher.key, len(records))
        else:
            logger.error("weibo brief send failed: source=%s items=%d", fetcher.key, len(records))

    return hook
