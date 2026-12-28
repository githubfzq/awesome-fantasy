---
name: repo-activity-audit
description: "Audit repo work across branches, worktrees, running jobs."
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Git, Worktrees, Audit, Recap, Branches, DVC]
    related_skills: [codebase-inspection, systematic-debugging]
---

# Repo Activity Audit (branches + worktrees)

Answer "what actually got done in this window" from the repository's ground truth:
commit history per branch, uncommitted diffs per worktree, run logs, and still-running
jobs. The point of the audit is to separate *committed work* from *work in flight* and
from *stale leftovers*, and to say which of the three a claim belongs to.

## When to Use

- "Summarize what we finished this week" / weekly or monthly repo recap.
- "Where is each branch's work right now?" / branch status sweep.
- "How many training/test samples did experiment X use per scene?" / dataset-size
  question about a DVC experiment.
- "Check every worktree before we start" / pre-review or pre-merge audit.
- Any recap where the answer must reflect reality rather than one branch's log.

Don't use for: reading a single file's history, or a pure code review of one diff.

## Procedure

### 1. Fix the window and the reference point

State the window explicitly (e.g. "this week" = Monday..today) and pick the
comparison base before looking at anything: usually `origin/master` for a
multi-worktree repo. `git fetch --dry-run` first so the base is current — a stale
base turns "ahead 5" into nonsense.

### 2. Enumerate every worktree, not just branches

```bash
git worktree list          # authoritative path <-> branch map
git branch -vv             # upstream + ahead/behind per branch
```

`git branch` alone misses work: a branch's work may sit uncommitted in a worktree,
or be committed on a branch that is far ahead of the base. Worktrees are also often
outside the repo root (separate mount), so never assume a path layout.

Pitfall: do not iterate worktrees with `for d in $(ls -d */)` — the worktree root
holds non-repo dirs and plain data dirs, and every one of them prints a fatal
"not a git repository". Drive the loop from `git worktree list` output.

### 3. Per worktree, capture three facts

For each worktree path: branch name, `git status --porcelain`, and the ahead-commits
`git log --oneline --no-merges origin/master..HEAD`. The ahead-log is what tells you
this branch did work the base does not have; the status tells you what is *not yet*
committed.

### 4. Get the window right on commit dates

`--since` filters on **committer** date, and rebased/cherry-picked branches can carry
older committer dates than the real work window. Two complementary queries:

```bash
git log --all --no-merges --since=<start> --until=<end> --pretty='%cd|%h|%d|%s'
# window view, all refs (includes DVC/stash pseudo-refs)
git log --format='%cd %h %s' --date=short --since=<start> <branch> --not origin/master
# per-branch view, base-excluded, so rebased lanes still surface
```

Cross-check with the reflog, which records *when* the commit was actually made:

```bash
git reflog --date=short --all | head -50
```

Pitfall: `dvc: commit experiment ...` and `index on ...` / `untracked files on ...`
entries are DVC bookkeeping, not feature work. Filter them out before counting
"commits this week" or the count will be inflated by experiment snapshots.

### 5. Uncommitted work — the part most recaps miss

`git diff --stat` per worktree gives size; `git status --short` gives shape. Then
date the changes, because a dirty worktree may hold either this week's work or
months-old debris:

```bash
git -C <wt> diff --name-only HEAD | while read f; do printf '%s %s\n' "$(date -r "<wt>/$f" +%m-%d)" "$f"; done | sort
```

Deleted files make `date -r` fail — that is expected, ignore those lines rather
than aborting the loop.

Pitfall: to tell *fresh* untracked files from stale ones, use mtime
(`find <path> -newermt <start>`). An untracked tree with no files newer than the
window is leftover, not work in progress — say so instead of crediting it.

### 6. Answer "how much data did this experiment use"

Resolve the DVC experiment name to its commit, read the lock at that commit, and
count the artifact that actually holds the number. The same directory usually
holds several near-identical counts for one scene (built set, eval snapshot,
train split before/after token prescan, the sampled mixture). Pick the right one
for the question — "before sampling" and "what training read" are different files.
See `references/dvc-experiment-data-audit.md`. When the question is instead *"what is this
produced sample/artifact and which requirement or plan clause authorized it"* — trace
artifact -> producing code -> re-derived rule -> doc clause -> gate state — use
`references/artifact-provenance-and-gates.md`; when the follow-up is *"where did these N come
from"*, its §3b chains the whole funnel (input census -> per-record gates -> dedup ->
thresholds) step by step.

