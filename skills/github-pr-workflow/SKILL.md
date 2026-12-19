---
name: github-pr-workflow
description: "GitHub PR lifecycle: branch, commit, open, CI, merge."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [GitHub, Pull-Requests, CI/CD, Git, Automation, Merge]
    related_skills: [github-auth, github-code-review]
---

# GitHub Pull Request Workflow

Complete guide for managing the PR lifecycle. Each section shows the `gh` way first, then the `git` + `curl` fallback for machines without `gh`.

## Prerequisites

- Authenticated with GitHub (see `github-auth` skill)
- Inside a git repository with a GitHub remote

### Quick Auth Detection

```bash
# Determine which method to use throughout this workflow
if command -v gh &>/dev/null && gh auth status &>/dev/null; then
  AUTH="gh"
else
  AUTH="git"
  # Ensure we have a token for API calls
  if [ -z "$GITHUB_TOKEN" ]; then
    if _hermes_env="${HERMES_HOME:-$HOME/.hermes}/.env"; [ -f "$_hermes_env" ] && grep -q "^GITHUB_TOKEN=" "$_hermes_env"; then
      GITHUB_TOKEN=$(grep "^GITHUB_TOKEN=" "$_hermes_env" | head -1 | cut -d= -f2 | tr -d '\n\r')
    elif grep -q "github.com" ~/.git-credentials 2>/dev/null; then
      GITHUB_TOKEN=$(uv run python "${HERMES_HOME:-$HOME/.hermes}/skills/github/github-auth/scripts/git-credential-token.py")
    fi
  fi
fi
echo "Using: $AUTH"
```

### Extracting Owner/Repo from the Git Remote

Many `curl` commands need `owner/repo`. Extract it from the git remote:

```bash
# Works for both HTTPS and SSH remote URLs
REMOTE_URL=$(git remote get-url origin)
OWNER_REPO=$(echo "$REMOTE_URL" | sed -E 's|.*github\.com[:/]||; s|\.git$||')
OWNER=$(echo "$OWNER_REPO" | cut -d/ -f1)
REPO=$(echo "$OWNER_REPO" | cut -d/ -f2)
echo "Owner: $OWNER, Repo: $REPO"
```

---

## 1. Audit Branches and PRs

For requests to determine whether repository branches are merged, inspect the remote, not only local tracking refs. List remote branches and all PR states, then compare each non-default branch against the default branch:

```bash
gh api repos/OWNER/REPO/branches --paginate --jq '.[].name'
gh pr list --repo OWNER/REPO --state all --limit 100 --json number,title,headRefName,baseRefName,state,mergedAt,url
gh api repos/OWNER/REPO/compare/main...BRANCH --jq '{status,ahead_by,behind_by}'
```

A branch with `ahead_by: 0` has no commits unique to it, even if it is behind main; distinguish that from a branch with unmerged commits. Check the PR state separately because a branch may have been merged through a PR and later diverged.

## 2. Branch Creation

This part is pure `git` — identical either way:

```bash
# Make sure you're up to date
git fetch origin
git checkout main && git pull origin main

# Create and switch to a new branch
git checkout -b feat/add-user-authentication
```

Branch naming conventions:
- `feat/description` — new features
- `fix/description` — bug fixes
- `refactor/description` — code restructuring
- `docs/description` — documentation
- `ci/description` — CI/CD changes

## 3. Making Commits

Use the agent's file tools (`write_file`, `patch`) to make changes, then commit:

```bash
# Stage specific files
git add src/auth.py src/models/user.py tests/test_auth.py

# Commit with a conventional commit message
git commit -m "feat: add JWT-based user authentication

- Add login/register endpoints
- Add User model with password hashing
- Add auth middleware for protected routes
- Add unit tests for auth flow"
```

Commit message format (Conventional Commits):
```
type(scope): short description

Longer explanation if needed. Wrap at 72 characters.
```

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `ci`, `chore`, `perf`

## 4. Pushing and Creating a PR

### Push the Branch (same either way)

```bash
git push -u origin HEAD
```

