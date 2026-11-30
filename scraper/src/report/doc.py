"""日报写成飞书文档：中、英各一篇，结构相同。

块类型码、分批追加、链接分享的写法沿用旧仓库 auto-news-monitor 的 digest/doc.py，
那套在线上跑过几个月。需要飞书应用开通：
- docx:document（创建及编辑新版文档）
- drive:drive 或 drive:permission（开租户内链接分享，失败只告警）
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

import lark_oapi as lark
from lark_oapi.api.docx.v1 import (
    Block,
    CreateDocumentBlockChildrenRequest,
    CreateDocumentBlockChildrenRequestBody,
    CreateDocumentRequest,
    CreateDocumentRequestBody,
    Divider,
    Link,
    Text,
    TextElement,
    TextElementStyle,
    TextRun,
)
from lark_oapi.api.drive.v2 import PatchPermissionPublicRequest, PermissionPublic

from .build import Report, ReportItem
from .weibo import english_author

logger = logging.getLogger(__name__)

Lang = Literal["zh", "en"]

# docx 块类型码
_TYPE = {"text": 2, "h2": 4, "h3": 5, "bullet": 12, "ordered": 13, "divider": 22}
_BATCH = 50
_GREY = 7  # docx 字色枚举：灰
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class DocLine:
    """文档的一行：块类型 + 富文本片段（文本, 链接）。纯数据，便于单测。"""

    kind: str
    runs: list[tuple[str, str | None]] = field(default_factory=list)
    grey: bool = False

    @property
    def text(self) -> str:
        return "".join(text for text, _ in self.runs)


def _line(kind: str, *runs: tuple[str, str | None], grey: bool = False) -> DocLine:
    return DocLine(kind=kind, runs=list(runs), grey=grey)


def _quote_lines(item: ReportItem, zh: bool) -> list[DocLine]:
    """条目下的博主观点。英文版只放有译文的观点，中文博主名退回泛称，不出现汉字。"""
    lines = []
    for quote in item.quotes:
        if zh:
            lines.append(
                _line(
                    "bullet", (f"@{quote.author}", quote.url or None), (f"：{quote.text_zh}", None)
                )
            )
            continue
        if not quote.text_en:
            continue
        author = english_author(quote.author)
        name = f"@{author}" if author else "A Weibo blogger"
        lines.append(_line("bullet", (name, quote.url or None), (f": {quote.text_en}", None)))
    if lines:
        heading = "博主观点" if zh else "From Weibo"
        lines.insert(0, _line("text", (heading, None), grey=True))
    return lines


def doc_title(report: Report, lang: Lang) -> str:
    day = report.day
    if lang == "zh":
        return f"{day.isoformat()} 汽车资讯日报"
    return f"China Auto Daily — {_MONTHS[day.month - 1]} {day.day}, {day.year}"


def doc_outline(report: Report, lang: Lang, *, site_url: str = "") -> list[DocLine]:
    """日报 → 文档行。英文版只收有英文翻译的条目，绝不混入中文。"""
    zh = lang == "zh"
    items = report.items if zh else report.english_items
    lines: list[DocLine] = []

    sites = report.sites_zh if zh else list(dict.fromkeys(i.site_en for i in items))
    if zh:
        meta = f"共 {len(items)} 条 · 来源 {len(sites)} 个（{'、'.join(sites)}）"
        if report.quote_count:
            meta += f" · 博主观点 {report.quote_count} 条"
    else:
        n, m = len(items), len(sites)
        meta = (
            f"{n} {'story' if n == 1 else 'stories'} from {m} "
            f"{'source' if m == 1 else 'sources'} ({', '.join(sites)})"
        )
    lines.append(_line("text", (meta, None), grey=True))

    highlights = report.highlights_zh if zh else report.highlights_en
    if highlights:
        lines.append(_line("h2", ("今日看点" if zh else "Highlights", None)))
        lines.extend(_line("ordered", (h, None)) for h in highlights)

    for section in report.sections:
        rows = section.items if zh else [i for i in section.items if i.has_english]
        if not rows:
            continue
        name = section.name_zh if zh else section.name_en
        lines.append(
            _line("h2", (f"{name}（{len(rows)}）" if zh else f"{name} ({len(rows)})", None))
        )
        for item in rows:
            title = item.title_zh if zh else item.title_en
            points = item.points_zh if zh else item.points_en
            lines.append(_line("h3", (title, item.url or None)))
            lines.extend(_line("bullet", (p, None)) for p in points if p)
            lines.extend(_quote_lines(item, zh))
            site = item.site_zh if zh else item.site_en
            lines.append(
                _line("text", (f"{item.time} · ", None), (site, item.url or None), grey=True)
            )

    lines.append(_line("divider"))
    if zh:
        end = "（本期完）原文版权归各来源所有。"
    else:
        end = (
            "End of issue. Summaries are translated from Chinese sources; "
            "copyright belongs to the original publishers."
        )
    lines.append(_line("text", (end, None), grey=True))
    if site_url and not zh:
        lines.append(_line("text", ("Read online: ", None), (site_url, site_url), grey=True))
    return lines


def outline_to_markdown(title: str, outline: list[DocLine]) -> str:
    """dry-run 用：把文档行渲染成 Markdown 便于人工检查。"""
    out = [f"# {title}", ""]
    counter = 0
    for line in outline:
        text = "".join(f"[{t}]({u})" if u else t for t, u in line.runs)
        if line.kind != "ordered":
            counter = 0
        if line.kind == "h2":
            out += ["", f"## {text}"]
        elif line.kind == "h3":
            out += ["", f"### {text}"]
        elif line.kind == "bullet":
            out.append(f"- {text}")
        elif line.kind == "ordered":
            counter += 1
            out.append(f"{counter}. {text}")
        elif line.kind == "divider":
            out += ["", "---"]
        else:
            out.append(f"*{text}*" if line.grey else text)
    return "\n".join(out) + "\n"


def _to_block(line: DocLine) -> Block:
    builder = Block.builder().block_type(_TYPE[line.kind])
    if line.kind == "divider":
        return builder.divider(Divider.builder().build()).build()
    elements = []
    for text, url in line.runs:
        style = TextElementStyle.builder()
        if url:
            style = style.link(Link.builder().url(url).build())
        if line.grey:
            style = style.text_color(_GREY)
        run = TextRun.builder().content(text).text_element_style(style.build()).build()
        elements.append(TextElement.builder().text_run(run).build())
    body = Text.builder().elements(elements).build()
    # SDK 对不同块类型用不同字段名，内容结构相同
    setter = {
        "text": builder.text,
        "h2": builder.heading2,
        "h3": builder.heading3,
        "bullet": builder.bullet,
        "ordered": builder.ordered,
    }[line.kind]
    return setter(body).build()


class ReportDocError(Exception):
    pass


def _create_document(client: lark.Client, title: str, folder_token: str) -> str:
    body = CreateDocumentRequestBody.builder().title(title)
    if folder_token:
        body = body.folder_token(folder_token)
    request = CreateDocumentRequest.builder().request_body(body.build()).build()
    response = client.docx.v1.document.create(request)
    if not response.success():
        raise ReportDocError(f"document create failed: code={response.code} msg={response.msg}")
    document_id = response.data.document.document_id if response.data else ""
    if not document_id:
        raise ReportDocError("document create succeeded without document_id")
    return document_id


def _append_blocks(client: lark.Client, document_id: str, blocks: list[Block]) -> None:
    index = 0
    for start in range(0, len(blocks), _BATCH):
        chunk = blocks[start : start + _BATCH]
        request = (
            CreateDocumentBlockChildrenRequest.builder()
            .document_id(document_id)
            .block_id(document_id)
            .request_body(
                CreateDocumentBlockChildrenRequestBody.builder()
                .children(chunk)
                .index(index)
                .build()
            )
            .build()
        )
        response = client.docx.v1.document_block_children.create(request)
        if not response.success():
            raise ReportDocError(
                f"block append failed at {index}: code={response.code} msg={response.msg}"
            )
        index += len(chunk)


def _enable_link_share(client: lark.Client, document_id: str) -> None:
    """允许租户内成员通过链接阅读。失败不致命：文档仍在，只是要手动开分享。"""
    request = (
        PatchPermissionPublicRequest.builder()
        .token(document_id)
        .type("docx")
        .request_body(PermissionPublic.builder().link_share_entity("tenant_readable").build())
        .build()
    )
    response = client.drive.v2.permission_public.patch(request)
    if not response.success():
        logger.warning(
            "doc link share failed (需要 drive 权限，文档需手动开分享): code=%s msg=%s",
            response.code,
            response.msg,
        )


def publish_doc(
    client: lark.Client,
    title: str,
    outline: list[DocLine],
    *,
    folder_token: str,
    domain: str,
) -> str:
    """建文档、写入内容、开链接分享，返回文档链接。同步调用，调用方放进线程池。"""
    document_id = _create_document(client, title, folder_token)
    _append_blocks(client, document_id, [_to_block(line) for line in outline])
    _enable_link_share(client, document_id)
    url = f"{domain.rstrip('/')}/docx/{document_id}"
    logger.info("report doc published: %s", url)
    return url
