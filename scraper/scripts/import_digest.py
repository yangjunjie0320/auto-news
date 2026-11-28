"""把另一份 digest 目录（如旧仓库 auto-news-monitor 的 state/digest）导入本仓库，
缺英文的条目用当前翻译 prompt 补齐。

用法（在 scraper 目录下）：
  uv run python -u scripts/import_digest.py --source <旧 digest 目录> \\
      --from 2026-11-22 --to 2026-11-29 [--concurrency 4] [--dry-run]

- 按 mid 跳过本仓库 digest 里已有的条目：web/scripts/build-data.py 读取时不去重，
  重复导入会在网站上出现两条一样的新闻。
- 中文字段原样保留，英文是并列补充（见仓库根 CLAUDE.md 的硬约定）。
- 翻译失败的条目仍然导入（只有中文），网站会回退中文并标 translated=false。
- 可重复执行：第二次运行时已导入的 mid 会被跳过。
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import logging
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import log  # noqa: E402
from src.archive import DigestRecord, DigestStore  # noqa: E402
from src.config import Settings  # noqa: E402
from src.translate import translate_article  # noqa: E402

logger = logging.getLogger("import_digest")


def _days(start: dt.date, end: dt.date) -> list[dt.date]:
    return [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]


async def _translate(
    record: DigestRecord,
    settings: Settings,
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
) -> DigestRecord:
    if record.title_en and record.summary_en:
        return record
    async with sem:
        title_en, summary_en, figure_en = await translate_article(
            record.title, record.summary, settings, client
        )
    if not title_en:
        logger.warning("translation failed, importing zh only: mid=%s", record.mid)
        return record
    return record.model_copy(
        update={"title_en": title_en, "summary_en": summary_en, "figure_en": figure_en}
    )


async def run(args: argparse.Namespace) -> int:
    settings = Settings.from_yaml(args.config) if args.config else Settings()
    # 单独的日志目录：常驻的抓取进程在写 logs/ 下的轮转日志，两个进程共用一个文件会互相干扰
    log.setup(level=settings.log_level, log_dir=str(Path(settings.log_dir) / "import"))
    source = DigestStore(args.source)
    target = DigestStore(settings.digest_dir)
    sem = asyncio.Semaphore(args.concurrency)

    total_new = total_en = 0
    async with httpx.AsyncClient() as client:
        for day in _days(args.start, args.end):
            existing = {r.mid for r in target.load_day(day)}
            incoming = [r for r in source.load_day(day) if r.mid not in existing]
            if not incoming:
                logger.info("day=%s nothing to import", day)
                continue
            logger.info("day=%s importing %d record(s)", day, len(incoming))
            done = await asyncio.gather(*(_translate(r, settings, client, sem) for r in incoming))
            translated = sum(1 for r in done if r.title_en)
            if not args.dry_run:
                for record in done:
                    target.append(record)
            total_new += len(done)
            total_en += translated
            logger.info("day=%s imported=%d with_english=%d", day, len(done), translated)

    logger.info(
        "import finished: imported=%d with_english=%d dry_run=%s",
        total_new,
        total_en,
        args.dry_run,
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="import another digest directory")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--source", required=True, help="digest directory to import from")
    parser.add_argument("--from", dest="start", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--to", dest="end", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true", help="translate but do not write")
    args = parser.parse_args()
    if args.end < args.start:
        parser.error("--to must not be earlier than --from")
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