### Fork Workflow (Cross-Repo PRs)

When the target repo is the upstream project and the work lives in your fork,
the branch must be pushed to the fork first, then the PR opened cross-repo
(`--head` accepts `owner:branch` to reference a branch in another repo):

```bash
# 1. Add the fork as a push remote (origin often points at the upstream)
git remote add fork https://github.com/<your-org>/<repo>.git

# 2. Push the branch to the fork
git push -u fork <branch>

# 3. Create the cross-repo PR from the fork's branch
gh pr create --repo <upstream-owner>/<repo> --base main \
  --head <your-org>:<branch> --title "..." --body "..."
```

Verify the pushed SHA before opening the PR:
`git ls-remote <fork> refs/heads/<branch>` must match local `HEAD`, and check
the PR's `headRefOid` after creation for a three-way match.

**Pushing through a GitHub mirror:** if direct HTTPS to github.com is blocked
and git has an `insteadOf` rewrite to a mirror (gh-proxy-style), plain
`git push https://github.com/...` either fails via the SSH rewrite or the
mirror prompts for a username. Push through the mirror with the gh token in
the header instead:

```bash
git -c http.extraHeader="Authorization: Bearer $(gh auth token)" \
  push https://gh-proxy.org/https://github.com/<owner>/<repo>.git <branch>
```

Send the token only to a mirror you configured yourself — never to arbitrary
proxies.

### Create the PR

**With gh:**

```bash
gh pr create \
  --title "feat: add JWT-based user authentication" \
  --body "## Summary
- Adds login and register API endpoints
- JWT token generation and validation

## Test Plan
- [ ] Unit tests pass

Closes #42"
```

Options: `--draft`, `--reviewer user1,user2`, `--label "enhancement"`, `--base develop`

**With git + curl:**

```bash
BRANCH=$(git branch --show-current)

curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/repos/$OWNER/$REPO/pulls \
  -d "{
    \"title\": \"feat: add JWT-based user authentication\",
    \"body\": \"## Summary\nAdds login and register API endpoints.\n\nCloses #42\",
    \"head\": \"$BRANCH\",
    \"base\": \"main\"
  }"
```

The response JSON includes the PR `number` — save it for later commands.

To create as a draft, add `"draft": true` to the JSON body.

### Review content before publishing

For a public repository, inspect the exact files being added before pushing:

- For a skill package, include its complete directory (`SKILL.md`, referenced documents, and scripts); verify relative links resolve and the PR file list matches the intended package contents.
- Scan only those intended files for credential-like literals, private network addresses, local home/user paths, and machine-specific endpoints. Do not read or add `.env` files or credential stores.
- Replace environment-specific values in shared copies with clear placeholders while preserving generic examples needed by the instructions. Mention the sanitization in the PR description.
- Run `git diff --check` and review the staged path list before committing.

### Prove a regression test is RED on the unpatched baseline

Before claiming a fix is locked by a new test, swap the unpatched source back in and confirm the new test FAILS, then restore the fix and confirm it passes:

```bash
cp src/x.mjs /tmp/x.fixed
# origin/main is the baseline the bug shipped in (or the pre-fix commit)
git show origin/main:src/x.mjs > src/x.mjs
node --test tests/x.test.mjs    # the new cases must FAIL here
cp /tmp/x.fixed src/x.mjs
node --test tests/x.test.mjs    # all green
```

A test that passes both before and after the fix is not testing the fix. This is the one cheap check that turns "I wrote a test" into "the test actually catches this bug."

## 5. Monitoring CI Status

### Check CI Status

**With gh:**

```bash
# One-shot check
gh pr checks

# Watch until all checks finish (polls every 10s)
gh pr checks --watch
```

**With git + curl:**

