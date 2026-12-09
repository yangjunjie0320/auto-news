import datetime as dt

from src.health import empty_cycle
from src.models import Post
from src.monitor import Monitor, _cycle_stats, _is_healthy, is_stale_precise_article


def _post(created_at: dt.datetime, *, precise: bool) -> Post:
    return Post(
        uid="source",
        mid="mid",
        url="https://example.com/article",
        created_at=created_at,
        created_at_is_precise=precise,
    )


def test_only_precisely_dated_old_articles_are_stale() -> None:
    now = dt.datetime(2026, 7, 18, 12, tzinfo=dt.UTC)
    old = now - dt.timedelta(hours=73)
    recent = now - dt.timedelta(hours=71)
    assert is_stale_precise_article(_post(old, precise=True), 72, now=now)
    assert not is_stale_precise_article(_post(recent, precise=True), 72, now=now)
    assert not is_stale_precise_article(_post(old, precise=False), 72, now=now)


class _FakeState:
    """只实现 _is_due 需要的那部分。"""

    def __init__(self, last: dt.datetime | None) -> None:
        self._last = last

    def last_poll(self, uid: str) -> dt.datetime | None:
        return self._last


class _FakeFetcher:
    key = "weibo-pool"

    def __init__(self, interval: int | None) -> None:
        self.interval_seconds = interval


def _monitor_with(last: dt.datetime | None) -> Monitor:
    m = Monitor.__new__(Monitor)
    m._state = _FakeState(last)
    return m


def test_source_without_interval_is_always_due():
    assert _monitor_with(None)._is_due(_FakeFetcher(None)) is True


def test_never_polled_source_is_due():
    assert _monitor_with(None)._is_due(_FakeFetcher(86400)) is True


def test_source_within_interval_is_skipped():
    """微博每天一次：刚抓过 1 小时，本轮必须跳过，否则访客 cookie 会被限流。"""
    recent = dt.datetime.now(dt.UTC) - dt.timedelta(hours=1)
    assert _monitor_with(recent)._is_due(_FakeFetcher(86400)) is False


def test_source_past_interval_is_due():
    stale = dt.datetime.now(dt.UTC) - dt.timedelta(hours=25)
    assert _monitor_with(stale)._is_due(_FakeFetcher(86400)) is True


class _FakeSettings:
    max_new_pushes_per_cycle = 25
    poll_interval_seconds = 3600


def _monitor_with_settings() -> Monitor:
    m = Monitor.__new__(Monitor)
    m._settings = _FakeSettings()
    return m


def test_hourly_source_keeps_base_cap():
    assert _monitor_with_settings()._cycle_cap(_FakeFetcher(None)) == 25


def test_daily_source_cap_scales_with_skipped_cycles():
    """微博每天抓一次，一次攒了 24 个周期的新内容；只给 25 条会把九成直接标记已读。"""
    assert _monitor_with_settings()._cycle_cap(_FakeFetcher(86400)) == 600


def test_interval_shorter_than_poll_keeps_base_cap():
    assert _monitor_with_settings()._cycle_cap(_FakeFetcher(1800)) == 25


def _summary(*, total: int, attempted: int, skipped: int, succeeded: int, failed: int = 0):
    summary = empty_cycle(total)
    summary.update(attempted=attempted, skipped=skipped, succeeded=succeeded, failed=failed)
    return summary


def test_skipped_daily_source_does_not_degrade_health():
    """微博未到点被跳过，其余 3 个源都成功：这一轮是健康的。"""
    assert _is_healthy(_summary(total=4, attempted=3, skipped=1, succeeded=3))


def test_failed_source_is_unhealthy_even_when_others_skipped():
    assert not _is_healthy(_summary(total=4, attempted=3, skipped=1, succeeded=2, failed=1))


def test_missing_source_without_skip_is_unhealthy():
    assert not _is_healthy(_summary(total=4, attempted=3, skipped=0, succeeded=3))


