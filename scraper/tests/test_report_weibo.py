import datetime as dt
import re

from src.archive import DigestRecord
from src.config import Settings
from src.report import weibo
from src.report.build import Quote, Report, ReportItem, build_sections, insert_item
from src.report.card import build_report_card
from src.report.doc import doc_outline
from src.report.weibo import (
    PoolPost,
    apply_matches,
    attach_pool_quotes,
    english_author,
    plausibly_related,
    posts_from_records,
)

DAY = dt.date(2026, 11, 29)
_CJK = re.compile(r"[一-鿿]")


def _item(mid, title, points, *, en=True):
    return ReportItem(
        mid=mid,
        url=f"https://example.com/{mid}",
        time="10:00",
        site_zh="易车",
        site_en="Yiche",
        title_zh=title,
        points_zh=points,
        title_en=f"English {mid}" if en else "",
        points_en=["Point."] if en else [],
    )


def _post(n, text, author="某博主"):
    return PoolPost(
        author=author,
        mid=f"w{n}",
        url=f"https://weibo.com/{n}",
        created_at=dt.datetime(2026, 11, 29, n, 0, tzinfo=dt.UTC),
        text=text,
    )


NEWS = [
    _item("a", "小米YU7十一月交付破4万辆", ["小米汽车公布YU7单月交付量"]),
    _item("b", "比亚迪发布新一代刀片电池", ["能量密度提升"]),
]


def test_posts_from_records_keeps_only_weibo_and_parses_author():
    def rec(kind, mid, source, hour):
        return DigestRecord(
            kind=kind,
            mid=mid,
            source=source,
            title="标题",
            full_text="正文  有\n空白",
            url=f"https://x/{mid}",
            created_at=dt.datetime(2026, 11, 29, hour, tzinfo=dt.UTC),
        )

    records = [
        rec("weibo", "2", "微博·乙", 5),
        rec("web", "n", "易车·易车原创", 1),
        rec("weibo", "1", "微博·甲", 2),
    ]
    posts = posts_from_records(records)
    assert [(p.author, p.mid) for p in posts] == [("甲", "1"), ("乙", "2")]
    assert posts[0].text == "正文 有 空白"


def test_build_sections_skips_weibo_records():
    record = DigestRecord(
        kind="weibo",
        mid="w",
        source="微博·甲",
        title="t",
        label="车圈热点",
        created_at=dt.datetime(2026, 11, 29, 2, tzinfo=dt.UTC),
    )
    assert build_sections([record]) == []


def test_plausibly_related():
    assert plausibly_related("小米YU7交付量超预期，产能爬坡很快", NEWS[0])
    assert not plausibly_related("今天天气不错", NEWS[0])


def test_apply_matches_validates_assignments_and_events():
    batch = [
        _post(1, "小米YU7交付这么快，说明产能爬坡顺利"),
        _post(2, "比亚迪刀片电池新一代来了"),  # 回显标题对不上 → 作废
        _post(3, "今天天气不错"),  # 词面无交集 → 作废
        _post(4, "某新势力新车谍照曝光"),
        _post(5, "某新势力新车路试照片"),
        _post(6, "单条撑不起事件"),
    ]
    data = {
        "drop": [],
        "assignments": [
            {"weibo": 1, "news": 1, "news_title": NEWS[0].title_zh, "gist": "产能爬坡顺利"},
            {"weibo": 2, "news": 2, "news_title": NEWS[0].title_zh, "gist": "x"},
            {"weibo": 3, "news": 1, "news_title": NEWS[0].title_zh, "gist": "x"},
            {"weibo": 99, "news": 1, "gist": "越界"},
        ],
        "new_events": [
            {
                "title": "某新势力新车谍照曝光",
                "label": "谍照申报",
                "points": ["新车开始路试"],
                "weibos": [{"weibo": 4, "gist": "谍照"}, {"weibo": 5, "gist": "路试"}],
            },
            {
                "title": "单条",
                "label": "车圈热点",
                "points": ["p"],
                "weibos": [{"weibo": 6, "gist": "g"}],
            },
        ],
    }
    attached, events = apply_matches(data, NEWS, batch)
    assert [(item.mid, q.author, q.text_zh) for item, q in attached] == [
        ("a", "某博主", "产能爬坡顺利")
    ]
    assert len(events) == 1
    assert [p.mid for p, _ in events[0].members] == ["w4", "w5"]


