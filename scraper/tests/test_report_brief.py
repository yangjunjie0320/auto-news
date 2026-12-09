import datetime as dt
import json

from src.archive import CN_TZ, DigestRecord, DigestStore
from src.config import Settings
from src.report.brief import MAX_BRIEF_ITEMS, build_brief_card, make_brief_hook

STARTED = dt.datetime(2026, 12, 10, 6, 4, tzinfo=CN_TZ)


def _rec(
    i: int,
    *,
    archived: dt.datetime | None = None,
    kind: str = "weibo",
    created: dt.datetime | None = None,
) -> DigestRecord:
    return DigestRecord(
        kind=kind,
        mid=f"m{i}",
        source=f"微博·博主{i}",
        title=f"标题[{i}]",
        url=f"https://weibo.com/1/m{i}",
        created_at=(created or dt.datetime(2026, 12, 10, 5, 0, tzinfo=CN_TZ))
        + dt.timedelta(minutes=i),
        archived_at=archived,
    )


def test_no_records_no_card():
    assert build_brief_card([], STARTED) is None


def test_card_lists_author_title_and_link():
    card = build_brief_card([_rec(1)], STARTED, site_url="https://site")
    body = json.dumps(card, ensure_ascii=False)
    assert card["header"]["title"]["content"] == "微博博主观点 · 12月10日 06:04"
    assert "**@博主1** 05:01：[标题【1】](https://weibo.com/1/m1)" in body
    assert "本次新收录 1 条" in body and "https://site" in body


def test_long_list_is_truncated_newest_first():
    card = build_brief_card([_rec(i) for i in range(MAX_BRIEF_ITEMS + 5)], STARTED)
    lines = card["body"]["elements"][0]["content"].splitlines()
    assert len(lines) == MAX_BRIEF_ITEMS
    assert f"@博主{MAX_BRIEF_ITEMS + 4}" in lines[0]
    assert "另有 5 条未列出" in card["body"]["elements"][1]["content"]


class _Publisher:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict]] = []

    async def publish_doc(self, title, outline):
        return None

    async def send_card(self, card, chat_id=""):
        self.sent.append((chat_id, card))
        return True


class _Fetcher:
    key = "weibo-pool"

    def __init__(self, kind: str = "weibo") -> None:
        self.kind = kind


async def test_hook_sends_only_this_runs_weibo(tmp_path):
    store = DigestStore(tmp_path)
    started = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=5)
    # 发帖时间必须早于现在：digest 按发帖日期分文件，load_window 只扫到今天
    posted = started - dt.timedelta(hours=2)
    store.append(_rec(1, created=posted, archived=started + dt.timedelta(minutes=1)))
    store.append(_rec(2, created=posted, archived=started - dt.timedelta(hours=8)))  # 上一次抓的
    store.append(_rec(3, created=posted, archived=started + dt.timedelta(minutes=2), kind="web"))
    settings = Settings(digest_dir=str(tmp_path), weibo_brief_chat_id="oc_brief")
    pub = _Publisher()

    await make_brief_hook(settings, pub)(_Fetcher(), started)
    assert len(pub.sent) == 1
    chat_id, card = pub.sent[0]
    body = json.dumps(card, ensure_ascii=False)
    assert chat_id == "oc_brief"
    assert "@博主1" in body and "@博主2" not in body and "@博主3" not in body


async def test_hook_ignores_non_weibo_sources_and_empty_runs(tmp_path):
    settings = Settings(digest_dir=str(tmp_path))
    pub = _Publisher()
    hook = make_brief_hook(settings, pub)
    await hook(_Fetcher(kind="web"), dt.datetime.now(dt.UTC))
    await hook(_Fetcher(), dt.datetime.now(dt.UTC))
    assert pub.sent == []
