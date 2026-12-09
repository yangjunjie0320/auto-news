import datetime as dt
import stat

import pytest

from src.atomic_json import AtomicJsonError
from src.state import StateStore


def test_roundtrip(tmp_path):
    path = tmp_path / "seen.json"
    store = StateStore(path, keep_per_account=200)
    assert not store.has_account("1")

    store.mark_seen("1", ["m1", "m2"], last_poll="2026-07-02T00:00:00")
    store.save()

    reloaded = StateStore(path)
    assert reloaded.has_account("1")
    assert reloaded.is_seen("1", "m1")
    assert reloaded.is_seen("1", "m2")
    assert not reloaded.is_seen("1", "m3")


def test_keep_limit_evicts_oldest(tmp_path):
    store = StateStore(tmp_path / "seen.json", keep_per_account=3)
    store.mark_seen("1", ["a", "b", "c"])
    store.mark_seen("1", ["d", "e"])
    assert store.is_seen("1", "d")
    assert store.is_seen("1", "e")
    assert store.is_seen("1", "a")
    assert not store.is_seen("1", "b")  # 最老的被挤出
    assert not store.is_seen("1", "c")


def test_mark_seen_dedupes(tmp_path):
    store = StateStore(tmp_path / "seen.json", keep_per_account=5)
    store.mark_seen("1", ["a", "b"])
    store.mark_seen("1", ["b", "c"])
    store.mark_seen("1", [])  # 只刷 last_poll 的空调用不应清空
    assert store.is_seen("1", "a")
    assert store.is_seen("1", "b")
    assert store.is_seen("1", "c")


def test_corrupt_file_fails_without_overwriting(tmp_path):
    path = tmp_path / "seen.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(AtomicJsonError, match="invalid JSON"):
        StateStore(path)
    assert path.read_text(encoding="utf-8") == "{not json"


def test_read_only_store_never_writes(tmp_path):
    path = tmp_path / "seen.json"
    store = StateStore(path, read_only=True)
    store.mark_seen("1", ["a"], last_poll="2026-07-11T00:00:00")
    assert store.is_seen("1", "a")
    store.save()
    assert not path.exists()


def test_state_file_is_private(tmp_path):
    path = tmp_path / "state" / "seen.json"
    store = StateStore(path)
    store.mark_seen("1", ["a"])
    store.save()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


# last_poll 曾经引用不存在的 self._data，test_monitor 用假 StateStore 没覆盖到，
# 上线第一轮遇到配了 interval 的微博源就整轮崩溃。这里直接测真实实现。
def test_last_poll_missing_account_is_none(tmp_path):
    store = StateStore(tmp_path / "seen.json")
    assert store.last_poll("nope") is None


def test_last_poll_roundtrip_aware(tmp_path):
    path = tmp_path / "seen.json"
    store = StateStore(path)
    store.mark_seen("weibo-pool", [], last_poll="2026-11-28T15:35:20+00:00")
    store.save()
    got = StateStore(path).last_poll("weibo-pool")
    assert got == dt.datetime(2026, 11, 28, 15, 35, 20, tzinfo=dt.UTC)


def test_last_poll_naive_is_treated_as_utc(tmp_path):
    store = StateStore(tmp_path / "seen.json")
    store.mark_seen("1", [], last_poll="2026-07-02T00:00:00")
    got = store.last_poll("1")
    assert got is not None and got.tzinfo is not None
    # 能和 aware 的当前时间相减，不抛 TypeError
    assert (dt.datetime.now(dt.UTC) - got).total_seconds() > 0


def test_last_poll_garbage_is_none(tmp_path):
    store = StateStore(tmp_path / "seen.json")
    store.mark_seen("1", [], last_poll="not-a-time")
    assert store.last_poll("1") is None


def test_ensure_capacity_keeps_a_whole_fetch(tmp_path):
    """微博一次抓 380 条而保留数只有 300 时，挤出去的旧帖下一轮会被当成新条目重复入档。"""
    store = StateStore(tmp_path / "seen.json", keep_per_account=3)
    store.ensure_capacity("weibo-pool", 5)
    store.mark_seen("weibo-pool", ["a", "b", "c", "d", "e"])
    assert all(store.is_seen("weibo-pool", m) for m in "abcde")
    # 其他源不受影响
    store.mark_seen("other", ["a", "b", "c", "d"])
    assert not store.is_seen("other", "d")