def test_apply_matches_dropped_weibo_cannot_be_reused():
    batch = [_post(1, "小米YU7交付这么快")]
    data = {
        "drop": [1],
        "assignments": [{"weibo": 1, "news": 1, "news_title": NEWS[0].title_zh, "gist": "g"}],
    }
    assert apply_matches(data, NEWS, batch) == ([], [])


def test_insert_item_keeps_section_order():
    report = Report(day=DAY, sections=build_sections([]))
    insert_item(report, "谍照申报", _item("x", "t", ["p"]))
    insert_item(report, "车圈热点", _item("y", "t", ["p"]))
    insert_item(report, "乱写的版面", _item("z", "t", ["p"]))
    insert_item(report, "车圈热点", _item("y2", "t", ["p"]))
    assert [s.name_zh for s in report.sections] == ["车圈热点", "谍照申报", "其他"]
    assert [i.mid for i in report.sections[0].items] == ["y", "y2"]


def test_english_author():
    assert english_author("某博主") == ""
    assert english_author("CarGuy") == "CarGuy"


def _report_with_quotes():
    report = Report(day=DAY, sections=build_sections([]))
    item = _item("a", "小米YU7十一月交付破4万辆", ["要点"])
    item.quotes = [
        Quote(
            author="某博主",
            url="https://weibo.com/1",
            text_zh="产能爬坡顺利",
            text_en="Ramp-up is smooth.",
        ),
        Quote(author="CarGuy", url="https://weibo.com/2", text_zh="未翻译的观点"),
    ]
    insert_item(report, "市场数据", item)
    return report


def test_doc_renders_quotes():
    report = _report_with_quotes()
    zh = [line.text for line in doc_outline(report, "zh")]
    assert "博主观点" in zh
    assert "@某博主：产能爬坡顺利" in zh
    assert any("博主观点 2 条" in text for text in zh)

    en = doc_outline(report, "en")
    texts = [line.text for line in en]
    assert "A Weibo blogger: Ramp-up is smooth." in texts
    assert not any("CarGuy" in t for t in texts)  # 没译文的观点不进英文版
    assert not any(_CJK.search(t) for t in texts)


def test_card_counts_quotes():
    card = build_report_card(_report_with_quotes(), "https://zh", "")
    assert "博主观点 2 条" in str(card)


async def test_attach_pool_quotes_end_to_end(monkeypatch):
    news = [_item(i.mid, i.title_zh, list(i.points_zh)) for i in NEWS]
    report = Report(day=DAY, sections=[])
    for item in news:
        insert_item(report, "市场数据", item)
    posts = [
        _post(1, "小米YU7交付这么快，说明产能爬坡顺利"),
        _post(2, "某新势力新车谍照曝光"),
        _post(3, "某新势力新车路试照片"),
    ]

    async def fake_chat_json(settings, http, system, user, **kwargs):
        return {
            "assignments": [
                {"weibo": 1, "news": 1, "news_title": NEWS[0].title_zh, "gist": "产能爬坡顺利"}
            ],
            "new_events": [
                {
                    "title": "某新势力新车谍照曝光",
                    "label": "谍照申报",
                    "points": ["新车开始路试"],
                    "weibos": [{"weibo": 2, "gist": "谍照"}, {"weibo": 3, "gist": "路试"}],
                }
            ],
        }

    async def fake_translate(points, settings, http, *, title="", **kwargs):
        return ("Spy shots", "", [f"EN {p}" for p in points])

    monkeypatch.setattr(weibo, "chat_json", fake_chat_json)
    monkeypatch.setattr(weibo, "translate_points", fake_translate)
    await attach_pool_quotes(report, posts, Settings(deepseek_api_key="k"), None)

    assert [q.text_en for q in news[0].quotes] == ["EN 产能爬坡顺利"]
    spy = next(s for s in report.sections if s.name_zh == "谍照申报").items[0]
    assert spy.site_zh == "微博" and spy.has_english
    assert len(spy.quotes) == 2
    assert report.quote_count == 3


async def test_attach_pool_quotes_llm_down_is_noop(monkeypatch):
    report = Report(day=DAY, sections=[])
    insert_item(report, "市场数据", _item("a", "小米YU7十一月交付破4万辆", ["要点"]))

    async def down(*args, **kwargs):
        return None

    monkeypatch.setattr(weibo, "chat_json", down)
    await attach_pool_quotes(report, [_post(1, "小米YU7")], Settings(deepseek_api_key="k"), None)
    assert report.quote_count == 0 and report.count == 1