Pitfall: a later experiment in the same lane may reuse the previous adapter and
only change the scoring stage. Diff it against the previous experiment commit
before calling its training set its own.

Pitfall: the worktree may already have been rebuilt for the next iteration, so the
score artifacts of the finished experiment are gone from the workspace. Recover
them from the DVC cache by the md5 the experiment's lock records (see
`references/dvc-experiment-data-audit.md`) before quoting that experiment's
metrics; and remember the two arms may not even share a gold set.

### 7. Read the run artifacts, not just the code

Uncommitted work is often explained by a live run.
directory (mtime-ordered), any `status.json` / metrics / report artifacts, and
processes:

```bash
ps -eo pid,etime,cmd | grep -Ei 'python|daxllm|train|vllm' | grep -v grep
ss -ltnp | grep <port>
```

A long-running job plus a growing log plus a `status.json` with `"status": "running"`
and per-scene counters is the strongest available statement of where the work
stands. Quote its numbers.

Pitfall: symlinked doc trees. `find docs/solutions -name '*.md'` returns nothing
when `docs/solutions` is a symlink to a docs store, because find does not follow
symlinks. Resolve the link (`find -L`, or `ls -la` to read the target) before
concluding "no docs were written".

### 8. Report with the three-way split

Group findings as **committed this window** / **in flight (uncommitted or running)** /
**stale or blocked**, one section per workstream, each with:
branch name + worktree path, what changed, the concrete numbers you verified,
and whether it is committed.

Close with the states a recap must not omit: base divergence (master ahead/behind
origin), dirty files in the primary checkout, long-running jobs still active, and
leftover untracked trees. Keep leftover-vs-current distinctions explicit — a
10-thousand-line diff from last month is not this week's work.

## Output Shape

1. Active workstreams, one per branch/worktree: path, what changed, verified numbers, commit state.
2. In-flight work: uncommitted size, running job + live counters, where the artifacts land.
3. Documentation/spec changes produced in the window.
4. States needing attention: base divergence, dirty primary checkout, stale leftovers, still-running jobs.

Prose + short inline lists. Concrete numbers over adjectives. No file dumps.

Copy-paste shell for the whole sweep, plus a signal glossary for DVC-style repos
and the symlinked-doc-store case: `references/multi-worktree-sweep.md`.

When the question is about *what data an experiment used* (per-scene sample
counts, which mix was sampled, whether the run retrained): `references/dvc-experiment-data-audit.md`.

## Pitfalls

- Treating `git branch -vv` ahead/behind as the recap: it excludes uncommitted work and ignores branches whose work sits only in a worktree.
- Reading ahead/behind from a vanished upstream: `[origin/x: gone]` means the remote branch was deleted, so those counts are meaningless — compare that branch against the base instead.
- Counting DVC experiment bookkeeping commits as feature commits.
- Crediting an old dirty worktree to the current window without checking file mtimes.
- Assuming a worktree lives under the repo root or under `.worktrees/` — read `git worktree list`.
- Treating "no files found under docs/" as "nothing documented" when the path is a symlink.
- Claiming a run finished because a log exists: check the tail for completion and the process table for a live PID.
- Explaining a produced count from prose or from how the number *looks*: grep the docs for the digit and you match unrelated counters. Find the artifact, then its producing function, then re-derive the number from the seed/quota/strata recorded in the protocol file.
- Saying an audit stage is done because its evidence artifact exists: the artifact is written before sign-off. Count filled decisions and check the signature/reviewer fields — 0 filled means the gate still blocks the next stage.
- Reporting only the endpoint of a funnel: give each step's count with the field that proves it, and derive units that exited by grouping per unit — subtracting the ids listed in a record-level failure set overstates the loss, since a unit can drop some records and still qualify on others.
- Re-quoting a figure from an earlier turn or a truncated tool output: re-read the artifact's keys in the turn you cite it, and publish an explicit correction when the stale figure was wrong.

## Verification

- [ ] Window stated explicitly and the base ref was fresh (fetch checked).
- [ ] Every worktree from `git worktree list` was inspected for branch, status, ahead-commits.
- [ ] Uncommitted diffs are dated, and stale leftovers are separated from current work.
- [ ] Running jobs and live counters are quoted from artifacts, not inferred.
- [ ] Every number in the recap traces to a command output re-read in the turn it is quoted.
