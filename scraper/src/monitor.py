from __future__ import annotations

import asyncio
import datetime as dt
import itertools
import logging
import math
import random
import time
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

import httpx

from .config import Settings
from .health import HealthStore, empty_cycle, utc_now
from .models import Post, PushResult
from .sources import FetchError, SourceFetcher
from .state import StateStore

logger = logging.getLogger(__name__)

CN_TZ = dt.timezone(dt.timedelta(hours=8))
# 定时源错过整点多久以内，启动时立即补跑。再久就等下一个整点，免得部署、重启后半夜抓取并发卡片。
SCHEDULE_CATCH_UP = dt.timedelta(minutes=30)

# 定时抓取完成后的回调（发简报卡片）：参数是抓取器和本次开始时间（UTC）
ScheduledHook = Callable[[Any, dt.datetime], Awaitable[None]]


class Pipeline(Protocol):
    async def process(self, post: Post) -> bool | PushResult: ...


def _slot(day: dt.date, hour: int) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, tzinfo=CN_TZ)


def next_slot(now: dt.datetime, hours: list[int]) -> dt.datetime:
    """严格晚于 now 的下一个整点（北京时间）。"""
    today = now.astimezone(CN_TZ).date()
    for offset in (0, 1):
        day = today + dt.timedelta(days=offset)
        for hour in sorted(hours):
            slot = _slot(day, hour)
            if slot > now:
                return slot
    raise ValueError(f"no schedule slot after {now} for hours={hours}")


def last_slot(now: dt.datetime, hours: list[int]) -> dt.datetime:
    """不晚于 now 的最近一个整点（北京时间）。"""
    today = now.astimezone(CN_TZ).date()
    for offset in (0, 1):
        day = today - dt.timedelta(days=offset)
        for hour in sorted(hours, reverse=True):
            slot = _slot(day, hour)
            if slot <= now:
                return slot
    raise ValueError(f"no schedule slot before {now} for hours={hours}")


def slot_gap_seconds(hours: list[int]) -> int:
    """相邻两个整点之间的最大间隔（跨午夜也算）。"""
    ordered = sorted(set(hours))
    gaps = [b - a for a, b in itertools.pairwise(ordered)]
    gaps.append(ordered[0] + 24 - ordered[-1])
    return max(gaps) * 3600


def should_catch_up(now: dt.datetime, last_poll: dt.datetime | None, hours: list[int]) -> bool:
    """最近一个整点之后还没抓过，且错过不久：启动时立即补跑。"""
    slot = last_slot(now, hours)
    missed = last_poll is None or last_poll < slot
    return missed and now - slot <= SCHEDULE_CATCH_UP


def is_stale_precise_article(
    post: Post, max_age_hours: int, *, now: dt.datetime | None = None
) -> bool:
    if not post.created_at_is_precise:
        return False
    now = now or dt.datetime.now(dt.UTC)
    return post.created_at < now - dt.timedelta(hours=max_age_hours)


