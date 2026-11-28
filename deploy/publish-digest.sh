#!/bin/sh
# 把抓取端的 digest 推到 GitHub 的孤儿分支 data，触发 Pages 重建。
#
# 跑在抓取机（Mac mini）上，由 launchd 每小时调用；也可以手动跑。
# 幂等：digest 没变就不提交也不推；推送失败退出非零，下一轮再推（数据只追加，不会丢）。
#
# 网络：境内直连 GitHub SSH 时好时坏。设了 GIT_SOCKS_PROXY（host:port）时，
# 直连失败会改走这个 SOCKS5 再试一次，只影响 git，不影响抓取。
set -eu

REPO_DIR="${REPO_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
DIGEST_DIR="${DIGEST_DIR:-$REPO_DIR/scraper/state/digest}"
WORKTREE="${WORKTREE:-$REPO_DIR/.data-worktree}"
BRANCH="${BRANCH:-data}"
PUSH_TIMEOUT="${PUSH_TIMEOUT:-180}"
PUSH_ATTEMPTS="${PUSH_ATTEMPTS:-2}"
GIT_SOCKS_PROXY="${GIT_SOCKS_PROXY:-}"

log() { echo "[publish] $(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

# macOS 没有 coreutils 的 timeout，用 perl 的 alarm 兜底：
# 境内到 github.com 偶尔会卡死而不是报错，没有超时 launchd 任务会永远挂着。
with_timeout() {
  secs="$1"
  shift
  perl -e 'alarm shift; exec @ARGV or die "exec failed: $!"' "$secs" "$@"
}

# 先直连，失败再走 SOCKS。每次都带超时，卡住的连接不会拖住下一轮。
git_net() {
  if with_timeout "$PUSH_TIMEOUT" git "$@"; then
    return 0
  fi
  if [ -n "$GIT_SOCKS_PROXY" ]; then
    log "直连失败，改走 SOCKS $GIT_SOCKS_PROXY: git $1"
    GIT_SSH_COMMAND="ssh -o ProxyCommand='nc -X 5 -x $GIT_SOCKS_PROXY %h %p'" \
      with_timeout "$PUSH_TIMEOUT" git "$@"
    return $?
  fi
  return 1
}

if [ ! -d "$DIGEST_DIR" ]; then
  log "digest 目录不存在: $DIGEST_DIR"
  exit 1
fi

cd "$REPO_DIR"

if [ ! -d "$WORKTREE/.git" ] && [ ! -f "$WORKTREE/.git" ]; then
  if git_net fetch origin "$BRANCH" 2>/dev/null; then
    log "检出已有的 $BRANCH 分支到 $WORKTREE"
    git worktree add -B "$BRANCH" "$WORKTREE" "origin/$BRANCH"
  else
    log "远端没有 $BRANCH 分支，新建孤儿分支"
    git worktree add --detach "$WORKTREE"
    (cd "$WORKTREE" && git checkout --orphan "$BRANCH" && git rm -rqf .)
  fi
fi

mkdir -p "$WORKTREE/digest" "$WORKTREE/.github/workflows"
# data 分支自己的触发器（见文件头注释），每次覆盖成仓库里的最新版本
cp "$REPO_DIR/deploy/data-branch-trigger.yml" "$WORKTREE/.github/workflows/trigger-pages.yml"
# 只同步 jsonl；不带 --delete，抓取端本来就只追加，宁可多留不误删
rsync -a --include='*.jsonl' --exclude='*' "$DIGEST_DIR/" "$WORKTREE/digest/"

cd "$WORKTREE"
git add digest .github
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
  if git_net push origin "HEAD:refs/heads/$BRANCH"; then
    git update-ref "refs/remotes/origin/$BRANCH" HEAD
    log "推送成功"
    exit 0
  fi
  log "第 $n 次推送失败"
  n=$((n + 1))
  sleep 20
done

log "推送失败，下次再试"
exit 1
