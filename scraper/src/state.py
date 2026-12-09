from __future__ import annotations

import datetime as dt
from pathlib import Path

from .atomic_json import AtomicJsonError, atomic_write_json, load_json_object


class StateStore:
    """按 uid 记录已见过的 mid，JSON 文件持久化，原子写。

    结构：{"accounts": {uid: {"mids": [最新在前], "last_poll": iso}}}
    """

    def __init__(
        self,
        path: str | Path,
        keep_per_account: int = 200,
        *,
        read_only: bool = False,
    ) -> None:
        self._path = Path(path)
        self._keep = keep_per_account
        # 单源一次就返回很多条时（微博账号池一次约 380 条）按源放大保留数，见 ensure_capacity
        self._min_keep: dict[str, int] = {}
        self._read_only = read_only
        self._accounts: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        data = load_json_object(self._path, default={"accounts": {}})
        accounts = data.get("accounts", {})
        if not isinstance(accounts, dict):
            raise AtomicJsonError(f"state accounts must be an object: {self._path}")
        self._accounts = accounts

    def has_account(self, uid: str) -> bool:
        return uid in self._accounts

    def is_seen(self, uid: str, mid: str) -> bool:
        entry = self._accounts.get(uid)
        return bool(entry) and mid in entry.get("mids", [])

    def last_poll(self, uid: str) -> dt.datetime | None:
        """上次成功抓取的时间。用于按源判断是否到点（微博每天一次，新闻站每小时）。"""
        entry = self._accounts.get(uid)
        raw = entry.get("last_poll", "") if isinstance(entry, dict) else ""
        if not raw or not isinstance(raw, str):
            return None
        try:
            parsed = dt.datetime.fromisoformat(raw)
        except ValueError:
            return None
        # 旧数据可能是不带时区的时间串；调用方拿它和 UTC aware 时间相减，统一按 UTC 处理
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.UTC)
        return parsed

    def ensure_capacity(self, uid: str, count: int) -> None:
        """保证这个源至少保留 count 个已见 mid。

        保留数小于一次抓到的条数时，最旧的那些会被挤出去，下一轮又被当成新条目重复处理、重复入档。
        """
        self._min_keep[uid] = max(self._min_keep.get(uid, 0), count)

    def mark_seen(self, uid: str, mids: list[str], *, last_poll: str = "") -> None:
        entry = self._accounts.setdefault(uid, {"mids": []})
        existing = entry.get("mids", [])
        fresh = [mid for mid in mids if mid not in existing]
        keep = max(self._keep, self._min_keep.get(uid, 0))
        entry["mids"] = (fresh + existing)[:keep]
        if last_poll:
            entry["last_poll"] = last_poll

    def save(self) -> None:
        if self._read_only:
            return
        atomic_write_json(self._path, {"accounts": self._accounts})
