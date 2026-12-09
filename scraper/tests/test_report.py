import datetime as dt
import json
import re

import pytest

from src.archive import DigestRecord, DigestStore
from src.config import Settings
from src.report.build import Report, build_sections, fallback_highlights
from src.report.card import build_quiet_card, build_report_card
from src.report.doc import doc_outline, doc_title, outline_to_markdown
from src.report.intro import parse_highlights
from src.report.runner import ReportState, catch_up_day, next_run, run_report

DAY = dt.date(2026, 11, 29)
_CJK = re.compile(r"[一-鿿]")


def _rec(mid, label, *, hour=10, en=True, source="易车·易车原创", title=None):
    return DigestRecord(
        mid=mid,
        source=source,
        title=title or f"中文标题{mid}",
        summary="- 第一条要点\n- 第二条要点",
        label=label,
        url=f"https://example.com/{mid}",
        # 北京时间 = UTC+8，hour 是北京时间
        created_at=dt.datetime(2026, 11, 29, hour - 8, 0, tzinfo=dt.UTC),
        title_en=f"English title {mid}" if en else "",
        summary_en="- First point.\n- Second point." if en else "",
    )


def _report(records):
    report = Report(day=DAY, sections=build_sections(records))
    report.highlights_zh, report.highlights_en = fallback_highlights(report)
    return report


def test_sections_follow_fixed_order_and_skip_empty():
    records = [
        _rec("a", "产品发布"),
        _rec("b", "车圈热点"),
        _rec("c", "未知分类"),
        _rec("d", "市场数据"),
    ]
    names = [s.name_zh for s in build_sections(records)]
    assert names == ["车圈热点", "市场数据", "产品发布", "其他"]


def test_items_newest_first_within_section():
    records = [_rec("early", "产品发布", hour=9), _rec("late", "产品发布", hour=21)]
    items = build_sections(records)[0].items
    assert [i.mid for i in items] == ["late", "early"]
    assert items[0].time == "21:00"


def test_site_names_map_to_english():
    records = [
        _rec("a", "产品发布", source="汽车之家·上市新车"),
        _rec("b", "产品发布", source="微博·某博主"),
    ]
    items = build_sections(records)[0].items
    assert {(i.site_zh, i.site_en) for i in items} == {("汽车之家", "Autohome"), ("微博", "Weibo")}


def test_english_doc_excludes_untranslated_and_has_no_chinese():
    report = _report([_rec("a", "产品发布"), _rec("b", "产品发布", en=False)])
    outline = doc_outline(report, "en")
    text = "\n".join(line.text for line in outline)
    assert "English title a" in text
    assert "中文标题b" not in text
    assert not _CJK.search(text)
    assert "1 story from 1 source (Yiche)" in text


def test_chinese_doc_has_all_items_and_end_marker():
    report = _report([_rec("a", "产品发布"), _rec("b", "市场数据", en=False)])
    outline = doc_outline(report, "zh")
    text = "\n".join(line.text for line in outline)
    assert "中文标题a" in text and "中文标题b" in text
    assert "本期完" in text
    assert "产品发布（1）" in text and "市场数据（1）" in text


def test_titles_link_to_original():
    report = _report([_rec("a", "产品发布")])
    h3 = [line for line in doc_outline(report, "zh") if line.kind == "h3"]
    assert h3[0].runs[0][1] == "https://example.com/a"


def test_doc_titles():
    report = _report([])
    assert doc_title(report, "zh") == "2026-11-29 汽车资讯日报"
    assert doc_title(report, "en") == "China Auto Daily — Nov 29, 2026"


def test_markdown_render_for_dry_run():
    report = _report([_rec("a", "产品发布")])
    md = outline_to_markdown("T", doc_outline(report, "zh"))
    assert md.startswith("# T")
    assert "### [中文标题a](https://example.com/a)" in md
    assert "1. 中文标题a" in md  # 兜底看点