def test_cycle_stats_report_skipped_sources():
    assert _cycle_stats(_summary(total=4, attempted=3, skipped=1, succeeded=3))["skipped"] == 1


# ---- 定时源（微博每天 6/14/22 点）----

from src.monitor import (  # noqa: E402
    CN_TZ,
    last_slot,
    next_slot,
    should_catch_up,
    slot_gap_seconds,
)

HOURS = [6, 14, 22]


def _cn(day: int, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(2026, 12, day, hour, minute, tzinfo=CN_TZ)


def test_next_slot_picks_following_hour_and_rolls_over_midnight():
    assert next_slot(_cn(10, 5, 59), HOURS) == _cn(10, 6)
    assert next_slot(_cn(10, 6, 0), HOURS) == _cn(10, 14)  # 严格晚于 now
    assert next_slot(_cn(10, 22, 30), HOURS) == _cn(11, 6)


def test_last_slot_looks_back_across_midnight():
    assert last_slot(_cn(10, 5, 0), HOURS) == _cn(9, 22)
    assert last_slot(_cn(10, 14, 0), HOURS) == _cn(10, 14)


def test_slot_gap_includes_wraparound():
    assert slot_gap_seconds(HOURS) == 8 * 3600
    assert slot_gap_seconds([9]) == 24 * 3600


def test_catch_up_only_shortly_after_missed_slot():
    polled_yesterday = _cn(9, 22, 5)
    assert should_catch_up(_cn(10, 6, 20), polled_yesterday, HOURS)
    # 错过太久（部署在半夜）就等下一个整点，不在半夜抓取发卡片
    assert not should_catch_up(_cn(10, 7, 0), polled_yesterday, HOURS)
    # 这个整点已经抓过
    assert not should_catch_up(_cn(10, 6, 20), _cn(10, 6, 3), HOURS)


class _ScheduledFetcher:
    key = "weibo-pool"
    kind = "weibo"
    interval_seconds = None
    schedule_hours = HOURS
    start_jitter_seconds = 600


def test_scheduled_source_cap_covers_eight_hours():
    assert _monitor_with_settings()._cycle_cap(_ScheduledFetcher()) == 25 * 8


class _NullHealth:
    def write(self, **kwargs) -> None:
        pass


class _NullState:
    def save(self) -> None:
        pass


def _hourly_monitor(fetchers) -> Monitor:
    m = Monitor.__new__(Monitor)
    m._settings = _FakeSettings()
    m._fetchers = fetchers
    m._health = _NullHealth()
    m._state = _NullState()
    m._scheduled_errors = {}
    m._on_scheduled_done = None
    return m


async def test_hourly_cycle_skips_scheduled_source_and_stays_healthy():
    m = _hourly_monitor([_ScheduledFetcher()])
    summary = await m.run_cycle()
    assert summary["skipped"] == 1 and summary["attempted"] == 0
    assert _is_healthy(summary)


async def test_failed_scheduled_source_degrades_hourly_health():
    m = _hourly_monitor([_ScheduledFetcher()])
    m._scheduled_errors["weibo-pool"] = {"kind": "source", "message": "rate limited"}
    summary = await m.run_cycle()
    assert not _is_healthy(summary)
    assert summary["last_error"]["message"] == "rate limited"


async def test_scheduled_run_records_failure_then_clears_and_calls_hook():
    m = _hourly_monitor([])
    calls = []

    async def hook(fetcher, started):
        calls.append((fetcher.key, started.tzinfo is not None))

    m._on_scheduled_done = hook
    outcomes = [RuntimeError("boom"), (5, 3, 2)]

    async def fake_poll(fetcher):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    m._poll_source = fake_poll
    await m._run_scheduled_once(_ScheduledFetcher())
    assert m._scheduled_errors["weibo-pool"]["message"] == "boom"
    assert calls == []  # 失败不发简报

    await m._run_scheduled_once(_ScheduledFetcher())
    assert "weibo-pool" not in m._scheduled_errors
    assert calls == [("weibo-pool", True)]
