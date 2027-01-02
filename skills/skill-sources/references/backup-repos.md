# Syncing local Hermes skills into the personal GitHub and company GitLab backup repos

Concrete commands for the workflow summarized in SKILL.md.

## 1. Change list from the curator ledger

```bash
python3 - <<'EOF'
import json, collections
ev = collections.defaultdict(lambda: {'create': None, 'last': None})
for line in open('/home/reese/.hermes/skills/.curator_ledger.jsonl'):
    d = json.loads(line); s = d['skill']; ts = d['ts'][:10]; e = ev[s]
    e['last'] = max(e['last'] or ts, ts)
    if d['action'] == 'create' and (e['create'] is None or ts < e['create']): e['create'] = ts
new = sorted((s, e['create'], e['last']) for s, e in ev.items() if e['create'])
upd = sorted((s, e['last']) for s, e in ev.items() if not e['create'])
EOF
```

- Ledger starts only when curation began (first entry date is the earliest reliable cutoff); skills created before it show as "unchanged" if untouched — say so instead of claiming they are new.
- `action: archive` means the skill moved to `~/.hermes/skills/.archive/` — list it as archived, do not copy it.
- If the user names a cutoff date, filter on `ts`; if the backup repo has a local clone, diff `skills/<name>` against `~/.hermes/skills/...` instead of trusting dates.

## 2. Ownership split (this user)

| Repo | Remote | Layout | What goes there |
|---|---|---|---|
| Personal GitHub | `git@github.com:githubfzq/awesome-fantasy.git` (branch `feat/update-hermes-skills-*`) | `skills/<name>/` | generic tools: repo-audit, explainer, research, docker/registry resilience, magpie CLI, docs, GPU reset, etc. |
| Company GitLab | `git@git.1datatech.cn:reese.fan/skills.git` (branch `feat/add-hermes-skills-*`) | repo root `<name>/` | company-environment skills (GitLab clone, OCR private deploy, IDP Studio migration) and all `daxllm-*` / `idp2-*` skills |

Each repo already has an unmerged feature branch with commits from other machines; always commit on top of the remote branch head.

## 3. Adding files without destroying the other machine's files

```bash
# new skill: copy whole dir
cp -a ~/.hermes/skills/<cat>/<name> skills/
# existing skill: merge (keeps remote-only references/, scripts/)
cp -a ~/.hermes/skills/<cat>/<name>/. skills/<name>/
```

Pitfall: `rm -rf skills/<name> && cp -a ...` stages deletions of reference files that exist only in the remote repo (e.g. a `references/` file authored on another machine). Recover with `git reset && git checkout -- skills && git clean -fdq skills`, then redo with the merge form.

## 4. GitHub access from this host

- HTTPS `github.com` through the local gost proxy can fail with `Proxy CONNECT aborted`, and the global `insteadOf https://github.com/ → https://gh-proxy.org/...` rewrite may hit a 522 mirror. Do not keep retrying HTTPS variants.
- SSH works: `GIT_CONFIG_GLOBAL=/dev/null git clone -b <branch> git@github.com:githubfzq/awesome-fantasy.git` (GIT_CONFIG_GLOBAL=/dev/null avoids the HTTPS rewrite). `ssh -T git@github.com` confirms auth.
- To read repo state without cloning: `curl --noproxy '*' https://api.github.com/repos/<owner>/<repo>/branches` (api.github.com is reachable directly).

## 5. Commit and push

```bash
cd <clone> && git add -A && git status --short
# check nothing unexpected is staged, especially deletions
 git commit -m "feat(skills): 同步本机新增通用技能并更新既有技能"
GIT_CONFIG_GLOBAL=/dev/null git push origin <branch>     # GitHub clone
```

Commit messages in Chinese; body lists the added/updated skill names. Company repo README: append a row per new skill to `## 当前 skills` and a bullet to `## 给 Agent 的约定`.
