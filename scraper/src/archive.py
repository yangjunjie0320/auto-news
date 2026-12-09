"""日报素材落盘。

推送成功时追加一行，按北京时间分文件。JSONL 追加写天然幂等、崩溃安全，
按天分文件便于清理。不复用 CardStore：那是上限 500 条的 FIFO 打分缓存，
会把当天素材冲掉。
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

CN_TZ = dt.timezone(dt.timedelta(hours=8), "Asia/Shanghai")


class DigestRecord(BaseModel):
    """一条日报素材。字段是投递链路上已经算好的结果，日报不重新抓取、不重新分类。"""

    kind: str = "web"
    mid: str
    source: str
    title: str
    summary: str = ""
    label: str = ""
    url: str = ""
    created_at: dt.datetime
    # 详讯需要原文与配图；默认值保证旧格式 JSONL 行可正常反序列化
    full_text: str = ""
    image_urls: list[str] = Field(default_factory=list)
    # 英文对照，供英文站与英文 RSS 使用。是并列字段不是替换：中文字段还要供
    # 中文 RSS 和网站的热度打分（compute_heat 匹配中文关键词）使用。
    # 翻译失败时留空，网站端会回退中文并标记 translated=false。
    title_en: str = ""
    summary_en: str = ""
    # 这条新闻最关键的一个数字（含单位），网站用它做列表的扫读锚点。
    # 软字段：缺了卡片照常渲染，只是没有前置数字。
    figure_en: str = ""
    # 入库时间（UTC）。日报按「上期到本期」的入库时间收微博，晚抓到的旧帖也不会漏。
    # 旧记录没有这个字段，按 created_at 处理，见 ingested_at。
    archived_at: dt.datetime | None = None

    @property
    def ingested_at(self) -> dt.datetime:
        return self.archived_at or self.created_at


def cn_date(moment: dt.datetime) -> dt.date:
    return moment.astimezone(CN_TZ).date()


class DigestStore:
    def __init__(self, directory: str | Path) -> None:
        self._dir = Path(directory)

    def _path(self, day: dt.date) -> Path:
        return self._dir / f"{day.isoformat()}.jsonl"

    def append(self, record: DigestRecord) -> None:
        """按记录自身的北京时间日期落盘。写失败只记日志，绝不影响推送。"""
        path = self._path(cn_date(record.created_at))
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            line = record.model_dump_json() + "\n"
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
        except OSError:
            logger.exception("digest record append failed: mid=%s", record.mid)

    def load_day(self, day: dt.date) -> list[DigestRecord]:
        records: list[DigestRecord] = []
        self._read_into(self._path(day), records, set())
        records.sort(key=lambda r: r.created_at)
        return records

    def load_window(
        self,
        start: dt.datetime,
        end: dt.datetime,
        *,
        kind: str | None = None,
        lookback_days: int = 4,
    ) -> list[DigestRecord]:
        """入库时间落在 (start, end] 的记录，按 mid 去重。

        文件按发帖日期分，晚抓到的旧帖会写进更早的文件，所以往前多扫 lookback_days 天。
        """
        records: list[DigestRecord] = []
        seen: set[str] = set()
        day = cn_date(start) - dt.timedelta(days=lookback_days)
        while day <= cn_date(end):
            self._read_into(self._path(day), records, seen)
            day += dt.timedelta(days=1)
        selected = [
            r for r in records if start < r.ingested_at <= end and (kind is None or r.kind == kind)
        ]
        selected.sort(key=lambda r: r.created_at)
        return selected

    @staticmethod
    def _read_into(path: Path, records: list[DigestRecord], seen: set[str]) -> None:
        if not path.exists():
            return
        for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = DigestRecord.model_validate(json.loads(line))
            except (json.JSONDecodeError, ValidationError):
                # 单行损坏（写入中途崩溃）不该让整份日报发不出去
                logger.warning("skipping malformed digest line: %s:%d", path, index)
                continue
            if record.mid in seen:
                continue
            seen.add(record.mid)
            records.append(record)
