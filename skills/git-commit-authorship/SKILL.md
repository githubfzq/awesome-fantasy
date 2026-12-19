---
name: git-commit-authorship
description: Use when commit authorship or identity is wrong.
version: 1.0.0
metadata:
  hermes:
    tags: [git, commit, authorship, identity, rebase, force-push]
    related_skills: [requesting-code-review, github]
---

# Committing with the right authorship

Every commit an agent makes carries an author and a committer. When either is
wrong the fix is not "edit the message" — the metadata itself has to change,
which means rewriting history.

## When to Use

- The user says the commit information is wrong, names the wrong author, or
  supplies their own name/email for the first time.
- You are about to make the first commit in a repo and need to know whose
  identity will be stamped on it.
- Commits you already pushed need their authorship corrected.

## 1. Establish the identity BEFORE the first commit

Never assume the identity. Ask git what it will use, then compare it against
what the user actually is:

```bash
git var GIT_AUTHOR_IDENT        # effective identity for the next commit
git config user.name; git config user.email          # local scope
git config --global user.name; git config --global user.email
```

A repo-local `user.name`/`user.email` overrides the global one and is
frequently left behind by whoever last worked in the checkout — it may name a
different person entirely. Prior commit history is evidence of who wrote
*those* commits, not of who should author *yours*.

If the effective identity is not the user's, set it before committing:

```bash
git config user.name "Firstname Lastname"
git config user.email "user@example.com"
git config --global user.name "Firstname Lastname"   # so other repos agree
git config --global user.email "user@example.com"
```

Set both scopes: the local one fixes this repo, the global one stops the same
mistake recurring in the next repo.

## 2. Rewrite authorship of commits already made

Rewriting must preserve the **content** and the **author dates**. Preserve
dates so the history still reads as a timeline of when the work happened.

See `references/git-author-rewrite.md` for the full recipe (rebase with
`--exec`, the per-commit metadata file, verifying the tree hash, and the
force-push with an explicit lease).

## 3. Push the corrected history safely

```bash
git push --force-with-lease=<branch>:<expected-remote-sha> origin <new-sha>:<branch>
```

`--force-with-lease` fails if the remote moved since you looked, so it
refuses to clobber someone else's work. Always pass the expected SHA rather
than using bare `--force`.

When only some commits were already published, push just the rewritten
equivalent of the published tip and keep the newer local commits local — you
can force-push one commit without publishing the rest.

## Pitfalls

- Repo-local git config outranks global config and survives across sessions.
  Check `git var GIT_AUTHOR_IDENT`, not just `git config --list`. Run that
  check **before the first commit of a task**, not after the user complains —
  the identity is cheap to set up front and expensive to rewrite afterwards.
- `git commit --amend --author=...` changes only the author; the committer
  still comes from config. Fix both or the commit still names two people.
- A rebase that rewrites commits rewrites SHAs for everything after it too —
  the whole branch moves, and any remote copy becomes stale.
- Never rewrite commits that are not yours to rewrite: `main` and other
  shared branches keep their original history. Restrict the rewrite to the
  branch you created. Prior commits by a *different* person are evidence of
  who wrote those, not a template for who should write yours.
- `--force-with-lease` without an explicit expected SHA behaves like
  `--force` against the stale remote-tracking ref; pass the SHA you verified.
- After rewriting, compare tree hashes, not diffs of the branch: identical
  tree hash is the proof that content did not change.
- Verify the identity with an explicit format specifier
  (`git log --format='%h | A:%an <%ae> | C:%cn <%ce>'`). The rebase transcript
  prints the *original* author line regardless, so it cannot confirm the
  rewrite landed.