```bash
# Get the latest commit SHA on the current branch
SHA=$(git rev-parse HEAD)

# Query the combined status
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/status \
  | python -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Overall: {data['state']}\")
for s in data.get('statuses', []):
    print(f\"  {s['context']}: {s['state']} - {s.get('description', '')}\")"

# Also check GitHub Actions check runs (separate endpoint)
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/check-runs \
  | python -c "
import sys, json
data = json.load(sys.stdin)
for cr in data.get('check_runs', []):
    print(f\"  {cr['name']}: {cr['status']} / {cr['conclusion'] or 'pending'}\")"
```

### Poll Until Complete (git + curl)

```bash
# Simple polling loop — check every 30 seconds, up to 10 minutes
SHA=$(git rev-parse HEAD)
for i in $(seq 1 20); do
  STATUS=$(curl -s \
    -H "Authorization: token $GITHUB_TOKEN" \
    https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/status \
    | python -c "import sys,json; print(json.load(sys.stdin)['state'])")
  echo "Check $i: $STATUS"
  if [ "$STATUS" = "success" ] || [ "$STATUS" = "failure" ] || [ "$STATUS" = "error" ]; then
    break
  fi
  sleep 30
done
```

## 6. Auto-Fixing CI Failures

When CI fails, diagnose and fix. This loop works with either auth method.

### Step 1: Get Failure Details

**With gh:**

```bash
# List recent workflow runs on this branch
gh run list --branch $(git branch --show-current) --limit 5

# View failed logs
gh run view <RUN_ID> --log-failed
```

**With git + curl:**

```bash
BRANCH=$(git branch --show-current)

# List workflow runs on this branch
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  "https://api.github.com/repos/$OWNER/$REPO/actions/runs?branch=$BRANCH&per_page=5" \
  | python -c "
import sys, json
runs = json.load(sys.stdin)['workflow_runs']
for r in runs:
    print(f\"Run {r['id']}: {r['name']} - {r['conclusion'] or r['status']}\")"

# Get failed job logs (download as zip, extract, read)
RUN_ID=<run_id>
curl -s -L \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/runs/$RUN_ID/logs \
  -o /tmp/ci-logs.zip
cd /tmp && unzip -o ci-logs.zip -d ci-logs && cat ci-logs/*.txt
```

### Step 2: Fix and Push

After identifying the issue, use file tools (`patch`, `write_file`) to fix it:

```bash
git add <fixed_files>
git commit -m "fix: resolve CI failure in <check_name>"
git push
```

### Step 3: Verify

Re-check CI status using the commands from Section 4 above.

### Auto-Fix Loop Pattern

When asked to auto-fix CI, follow this loop:

1. Check CI status → identify failures
2. Read failure logs → understand the error
3. Use `read_file` + `patch`/`write_file` → fix the code
4. `git add . && git commit -m "fix: ..." && git push`
5. Wait for CI → re-check status
6. Repeat if still failing (up to 3 attempts, then ask the user)

## 7. Resolving Out-of-Date PRs and Publishing Without Git Push

After creating a PR, inspect its `mergeable` and `mergeStateStatus` fields with `gh pr view`. If it is conflicting, fetch the current target branch using SSH first; when SSH is unavailable, use the configured `gh-proxy.com` mirror for Git fetches. Merge the target branch into the PR branch, resolve each conflict by preserving both valid sides, commit the resolution, push the updated branch, then re-check that GitHub reports the PR as mergeable before merging.

Do not force-push a rewritten PR branch as a shortcut. If direct Git push is unavailable but authenticated `gh` API access works, the Git Database API can create or update a branch: create blobs for the intended files, create a tree based on the freshly fetched target tree, create a commit with the correct parent(s), and create or update the branch ref. For a conflict-resolution merge commit, include both target and PR heads as parents. Read the branch ref and PR state back before proceeding. Never forward a GitHub token to a proxy.

After merge, verify the PR state and merge commit through GitHub, fetch the latest target branch, fast-forward the local target branch, and confirm its SHA matches the remote tracking ref and the worktree is clean.

### When the maintainer says your change was already absorbed

A review comment like "this is already in main / rebase and drop the duplicate commits" means the net-new value of the PR has shipped upstream. Do NOT rebase to an empty PR and close — that discards the opportunity and reads as giving up.

