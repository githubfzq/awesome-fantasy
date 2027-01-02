---
name: skill-sources
description: "Use when tapping, publishing, or backing up Hermes skills."
platforms: [macos, linux, windows]
---

# Hermes Skill Sources — Taps & Publishing

Managing where Hermes finds skills and how to publish them.

## Adding a GitHub Repo as a Skill Source (Tap)

```bash
hermes skills tap add owner/repo
```

This adds a tap — skills in the repo's `skills/` directory become discoverable via `hermes skills search` and installable via `hermes skills install`.

### ⚠️ Branch Constraint (Critical)

Taps **always use the repo's default branch** (set in GitHub Settings → Branches). There is no `--branch` parameter on `hermes skills tap add`. The source code confirms:

```python
# tools/skills_hub.py:822
default_branch = resp.json().get("default_branch", "main")
```

If your skills are on a non-default branch (e.g. `Skill`), they **will not be visible** through the tap.

### Workaround: Direct URL Install from Any Branch

```bash
hermes skills install https://raw.githubusercontent.com/owner/repo/branch-name/skills/skill-name/SKILL.md
```

`hermes skills install` accepts a direct HTTP(S) URL to a SKILL.md file, so you can install from any branch using a `raw.githubusercontent.com` link. This bypasses the tap entirely.

### Manage Taps

```bash
hermes skills tap list          # Show configured taps
hermes skills tap remove owner/repo  # Remove a tap
```

Taps are stored in `~/.hermes/skills/.hub/taps.json` (internal, read-only via tools).

## Publishing Skills to a GitHub Repo

```bash
hermes skills publish <skill-path> --to github --repo owner/repo
```

### ⚠️ Branch Constraint (Same Issue)

Publishing also uses the **default branch** as the base:

```python
# hermes_cli/skills_hub.py:1578
default_branch = resp.json().get("default_branch", "main")
```

The publish workflow:
1. Forks the target repo
2. Creates a new branch `add-skill-<name>` from the default branch
3. Uploads skill files to `skills/<name>/`
4. Creates a PR

## Recommended Workflow: Separate Branch for Skills

If you keep skills on a non-default branch (e.g. `Skill`):

1. **Change the default branch** on GitHub to the skills branch while developing
2. **Merge** the skills branch into `main` when ready for production
3. **Use direct URL installs** (`hermes skills install https://raw.githubusercontent.com/...`) for ad-hoc installs from any branch

## Backing Up Local Hermes Skills to Git Repos

When the user asks "what new/updated skills are there, sync them to my backup repos":

1. **Derive the change list from the curator ledger**, not from file mtimes: `~/.hermes/skills/.curator_ledger.jsonl` is JSONL with `ts`, `skill`, `action` (`create` / `patch` / `write_file` / `archive`). A skill whose first `create` event exists is NEW; a skill with only `patch`/`write_file` is UPDATED. Cross-check that the skill dir still exists on disk (archived skills live in `~/.hermes/skills/.archive/` and must not be copied).
2. **Split by ownership before touching either repo** — this user's standing split: 通用工具类 → personal GitHub repo (`githubfzq/awesome-fantasy`, skills live under `skills/<name>/`); 公司环境相关 + daxllm / idp2 项目相关 → company GitLab repo (`git@git.1datatech.cn:reese.fan/skills.git`, skills at repo root). Skills for one repo may sit anywhere under `~/.hermes/skills/` (category subdirs like `devops/`, `software-development/`), so locate them with `find ~/.hermes/skills -maxdepth 3 -type d -name <skill> -not -path '*/.archive/*'`.
3. **Push onto the existing unmerged branch** in each repo, never onto master/main: `git fetch origin`, `git branch -r` to find it, `git checkout -b <branch> origin/<branch>`, commit in Chinese, push. Both repos typically already have another machine's commits on that branch — commit on top, do not reset.
4. **Merge existing skills file-by-file, never `rm -rf` + copy the whole dir**: the other machine may have added reference files this machine lacks, and wholesale replacement stages deletions of them. Use `cp -a <src>/. <dst>/` over the checked-out copy. Brand-new skills can be `cp -a`'d whole.
5. **Scan skills bound for the personal repo for secrets/internal hosts** (`git.1datatech.cn`, `10.x`, `192.168.x`, `AKID`, `AccessKey`) before staging; company hostnames are fine only in the company repo.
6. **Update the company repo's README** — it has a `## 当前 skills` table and a `## 给 Agent 的约定` bullet list; append rows/bullets for every added skill.

See `references/backup-repos.md` for the concrete commands and the SSH-vs-HTTPS clone pitfall.

## Quick Reference

| Action | Command |
|--------|---------|
| Add tap | `hermes skills tap add owner/repo` |
| Install from branch | `hermes skills install https://raw.githubusercontent.com/owner/repo/branch/skills/name/SKILL.md` |
| Publish skill | `hermes skills publish path --to github --repo owner/repo` |
| List taps | `hermes skills tap list` |
| Remove tap | `hermes skills tap remove owner/repo` |