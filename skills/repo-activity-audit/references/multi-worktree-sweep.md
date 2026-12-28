# Multi-worktree sweep: copy-paste shell

Bash recipes for the sweep in SKILL.md. Substitute REPO / BASE / START / END.

```bash
REPO=/path/to/repo
BASE=origin/master
START=2026-11-02
END=2026-11-07
cd "$REPO"

# 0. base freshness
git fetch --dry-run

# 1. worktree map
git worktree list
git branch -vv

# 1b. ahead/behind in one call (base ahead | branch ahead)
git rev-list --left-right --count "$BASE"...<branch>
# note: `[origin/x: gone]` in branch -vv means the upstream was deleted —
# those counts are void; compare against $BASE instead.

# 2. per-worktree: branch, dirty state, ahead commits
git worktree list --porcelain | awk '/^worktree /{print substr($0,10)}' | while read -r wt; do
  echo "===== $wt"
  git -C "$wt" rev-parse --abbrev-ref HEAD
  git -C "$wt" status --porcelain | head -20
  git -C "$wt" log --oneline --no-merges "$BASE"..HEAD | head -30
done

# 3. window view across all refs (filter DVC bookkeeping yourself)
git log --all --no-merges --since="$START" --until="$END" \
  --pretty=format:'%cd|%h|%d|%s' --date=format:'%m-%d %H:%M' | sort

# 4. per-branch window view, base-excluded
for b in $(git for-each-ref --format='%(refname:short)' refs/heads); do
  out=$(git log --format='%cd %h %s' --date=format:'%m-%d %H:%M' \
        --since="$START" --until="$END" --no-merges "$b" --not "$BASE" 2>/dev/null)
  [ -n "$out" ] && { echo "##### $b"; echo "$out"; }
done

# 5. when was it really made
git reflog --date=short --all | head -60

# 6. date uncommitted changes (deleted files print an error line — ignore)
git -C <wt> diff --name-only HEAD | while read -r f; do
  printf '%s %s\n' "$(date -r "<wt>/$f" +%m-%d 2>/dev/null)" "$f"
done | sort

# 7. fresh vs stale untracked
find <wt>/<untracked-dir> -type f -newermt "$START" | wc -l

# 8. live runs and ports
ps -eo pid,etime,cmd | grep -Ei 'python|train|vllm|streamlit' | grep -v grep
ss -ltnp | grep -E '8539|8517'
```

## Signal glossary for a DVC-based repo

| Artifact | Reads as |
|---|---|
| `logs/*.log` mtime + tail | the run's last activity and whether it stopped mid-step |
| `data/**/status.json` with `"status": "running"` and per-scene counters | live progress; quote counters verbatim |
| `dvc: commit experiment <sha>` in git log | experiment snapshot, not feature work |
| `index on <branch>:` / `untracked files on <branch>:` | DVC stash pseudo-refs, not feature work |
| `dvc.lock` diff + `params.yaml` diff | the recipe actually changed; read the diff for the knobs |
| `data/**/.gitignore` edits | artifacts intentionally kept out of Git (project convention) |

## Doc stores that are symlinks

`docs/plans`, `docs/solutions`, `docs/brainstorms` may be symlinks to a shared docs
store. `find` does not follow symlinks by default, so a doc audit that finds nothing
is usually a link-resolution bug, not an absence of documents:

```bash
ls -la docs/            # read the link targets
find -L docs/solutions -name '*.md' -printf '%TY-%Tm-%Td %p\n' | sort
```
