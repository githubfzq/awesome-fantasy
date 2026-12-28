---
name: release-branch-feature-porting
description: Port a feature from one branch onto a pinned baseline.
version: 0.1.0
author: Reese.Fan, Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [git, branch-diff, porting, deployment, feature-flag, config-contract]
    related_skills: [internal-gitlab-repo-ops, docker-compose-service-ops]
---

# Release-branch feature porting

Move a feature that exists only on one branch onto the older branch a customer
deployment is actually pinned to, while keeping the config contract aligned
across the producer repo, the consumer repo, and the deployment repo.

## When to Use

- A customer deployment is pinned to an older release branch and the needed
  feature exists only on a newer branch; the user asks whether to deploy the
  newer branch instead, or to port the feature onto the pinned branch.
- The user asks to compare two long-diverged branches and judge whether one
  can replace the other for a deployment.
- The feature spans repos: a producer service on a new branch, a consumer
  service pinned to an old branch, and a deployment repo holding the config
  contract between them.

Don't use for: routine clone/fetch/checkout (see `internal-gitlab-repo-ops`),
or pure compose-file debugging (see `docker-compose-service-ops`).

## Procedure

### 1. Establish branch topology before judging feasibility

```bash
git merge-base origin/<baseline> origin/<feature>
git rev-list --count origin/<baseline>..origin/<feature>
git rev-list --count origin/<feature>..origin/<baseline>
git diff --shortstat origin/<baseline> origin/<feature>
```

Criterion: you can state in one sentence how far the branches diverged and in
which direction. If the baseline is an ancestor of the feature branch, the
feature branch is the baseline plus N commits, and the baseline's behavior is
a prefix of the feature branch's.

Pitfall: commit count is not blast radius. Hundreds of commits that are mostly
unrelated refactors mean "deploy the newer branch" is a far larger change
than "add the feature". Always read the diff stat too, and split it by
directory to see where the mass sits.

### 2. Scope the feature into a file set

Separate NEW files (the feature branch added them) from MODIFIED files (the
feature branch also changed them, possibly for unrelated reasons).

```bash
git diff --name-status origin/<baseline> origin/<feature> -- <path>
git diff --shortstat origin/<baseline> origin/<feature> -- <file>
```

New files added wholesale are portable VERBATIM. Modified files are NOT:
they carry the feature branch's own refactors, and copying them drags that
refactor into the baseline. For each modified file, extract the feature's
hunk and re-implement it in the baseline's idiom.

### 3. Re-implement integration points in the baseline's idiom

This is where ported features silently die. The feature branch's dispatch may
key off a different variable, flag, or code path than the baseline's.

- Read the baseline's dispatch site and the feature branch's dispatch site
  side by side; write down what each keys off.
- If they differ, the baseline's site is the one that runs at runtime. Add
  the feature's condition THERE, expressed in the baseline's terms.
- Trace the full runtime path from request entry to dispatch: request
  parameter → parser field → the dict or branch finally read.
- Verify the feature is REACHABLE in the target environment. An
  env-gated branch (e.g. `if DEPLOY_ENV == 'PRIVATE_DEV'`) may select a
  completely different code path the feature branch never touched, so a
  hunk added only to the feature branch's path is dead code in the
  baseline environment.

Criterion: for every ported hunk, name the exact baseline line that will
execute it and the request value that reaches it.

### 4. Verify the config contract on the CONSUMER side

The producer's repo often defines the config key; the consumer's repo reads
it. Grep the CONSUMER's source for the lookup and copy the key name
verbatim.

- Read the accessor implementation. A plain dict lookup (`self.config[url]`)
  means a new key needs no code change anywhere. A fixed schema, pydantic
  model, or explicit allow-list means the new key needs a code change too —
  plan it.
- Confirm the key's path in the global config file (often
  `<ROOT>.AI.<DEPLOY_ENV>.COMMON.CONFIG`) and that the consumer's env
  selection actually reaches that block. The upstream branch's own block
  for the customer's env may not contain the key at all — that is the
  expected state, not a bug.
- The deploy repo and the consumer repo must use the SAME key string.
  Verify by reading both sides' code, not by trusting the deploy-side
  naming convention.

### 5. Validate statically when the runtime isn't available

If the consumer's runtime deps can't be installed (heavy CV deps, wrong
Python version), do not abandon verification — do static checks and say
plainly which runtime verification is still owed.

```bash
python3 -c "import ast; ast.parse(open('file.py').read())"   # syntax
```

Plus an import-closure check: for every relative import in the ported files,
confirm the target module exists in the BASELINE tree. A relative import of
a module that only exists on the feature branch is the common breakage.

### 6. Branch, commit, and push

Create the port branch FROM the baseline, not from the feature branch:

```bash
git checkout -b <feature>/<name> origin/<baseline>
git checkout origin/<feature-branch> -- <new-file>   # port new files verbatim
# edit modified files in place
git add <paths> && git commit -m "..."
git push -u origin <branch>
```

Criterion: the branch's diff against the baseline shows only the feature's
files, and each modified file's diff is small relative to the feature
branch's own diff for that file.

### 7. Report the gap honestly

State separately: (a) what was statically verified, (b) what still needs a
real end-to-end run (build the image, send a request that exercises the new
path), (c) which consumer-side artifacts still need publishing (image build,
config in the deploy repo).

## Pitfalls

- A verbatim copy of the feature branch's modified file drags its unrelated
  refactors into the baseline. Port hunks, not files.
- The feature branch's dispatch site may be unreachable in the target
  environment (env-gated code path). Verify reachability by tracing
  request → dispatch under the target DEPLOY_ENV.
- Submodule pointers usually differ between two branches of the same repo.
  Check whether the difference touches the API the feature uses before
  planning a submodule bump; read the pinned source at both commits
  directly.
- A key name invented on the deploy side will not match the consumer's
  lookup; a dict lookup raises KeyError at request time, not at startup.
- The upstream branch having the feature does not mean the upstream's
  private/customer environment block configures it.
- A stale `.gitmodules` URL makes `git submodule update --init` clone the
  wrong thing or fail; clone the real repo and check out the pinned commit
  by SHA instead of trusting the recorded URL.

## Verification

- Topology stated numerically; file set enumerated; each ported hunk traced
  to a reachable baseline line; key name matched against consumer source;
  syntax and import-closure checks pass; runtime gap reported explicitly.

After a real porting task, record a reusable worked instance under
`references/` without credentials, customer identifiers, or private repository
content.