Instead, re-scope the PR to genuine residual value:

1. Fetch latest main and diff your branch against it (`git diff origin/main...HEAD --stat`) to confirm what is truly already covered versus what is still unique. Do not trust the review text alone — verify against the code.
2. If nothing unique remains, probe the *landed* implementation for the same class of defect your original change was fixing. A feature can land with the bug still present in a fallback/branch that the maintainer's version handles less carefully than yours did. Write a stub/probe that exercises that branch with adversarial fixtures (missing price entries, colliding key prefixes, partial data) and compare output to the correct value.
3. Rebuild the branch on current main (`git reset --hard origin/main`), then apply ONLY the residual fixes as one clean commit the maintainer can cherry-pick — small, self-contained, with a test that goes RED on the unfixed baseline.
4. Update the PR title/body to describe what it now does (the residual fixes), and post a comment that answers each point of the maintainer's review item-by-item: done / already landed / out of scope / here's the residual bug I found.

This turns a dead PR into a small high-signal contribution the maintainer will actually merge.

## 8. Merging

**With gh:**

```bash
# Squash merge + delete branch (cleanest for feature branches)
gh pr merge --squash --delete-branch

# Enable auto-merge (merges when all checks pass)
gh pr merge --auto --squash --delete-branch
```

**With git + curl:**

```bash
PR_NUMBER=<number>

# Merge the PR via API (squash)
curl -s -X PUT \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER/merge \
  -d "{
    \"merge_method\": \"squash\",
    \"commit_title\": \"feat: add user authentication (#$PR_NUMBER)\"
  }"

# Delete the remote branch after merge
BRANCH=$(git branch --show-current)
git push origin --delete $BRANCH

# Switch back to main locally
git checkout main && git pull origin main
git branch -d $BRANCH
```

Merge methods: `"merge"` (merge commit), `"squash"`, `"rebase"`

### Enable Auto-Merge (curl)

```bash
# Auto-merge requires the repo to have it enabled in settings.
# This uses the GraphQL API since REST doesn't support auto-merge.
PR_NODE_ID=$(curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER \
  | python -c "import sys,json; print(json.load(sys.stdin)['node_id'])")

curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/graphql \
  -d "{\"query\": \"mutation { enablePullRequestAutoMerge(input: {pullRequestId: \\\"$PR_NODE_ID\\\", mergeMethod: SQUASH}) { clientMutationId } }\"}"
```

## 9. Complete Workflow Example

```bash
# 1. Start from clean main
git checkout main && git pull origin main

# 2. Branch
git checkout -b fix/login-redirect-bug

# 3. (Agent makes code changes with file tools)

# 4. Commit
git add src/auth/login.py tests/test_login.py
git commit -m "fix: correct redirect URL after login

Preserves the ?next= parameter instead of always redirecting to /dashboard."

# 5. Push
git push -u origin HEAD

# 6. Create PR (picks gh or curl based on what's available)
# ... (see Section 3)

# 7. Monitor CI (see Section 4)

# 8. Merge when green (see Section 6)
```

## Useful PR Commands Reference

| Action | gh | git + curl |
|--------|-----|-----------|
| List my PRs | `gh pr list --author @me` | `curl -s -H "Authorization: token $GITHUB_TOKEN" "https://api.github.com/repos/$OWNER/$REPO/pulls?state=open"` |
| View PR diff | `gh pr diff` | `git diff main...HEAD` (local) or `curl -H "Accept: application/vnd.github.diff" ...` |
| Add comment | `gh pr comment N --body "..."` | `curl -X POST .../issues/N/comments -d '{"body":"..."}'` |
| Request review | `gh pr edit N --add-reviewer user` | `curl -X POST .../pulls/N/requested_reviewers -d '{"reviewers":["user"]}'` |
| Close PR | `gh pr close N` | `curl -X PATCH .../pulls/N -d '{"state":"closed"}'` |
| Check out someone's PR | `gh pr checkout N` | `git fetch origin pull/N/head:pr-N && git checkout pr-N` |