def test_card_has_highlights_and_both_links():
    report = _report([_rec("a", "产品发布")])
    card = build_report_card(report, "https://zh", "https://en")
    body = json.dumps(card, ensure_ascii=False)
    assert card["schema"] == "2.0"
    assert "今日看点" in body
    assert "[中文版日报](https://zh)" in body and "[English edition](https://en)" in body


def test_card_omits_missing_links():
    report = _report([_rec("a", "产品发布")])
    body = json.dumps(build_report_card(report, "https://zh", ""), ensure_ascii=False)
    assert "English edition" not in body


def test_quiet_card():
    body = json.dumps(build_quiet_card(_report([])), ensure_ascii=False)
    assert "今日安静" in body


@pytest.mark.parametrize(
    ("data", "ok"),
    [
        ({"zh": ["一", "二"], "en": ["One.", "Two."]}, True),
        ({"zh": ["一", "二"], "en": ["One."]}, False),  # 条数不一致
        ({"zh": ["一"], "en": ["含中文"]}, False),  # 英文混入汉字
        ({"zh": [], "en": []}, False),
        ({"zh": "一", "en": "One"}, False),
    ],
)
def test_parse_highlights(data, ok):
    assert (parse_highlights(data) is not None) is ok


def test_next_run_and_catch_up():
    # 北京时间 21:00 → 当天 22:00
    now = dt.datetime(2026, 11, 29, 13, 0, tzinfo=dt.UTC)
    assert next_run(now, "22:00").isoformat() == "2026-11-29T22:00:00+08:00"
    assert catch_up_day(now, "22:00") is None
    # 北京时间 22:30：今天的已过 → 明天 22:00，且在补发窗口内
    now = dt.datetime(2026, 11, 29, 14, 30, tzinfo=dt.UTC)
    assert next_run(now, "22:00").isoformat() == "2026-11-30T22:00:00+08:00"
    assert catch_up_day(now, "22:00") == DAY
    # 北京时间次日 01:00：超出窗口，不补
    now = dt.datetime(2026, 11, 29, 17, 0, tzinfo=dt.UTC)
    assert catch_up_day(now, "22:00") is None


class FakePublisher:
    def __init__(self, *, fail_docs=(), card_ok=True):
        self.docs: list[str] = []
        self.cards: list[dict] = []
        self.fail_docs = set(fail_docs)
        self.card_ok = card_ok
        self.doc_cards: list[tuple[str, dict]] = []
        self.doc_card_ok = True

    async def publish_doc(self, title, outline):
        if title in self.fail_docs:
            return None
        self.docs.append(title)
        return f"https://doc/{len(self.docs)}"

    async def send_card(self, card, chat_id=""):
        if chat_id:
            self.doc_cards.append((chat_id, card))
            return self.doc_card_ok
        self.cards.append(card)
        return self.card_ok


def _setup(tmp_path, records):
    store = DigestStore(tmp_path / "digest")
    for record in records:
        store.append(record)
    return Settings(
        digest_dir=str(tmp_path / "digest"), report_state_file=str(tmp_path / "report.json")
    )


