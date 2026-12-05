"""群里的日报卡片：一张卡，列今日看点，附中英两篇文档链接。

卡片 schema 2.0，与旧仓库 auto-news-monitor 的日报卡片同一种写法。
"""

from __future__ import annotations

import datetime as dt

from .build import Report

_MAX_HIGHLIGHTS = 5


def _header(report: Report) -> dict:
    title = f"{report.day.month}月{report.day.day}日 汽车资讯日报 | China Auto Daily"
    return {"title": {"tag": "plain_text", "content": title}, "template": "carmine"}


def build_report_card(report: Report, zh_url: str, en_url: str) -> dict:
    elements: list[dict] = []
    if report.highlights_zh:
        lines = "\n".join(
            f"{i}. {text}" for i, text in enumerate(report.highlights_zh[:_MAX_HIGHLIGHTS], 1)
        )
        elements.append({"tag": "markdown", "content": f"**今日看点**\n{lines}"})

    links = []
    if zh_url:
        links.append(f"[中文版日报]({zh_url})")
    if en_url:
        links.append(f"[English edition]({en_url})")
    if links:
        elements.append({"tag": "markdown", "content": " · ".join(links)})

    english = len(report.english_items)
    stats = f"共 {report.count} 条，{english} 条有英文版"
    if report.quote_count:
        stats += f"，博主观点 {report.quote_count} 条"
    elements.append({"tag": "markdown", "content": f"<font color='grey'>{stats}</font>"})
    return {"schema": "2.0", "header": _header(report), "body": {"elements": elements}}


def build_doc_link_card(day: dt.date, zh_url: str, en_url: str, count: int) -> dict:
    """单独发到发布群的文档链接卡片，格式沿用旧仓库 auto-news-monitor 的 build_doc_link_card。"""
    links = f"[查看完整日报文档]({zh_url})"
    if en_url:
        links += f" · [English edition]({en_url})"
    title = f"{day.month:02d}月{day.day:02d}日 汽车资讯日报"
    elements = [{"tag": "markdown", "content": links}]
    # 条数缺失（旧版 state 没存 count）时不写，避免显示「共 0 条」
    if count > 0:
        elements.append({"tag": "markdown", "content": f"<font color='grey'>共 {count} 条</font>"})
    return {
        "schema": "2.0",
        "header": {"title": {"tag": "plain_text", "content": title}, "template": "carmine"},
        "body": {"elements": elements},
    }


def build_quiet_card(report: Report) -> dict:
    """当天没有任何新闻时也出一期：告诉读者系统在跑，只是今天安静。"""
    return {
        "schema": "2.0",
        "header": _header(report),
        "body": {
            "elements": [
                {"tag": "markdown", "content": "今日安静，没有收录到新的行业资讯。"},
                {"tag": "markdown", "content": "<font color='grey'>No stories today.</font>"},
            ]
        },
    }
