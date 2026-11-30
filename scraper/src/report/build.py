"""把一天的 digest 记录整理成日报结构（纯数据，便于单测）。"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from ..archive import CN_TZ, DigestRecord
from ..translate import points_from_summary

# 版面顺序与中英文名。英文名与 web/scripts/build-data.py 的 LABEL_META 保持一致，
# 读者在网站和日报里看到的是同一套分类名；改一处要同步另一处。
SECTIONS: list[tuple[str, str]] = [
    ("车圈热点", "Industry Buzz"),
    ("市场数据", "Market Data"),
    ("产品发布", "Product Launch"),
    ("出海信息", "Going Global"),
    ("资本市场", "Capital Markets"),
    ("政策监管", "Policy"),
    ("行业观察", "Analysis"),
    ("谍照申报", "Spy Shots"),
]
OTHER_SECTION = ("其他", "Other")

# 来源站点英文名，与 build-data.py 的 SITE_EN 一致
SITE_EN = {"易车": "Yiche", "新浪汽车": "Sina Auto", "汽车之家": "Autohome", "微博": "Weibo"}


@dataclass
class Quote:
    """挂在条目下的一条博主观点（来自 pool.yaml 账号池的微博）。"""

    author: str  # 博主名，不带 @
    url: str
    text_zh: str  # 观点概括，不是原文
    text_en: str = ""


@dataclass
class ReportItem:
    mid: str
    url: str
    time: str  # 北京时间 HH:MM
    site_zh: str
    site_en: str
    title_zh: str
    points_zh: list[str]
    title_en: str
    points_en: list[str]
    quotes: list[Quote] = field(default_factory=list)

    @property
    def has_english(self) -> bool:
        return bool(self.title_en and self.points_en)


@dataclass
class Section:
    name_zh: str
    name_en: str
    items: list[ReportItem] = field(default_factory=list)


@dataclass
class Report:
    day: dt.date
    sections: list[Section]
    highlights_zh: list[str] = field(default_factory=list)
    highlights_en: list[str] = field(default_factory=list)

    @property
    def items(self) -> list[ReportItem]:
        return [item for section in self.sections for item in section.items]

    @property
    def count(self) -> int:
        return len(self.items)

    @property
    def sites_zh(self) -> list[str]:
        return list(dict.fromkeys(item.site_zh for item in self.items))

    @property
    def english_items(self) -> list[ReportItem]:
        return [item for item in self.items if item.has_english]

    @property
    def quote_count(self) -> int:
        return sum(len(item.quotes) for item in self.items)


def _site_of(source: str) -> str:
    """「易车·易车原创」→「易车」；微博来源「微博·博主名」→「微博」。"""
    return source.split("·", 1)[0].strip() or source


def to_item(record: DigestRecord) -> ReportItem:
    site = _site_of(record.source)
    return ReportItem(
        mid=record.mid,
        url=record.url,
        time=record.created_at.astimezone(CN_TZ).strftime("%H:%M"),
        site_zh=site,
        site_en=SITE_EN.get(site, site),
        title_zh=record.title,
        points_zh=points_from_summary(record.summary),
        title_en=record.title_en,
        points_en=points_from_summary(record.summary_en),
    )


def build_sections(records: list[DigestRecord]) -> list[Section]:
    """按固定版面顺序分组，组内按时间倒序（最新的在上）。空版面不出现。

    digest 里 kind=weibo 的记录不进日报：博主微博由 report/weibo.py 在日报生成时
    单独抓取，挂到相关新闻下当「博主观点」，不当普通条目。
    """
    known = {zh for zh, _ in SECTIONS}
    buckets: dict[str, list[DigestRecord]] = {}
    for record in records:
        if record.kind == "weibo":
            continue
        key = record.label if record.label in known else OTHER_SECTION[0]
        buckets.setdefault(key, []).append(record)

    sections: list[Section] = []
    for zh, en in [*SECTIONS, OTHER_SECTION]:
        rows = buckets.get(zh)
        if not rows:
            continue
        rows.sort(key=lambda r: r.created_at, reverse=True)
        sections.append(Section(zh, en, [to_item(r) for r in rows]))
    return sections


def insert_item(report: Report, label: str, item: ReportItem) -> None:
    """把一条条目放进对应版面（版面不存在就按固定顺序新建），放在版面末尾。"""
    order = [*SECTIONS, OTHER_SECTION]
    names = [zh for zh, _ in order]
    if label not in names:
        label = OTHER_SECTION[0]
    for section in report.sections:
        if section.name_zh == label:
            section.items.append(item)
            return
    rank = names.index(label)
    section = Section(label, order[rank][1], [item])
    position = sum(1 for s in report.sections if names.index(s.name_zh) < rank)
    report.sections.insert(position, section)


def fallback_highlights(report: Report, limit: int = 3) -> tuple[list[str], list[str]]:
    """LLM 写不出看点时的兜底：按版面顺序取每个版面的第一条，凑满 limit 条。"""
    picks: list[ReportItem] = []
    for section in report.sections:
        if section.items and len(picks) < limit:
            picks.append(section.items[0])
    zh = [item.title_zh for item in picks]
    en = [item.title_en for item in picks if item.title_en]
    return zh, en
