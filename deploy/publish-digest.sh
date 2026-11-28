#!/bin/sh
# 把抓取端的 digest 推到 GitHub 的孤儿分支 data，触发 Pages 重建。
#
# 跑在抓取机（Mac mini）上，由 launchd 每天定时调用；也可以手动跑。
# 幂等：digest 没变就不提交；推送失败直接退出非零，下次再推（数据只追加，不会丢）。
set -eu

REPO_DIR="${REPO_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
DIGEST_DIR="${DIGEST_DIR:-$REPO_DIR/scraper/state/digest}"
WORKTREE="${WORKTREE:-$REPO_DIR/.data-worktree}"
BRANCH="${BRANCH:-data}"
PUSH_TIMEOUT="${PUSH_TIMEOUT:-180}"
PUSH_ATTEMPTS="${PUSH_ATTEMPTS:-3}"

log() { echo "[publish] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

# macOS 没有 coreutils 的 timeout，用 perl 的 alarm 兜底：
# 境内到 github.com 偶尔会卡死而不是报错，没有超时 launchd 任务会永远挂着。
with_timeout() {
  secs="$1"
  shift
  perl -e 'alarm shift; exec @ARGV or die "exec failed: $!"' "$secs" "$@"
}

if [ ! -d "$DIGEST_DIR" ]; then
  log "digest 目录不存在: $DIGEST_DIR"
  exit 1
fi

cd "$REPO_DIR"

if [ ! -d "$WORKTREE/.git" ] && [ ! -f "$WORKTREE/.git" ]; then
  if with_timeout "$PUSH_TIMEOUT" git fetch origin "$BRANCH" 2>/dev/null; then
    log "检出已有的 $BRANCH 分支到 $WORKTREE"
    git worktree add -B "$BRANCH" "$WORKTREE" "origin/$BRANCH"
  else
    log "远端没有 $BRANCH 分支，新建孤儿分支"
    git worktree add --detach "$WORKTREE"
    (cd "$WORKTREE" && git checkout --orphan "$BRANCH" && git rm -rqf .)
  fi
fi

mkdir -p "$WORKTREE/digest"
# 只同步 jsonl；不带 --delete，抓取端本来就只追加，宁可多留不误删
rsync -a --include='*.jsonl' --exclude='*' "$DIGEST_DIR/" "$WORKTREE/digest/"

cd "$WORKTREE"
git add digest
if git diff --cached --quiet; then
  log "digest 未变，不提交"
else
  files=$(git diff --cached --name-only | wc -l | tr -d ' ')
  git commit -q -m "digest: $(date +%Y-%m-%d) 更新 ${files} 个文件"
  log "已提交 ${files} 个文件"
fi

# 本地领先远端才推。上次推失败留下的提交也会在这里补推。
if git rev-parse --verify -q "origin/$BRANCH" >/dev/null \
  && [ "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$BRANCH")" ]; then
  log "远端已是最新"
  exit 0
fi

n=1
while [ "$n" -le "$PUSH_ATTEMPTS" ]; do
  if with_timeout "$PUSH_TIMEOUT" git push origin "HEAD:refs/heads/$BRANCH"; then
    git fetch -q origin "$BRANCH" || true
    log "推送成功"
    exit 0
  fi
  log "第 $n 次推送失败"
  n=$((n + 1))
  sleep 30
done

log "推送失败，下次再试"
exit 1