class Monitor:
    """遍历数据源抓取当前列表，按 mid 去重后推送新条目。

    去重与微博版一致：StateStore 以 source key（= post.uid）为命名空间记录已见 mid。
    首次见到某源时静默播种全部条目、不推送，防冷启动刷屏。
    """

    def __init__(
        self,
        settings: Settings,
        fetchers: list[SourceFetcher],
        state: StateStore,
        pipeline: Pipeline,
        health: HealthStore,
        http_client: httpx.AsyncClient,
        *,
        on_scheduled_done: ScheduledHook | None = None,
    ) -> None:
        self._settings = settings
        self._fetchers = fetchers
        self._state = state
        self._pipeline = pipeline
        self._health = health
        self._http = http_client
        self._on_scheduled_done = on_scheduled_done
        # 定时源最近一次失败的错误；成功后清除。每小时一轮据此把状态报成 degraded
        self._scheduled_errors: dict[str, dict[str, str]] = {}

    async def run_forever(self) -> None:
        self._health.mark_starting(len(self._fetchers))
        scheduled = [
            asyncio.create_task(self.run_scheduled(f), name=f"scheduled:{f.key}")
            for f in self._fetchers
            if _is_scheduled(f)
        ]
        try:
            await self._run_hourly()
        finally:
            for task in scheduled:
                task.cancel()
            await asyncio.gather(*scheduled, return_exceptions=True)

    async def run_scheduled(self, fetcher: SourceFetcher) -> None:
        """按北京时间整点定时抓取一个源，整点后随机延迟 0 到 start_jitter_seconds 秒。"""
        hours = list(fetcher.schedule_hours)
        jitter = float(getattr(fetcher, "start_jitter_seconds", 0) or 0)
        now = dt.datetime.now(dt.UTC)
        if should_catch_up(now, self._state.last_poll(fetcher.key), hours):
            logger.info("scheduled source missed its slot, catching up: key=%s", fetcher.key)
            await self._run_scheduled_once(fetcher)
        while True:
            now = dt.datetime.now(dt.UTC)
            target = next_slot(now, hours) + dt.timedelta(seconds=random.uniform(0, jitter))
            delay = (target - now).total_seconds()
            logger.info(
                "scheduled source next run: key=%s at=%s (in %.0fs)",
                fetcher.key,
                target.astimezone(CN_TZ).isoformat(timespec="seconds"),
                delay,
            )
            await asyncio.sleep(max(delay, 1.0))
            await self._run_scheduled_once(fetcher)

    async def _run_scheduled_once(self, fetcher: SourceFetcher) -> None:
        key = fetcher.key
        started = dt.datetime.now(dt.UTC)
        try:
            new, pushed, dropped = await self._poll_source(fetcher)
        except Exception as exc:
            self._scheduled_errors[key] = _error("source", exc)
            logger.warning("scheduled source failed: key=%s error=%s", key, exc)
            return
        finally:
            self._state.save()
        self._scheduled_errors.pop(key, None)
        logger.info(
            "scheduled source done: key=%s new=%d pushed=%d dropped=%d", key, new, pushed, dropped
        )
        if self._on_scheduled_done is None:
            return
        try:
            await self._on_scheduled_done(fetcher, started)
        except Exception:
            logger.exception("scheduled source hook failed: key=%s", key)

    async def _run_hourly(self) -> None:
        while True:
            started = time.monotonic()
            try:
                summary = await self.run_cycle()
            except Exception as exc:
                logger.exception("cycle failed unexpectedly")
                summary = empty_cycle(len(self._fetchers))
                summary["failed"] = 1
                summary["last_error"] = _error("internal", exc)
                summary["internal_failed"] = True
            elapsed = time.monotonic() - started
            delay = max(self._settings.poll_interval_seconds - elapsed, 30.0)

            if _is_healthy(summary):
                self._health.write(
                    status="healthy",
                    cycle=_cycle_stats(summary),
                    next_cycle_at=utc_now() + dt.timedelta(seconds=delay),
                    last_error=None,
                    mark_healthy=True,
                )
            else:
                if summary.get("internal_failed"):
                    delay = max(delay, self._settings.upstream_error_rest_seconds)
                status = "failed" if summary.get("internal_failed") else "degraded"
                self._health.write(
                    status=status,
                    cycle=_cycle_stats(summary),
                    next_cycle_at=utc_now() + dt.timedelta(seconds=delay),
                    last_error=summary.get("last_error"),
                )
            logger.info("cycle done in %.0fs, next in %.0fs", elapsed, delay)
            await asyncio.sleep(delay)

    async def run_cycle(self, *, include_scheduled: bool = False) -> dict[str, Any]:
        """每小时一轮。include_scheduled=True（--once 手动跑）时定时源也在这一轮里抓。"""
        fetchers = list(self._fetchers)
        random.shuffle(fetchers)
        summary: dict[str, Any] = empty_cycle(len(fetchers))
        self._health.write(status="starting", cycle=_cycle_stats(summary), last_error=None)

        for index, fetcher in enumerate(fetchers):
            if _is_scheduled(fetcher) and not include_scheduled:
                # 定时源由 run_scheduled 单独负责；它上次失败时这一轮也报失败，
                # 免得故障被健康状态掩盖
                summary["skipped"] += 1
                error = self._scheduled_errors.get(fetcher.key)
                if error is not None:
                    summary["failed"] += 1
                    summary["last_error"] = error
                continue
            if not self._is_due(fetcher):
                summary["skipped"] += 1
                continue
            summary["attempted"] += 1
            try:
                new, pushed, dropped = await self._poll_source(fetcher)
                summary["succeeded"] += 1
                summary["new"] += new
                summary["pushed"] += pushed
                summary["dropped"] += dropped
            except Exception as exc:
                summary["failed"] += 1
                summary["last_error"] = _error("source", exc)
                logger.warning(
                    "source poll failed: key=%s name=%s error=%s",
                    fetcher.key,
                    fetcher.name,
                    exc,
                )
            self._state.save()
            self._health.write(
                status="starting",
                cycle=_cycle_stats(summary),
                last_error=summary.get("last_error"),
            )
            if index < len(fetchers) - 1:
                await asyncio.sleep(
                    random.uniform(
                        self._settings.source_delay_min_seconds,
                        self._settings.source_delay_max_seconds,
                    )
                )

        logger.info(
            "cycle summary: sources=%d attempted=%d succeeded=%d new=%d pushed=%d "
            "dropped=%d failed=%d",
            summary["accounts_total"],
            summary["attempted"],
            summary["succeeded"],
            summary["new"],
            summary["pushed"],
            summary["dropped"],
            summary["failed"],
        )
        return summary

    def finish_once(self, summary: dict[str, Any]) -> None:
        """为 --once 落一个终态。"""
        if _is_healthy(summary):
            self._health.write(
                status="healthy",
                cycle=_cycle_stats(summary),
                next_cycle_at=None,
                last_error=None,
                mark_healthy=True,
            )
        else:
            status = "failed" if summary.get("internal_failed") else "degraded"
            self._health.write(
                status=status,
                cycle=_cycle_stats(summary),
                next_cycle_at=None,
                last_error=summary.get("last_error"),
            )

    def _is_due(self, fetcher: SourceFetcher) -> bool:
        """按源判断是否到点。

        微博用访客 cookie，抓太勤会被限流，所以 sources.yaml 给它配了
        interval_seconds: 86400。没配的源跟着全局 poll_interval_seconds 走，
        也就是每轮都抓。
        """
        interval = getattr(fetcher, "interval_seconds", None)
        if not interval:
            return True
        last = self._state.last_poll(fetcher.key)
        if last is None:
            return True
        elapsed = (dt.datetime.now(dt.UTC) - last).total_seconds()
        if elapsed >= interval:
            return True
        logger.info(
            "source not due, skipping: key=%s elapsed=%.0fs interval=%ds",
            fetcher.key,
            elapsed,
            interval,
        )
        return False

    def _cycle_cap(self, fetcher: SourceFetcher) -> int:
        """这个源本轮最多处理多少条新条目。

        max_new_pushes_per_cycle 是按「每个轮询周期」定的防刷屏上限。隔多个周期才抓一次的源
        （微博每天一次）一次就攒了多个周期的新内容，额度按周期数放大；否则一天两三百条新微博
        只留最新 25 条，其余直接标记已读，永远进不了 digest。
        """
        cap = self._settings.max_new_pushes_per_cycle
        hours = getattr(fetcher, "schedule_hours", None)
        period = slot_gap_seconds(hours) if hours else getattr(fetcher, "interval_seconds", None)
        poll = self._settings.poll_interval_seconds
        if period and period > poll:
            cap *= math.ceil(period / poll)
        return cap

    async def _poll_source(self, fetcher: SourceFetcher) -> tuple[int, int, int]:
        key = fetcher.key
        now_iso = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        seeded = self._state.has_account(key)

        try:
            posts = await fetcher.fetch(self._http)
        except FetchError:
            raise
        except Exception as exc:  # 抓取器内部异常统一归为源失败，保留原异常
            raise FetchError(f"{key} fetch crashed: {exc}") from exc

        # 源内去重：同一 mid 只留一次
        deduped: list[Post] = []
        seen_ids: set[str] = set()
        for post in posts:
            if post.mid and post.mid not in seen_ids:
                seen_ids.add(post.mid)
                deduped.append(post)
        posts = deduped
        # 已见记录至少要装得下两次抓取的量，否则最旧的会被挤出、下一轮当成新条目重复入档
        self._state.ensure_capacity(key, 2 * len(posts))

        if not posts:
            if seeded:
                self._state.mark_seen(key, [], last_poll=now_iso)
            logger.info("no items parsed: key=%s", key)
            return 0, 0, 0

        if not seeded:
            self._state.mark_seen(key, [p.mid for p in posts], last_poll=now_iso)
            logger.info("source seeded: key=%s items=%d", key, len(posts))
            return 0, 0, 0

        # 去重（mid）是「有没有新内容」的主信号。详情页有精确发布时间时丢弃超龄
        # 文章；只有日/月粒度的上市日期不参与时效过滤。防刷屏仍靠每轮推送上限：
        # 新条目过多（列表结构突变、id 方案变化等异常）时只推最新的 cap 条。
        new_posts = [p for p in posts if not self._state.is_seen(key, p.mid)]
        discovered_count = len(new_posts)
        stale_posts = [
            post
            for post in new_posts
            if is_stale_precise_article(post, self._settings.max_article_age_hours)
        ]
        if stale_posts:
            self._state.mark_seen(key, [post.mid for post in stale_posts])
            logger.info(
                "source %s: dropped %d stale article(s) older than %dh",
                key,
                len(stale_posts),
                self._settings.max_article_age_hours,
            )
        stale_mids = {post.mid for post in stale_posts}
        new_posts = [post for post in new_posts if post.mid not in stale_mids]
        new_posts.sort(key=lambda p: p.created_at, reverse=True)
        cap = self._cycle_cap(fetcher)
        overflow = new_posts[cap:]
        new_posts = new_posts[:cap]
        if overflow:
            logger.warning(
                "source %s: new items exceed cap %d, marking %d overflow seen without push",
                key,
                cap,
                len(overflow),
            )
            self._state.mark_seen(key, [p.mid for p in overflow])

        pushed = 0
        dropped = len(stale_posts)
        # 批内按时间正序处理，归档文件里的顺序与发布顺序一致
        for post in sorted(new_posts, key=lambda p: p.created_at):
            raw_result = await self._pipeline.process(post)
            result = (
                raw_result
                if isinstance(raw_result, PushResult)
                else PushResult(handled=bool(raw_result), pushed=bool(raw_result))
            )
            if result.handled:
                pushed += int(result.pushed)
                dropped += int(result.dropped)
                self._state.mark_seen(key, [post.mid])
            else:
                logger.error("push failed, will retry next cycle: key=%s mid=%s", key, post.mid)

        self._state.mark_seen(key, [], last_poll=now_iso)
        if new_posts:
            logger.info(
                "source polled: key=%s new=%d pushed=%d dropped=%d",
                key,
                len(new_posts),
                pushed,
                dropped,
            )
        return discovered_count, pushed, dropped