async def test_run_report_is_idempotent(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布"), _rec("b", "市场数据")])
    pub = FakePublisher()
    # http_client=None：不调 LLM，走兜底看点
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert len(pub.docs) == 2  # 中、英各一篇，只建一次
    assert len(pub.cards) == 1


async def test_doc_failure_still_sends_card_and_retry_only_builds_missing(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布")])
    en_title = "China Auto Daily — Nov 29, 2026"
    pub = FakePublisher(fail_docs={en_title}, card_ok=False)
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert pub.docs == ["2026-11-29 汽车资讯日报"]
    assert len(pub.cards) == 1  # 卡片照发（这次发送失败）

    pub2 = FakePublisher()
    await run_report(DAY, settings, None, pub2, ReportState(settings.report_state_file))
    assert pub2.docs == [en_title]  # 中文已建好，不重复建
    assert len(pub2.cards) == 1


async def test_no_english_items_builds_only_chinese_doc(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布", en=False)])
    pub = FakePublisher()
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert pub.docs == ["2026-11-29 汽车资讯日报"]
    assert "English edition" not in json.dumps(pub.cards[0], ensure_ascii=False)


async def test_quiet_day_sends_quiet_card_once(tmp_path):
    settings = _setup(tmp_path, [])
    pub = FakePublisher()
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert pub.docs == []
    assert len(pub.cards) == 1
    assert "今日安静" in json.dumps(pub.cards[0], ensure_ascii=False)


async def test_dry_run_state_is_not_written(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布")])
    state = ReportState(settings.report_state_file, read_only=True)
    await run_report(DAY, settings, None, FakePublisher(), state)
    assert not (tmp_path / "report.json").exists()


async def test_doc_link_card_goes_to_doc_chat_once(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布"), _rec("b", "市场数据")])
    settings.report_doc_chat_id = "oc_doc"
    pub = FakePublisher()
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert len(pub.cards) == 1
    assert len(pub.doc_cards) == 1
    chat_id, card = pub.doc_cards[0]
    text = json.dumps(card, ensure_ascii=False)
    assert chat_id == "oc_doc"
    assert "11月29日 汽车资讯日报" in text
    assert "https://doc/1" in text and "共 2 条" in text


async def test_doc_link_card_failure_retried_without_resending_main_card(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布")])
    settings.report_doc_chat_id = "oc_doc"
    pub = FakePublisher()
    pub.doc_card_ok = False
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert len(pub.cards) == 1 and len(pub.doc_cards) == 1

    pub2 = FakePublisher()
    await run_report(DAY, settings, None, pub2, ReportState(settings.report_state_file))
    assert pub2.cards == [] and pub2.docs == []
    assert len(pub2.doc_cards) == 1


async def test_no_doc_chat_sends_no_doc_card(tmp_path):
    settings = _setup(tmp_path, [_rec("a", "产品发布")])
    pub = FakePublisher()
    await run_report(DAY, settings, None, pub, ReportState(settings.report_state_file))
    assert pub.doc_cards == []


def test_doc_link_card_omits_missing_count():
    from src.report.card import build_doc_link_card

    text = json.dumps(build_doc_link_card(DAY, "https://zh", "", 0), ensure_ascii=False)
    assert "共" not in text and "English" not in text


async def test_report_takes_weibo_by_archive_window(tmp_path, monkeypatch):
    """22 点那次抓取在日报之后入库：发帖日期是前一天，也要进下一期，不能漏。"""
    from src.report import runner

    cn = dt.timezone(dt.timedelta(hours=8))
    late = DigestRecord(
        kind="weibo",
        mid="late",
        source="微博·博主",
        title="昨晚的帖",
        url="https://weibo.com/1/late",
        created_at=dt.datetime(2026, 11, 28, 21, 40, tzinfo=cn),
        archived_at=dt.datetime(2026, 11, 28, 22, 8, tzinfo=cn),
    )
    early = late.model_copy(
        update={"mid": "early", "archived_at": dt.datetime(2026, 11, 28, 14, 8, tzinfo=cn)}
    )
    settings = _setup(tmp_path, [_rec("a", "产品发布"), late, early])
    seen = []

    async def fake_attach(report, posts, settings, http_client):
        seen.extend(p.mid for p in posts)

    async def fake_highlights(report, settings, http_client):
        return None

    monkeypatch.setattr(runner, "attach_pool_quotes", fake_attach)
    monkeypatch.setattr(runner, "write_highlights", fake_highlights)
    await runner.build_report(DAY, settings, object())
    assert seen == ["late"]


def test_weibo_window_is_previous_send_to_this_send():
    from src.report.runner import weibo_window

    start, end = weibo_window(DAY, "22:00")
    assert end.isoformat() == "2026-11-29T22:00:00+08:00"
    assert end - start == dt.timedelta(days=1)
