from __future__ import annotations

import datetime as dt
import json

from src.archive import DigestRecord, DigestStore


def test_load_day_accepts_legacy_lines_without_new_fields(tmp_path) -> None:
    """旧格式 JSONL（无 full_text/image_urls）必须能照常加载。"""
    legacy = {
        "kind": "web",
        "mid": "m1",
        "source": "易车",
        "title": "旧素材",
        "summary": "- 要点",
        "label": "市场数据",
        "url": "https://example.com/1",
        "created_at": "2026-08-01T10:00:00+08:00",
    }
    path = tmp_path / "2026-08-01.jsonl"
    path.write_text(json.dumps(legacy, ensure_ascii=False) + "\n", encoding="utf-8")
    records = DigestStore(tmp_path).load_day(dt.date(2026, 8, 1))
    assert len(records) == 1
    assert records[0].full_text == ""
    assert records[0].image_urls == []


def test_append_roundtrips_full_text_and_images(tmp_path) -> None:
    store = DigestStore(tmp_path)
    record = DigestRecord(
        mid="m2",
        source="易车",
        title="新素材",
        created_at=dt.datetime(2026, 8, 1, 10, 0, tzinfo=dt.timezone(dt.timedelta(hours=8))),
        full_text="完整正文",
        image_urls=["https://p.bitautoimg.com/a.jpg"],
    )
    store.append(record)
    loaded = store.load_day(dt.date(2026, 8, 1))
    assert loaded[0].full_text == "完整正文"
    assert loaded[0].image_urls == ["https://p.bitautoimg.com/a.jpg"]


CN = dt.timezone(dt.timedelta(hours=8))


def _weibo(mid, created, archived=None, kind="weibo"):
    return DigestRecord(
        kind=kind,
        mid=mid,
        source="微博·博主",
        title=f"标题{mid}",
        url=f"https://weibo.com/1/{mid}",
        created_at=created,
        archived_at=archived,
    )


def test_load_window_uses_archive_time_and_falls_back_to_created(tmp_path) -> None:
    store = DigestStore(tmp_path)
    start = dt.datetime(2026, 12, 9, 22, 0, tzinfo=CN)
    end = dt.datetime(2026, 12, 10, 22, 0, tzinfo=CN)
    # 前一天 21:30 发帖、22:05 才抓到：发帖日期是 9 日，但应进 10 日这一期
    store.append(
        _weibo(
            "late",
            dt.datetime(2026, 12, 9, 21, 30, tzinfo=CN),
            dt.datetime(2026, 12, 9, 22, 5, tzinfo=CN),
        )
    )
    # 上一期之前入库的不要
    store.append(
        _weibo(
            "old",
            dt.datetime(2026, 12, 9, 13, 0, tzinfo=CN),
            dt.datetime(2026, 12, 9, 14, 10, tzinfo=CN),
        )
    )
    # 旧格式没有 archived_at：按 created_at 判断
    store.append(_weibo("legacy", dt.datetime(2026, 12, 10, 9, 0, tzinfo=CN)))
    # 本期之后入库的不要
    store.append(
        _weibo(
            "next",
            dt.datetime(2026, 12, 10, 21, 50, tzinfo=CN),
            dt.datetime(2026, 12, 10, 22, 6, tzinfo=CN),
        )
    )
    # 新闻不在 kind=weibo 的结果里
    store.append(_weibo("news", dt.datetime(2026, 12, 10, 9, 0, tzinfo=CN), kind="web"))
    # 同一 mid 重复入档只算一次
    store.append(_weibo("legacy", dt.datetime(2026, 12, 10, 9, 0, tzinfo=CN)))

    mids = [r.mid for r in store.load_window(start, end, kind="weibo")]
    assert mids == ["late", "legacy"]
    assert {r.mid for r in store.load_window(start, end)} == {"late", "legacy", "news"}