def _is_scheduled(fetcher: SourceFetcher) -> bool:
    return bool(getattr(fetcher, "schedule_hours", None))


def _error(kind: str, exc: BaseException) -> dict[str, str]:
    message = " ".join(str(exc).split())[:240]
    return {"kind": kind, "message": message or type(exc).__name__}


def _cycle_stats(summary: dict[str, Any]) -> dict[str, int | bool | str]:
    return {
        "accounts_total": int(summary.get("accounts_total", 0)),
        "attempted": int(summary.get("attempted", 0)),
        "skipped": int(summary.get("skipped", 0)),
        "succeeded": int(summary.get("succeeded", 0)),
        "failed": int(summary.get("failed", 0)),
        "new": int(summary.get("new", 0)),
        "pushed": int(summary.get("pushed", 0)),
        "dropped": int(summary.get("dropped", 0)),
        "rate_limited": bool(summary.get("rate_limited", False)),
        "source_requests": int(summary.get("source_requests", 0)),
        "source": str(summary.get("source", "")),
    }


def _is_healthy(summary: dict[str, Any]) -> bool:
    # 未到抓取间隔而跳过的源（微博每天一次）不算缺席，否则一天 24 轮有 23 轮报 degraded。
    expected = int(summary.get("accounts_total", 0)) - int(summary.get("skipped", 0))
    return bool(
        summary.get("attempted") == expected
        and summary.get("succeeded") == expected
        and not summary.get("failed")
    )
