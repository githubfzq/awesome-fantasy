# Rewriting the author of commits already made

Goal: every commit on the branch shows the user's identity as both author and
committer, while the **content** (tree hash) and the **author dates** stay
exactly as they were.

## Recipe

### 1. Set the identity the rewritten commits should carry

```bash
git config user.name "Firstname Lastname"
git config user.email "user@example.com"
git config --global user.name "Firstname Lastname"
git config --global user.email "user@example.com"
```

The rebase will use this for the *committer*; the script below supplies the
*author* explicitly.

### 2. Back up the branch and record the tree hash

```bash
git branch backup/pre-author-fix <branch>
git rev-parse <branch>^{tree}     # must be unchanged at the end
```

### 3. Capture the original dates in replay order

A rebase replays commits oldest-first, so the metadata file is built with
`--reverse`:

```bash
git log --reverse --format='%aI|%cI' <base>..<branch> > dates.txt
```

Store **dates only**. If you also store the original author name and feed it
back into the amend, you will silently re-apply the wrong author — that is
the most common way this recipe fails.

This failure is invisible in the rebase output: the replay prints the
*original* `Author:` line regardless of what the amend does, so the
transcript looks fine while the commit still carries the old identity. Read
the identity back with an explicit format specifier instead of trusting the
transcript:

```bash
git log --format='%h | A:%an <%ae> | C:%cn <%ce>' <base>..<branch>
```

`%an`/`%ae` are the author and `%cn`/`%ce` the committer, so one command
proves both. If the author is still the old name, the metadata file was
built wrong — fix it and re-run the rebase **from the backup branch** rather
than amending the already-rewritten commits. A corrective rebase over
already-rewritten commits leaves their committer dates at the first pass's
value, so the timeline stops matching the original work.

Rebase the whole branch in one pass for the same reason: a second corrective
pass leaves the first pass's committer timestamps behind.

### 4. Write the per-commit re-stamp helper

```bash
#!/usr/bin/env bash
set -euo pipefail
DATES_FILE="${DATES_FILE:?DATES_FILE not set}"

IFS='|' read -r author_date committer_date < <(head -n 1 "$DATES_FILE")
# Drop the consumed line so the next replayed commit reads its own entry.
tail -n +2 "$DATES_FILE" > "${DATES_FILE}.tmp"
mv "${DATES_FILE}.tmp" "$DATES_FILE"

GIT_AUTHOR_DATE="${author_date}" \
GIT_COMMITTER_DATE="${committer_date}" \
git commit --amend --no-edit \
    --author="Firstname Lastname <user@example.com>"
```

`--author` sets the author; `GIT_AUTHOR_DATE` / `GIT_COMMITTER_DATE` keep the
timestamps; `--no-edit` keeps the message.

### 5. Run the rebase

```bash
DATES_FILE=dates.txt GIT_SEQUENCE_EDITOR=true \
  git rebase --exec './restamp_author.sh' <base>
```

`GIT_SEQUENCE_EDITOR=true` skips the interactive editor for the todo list.
`--exec` runs the helper once per replayed commit.

### 6. Verify

```bash
git log --format='%h | A:%an <%ae> | C:%cn <%ce> | aD:%ad' --date=iso <base>..<branch>
git rev-parse <branch>^{tree}            # must equal the hash from step 2
git diff backup/pre-author-fix <branch> --stat   # must be empty
```

Three independent checks: the identity is right, the tree hash is unchanged,
and the diff against the backup is empty.

### 7. Clean up

```bash
git branch -D backup/pre-author-fix
```

## Publishing the corrected history

Only the commit that was already published needs replacing on the remote. Find
its rewritten equivalent (same message, same tree hash, same parent) and push
just that:

```bash
# rewritten equivalent of the published tip
git log --format='%h %s %T' <base>..<branch>

git push --force-with-lease=<branch>:<published-sha> \
  origin <rewritten-sha>:<branch>
```

Passing the explicit published SHA as the lease means the push aborts if the
remote branch changed underneath you. Newer local commits stay local until
you are ready to publish them.

Verify afterwards:

```bash
git ls-remote --heads origin <branch>
git fetch origin <branch>
git log --format='%h | A:%an <%ae>' -1 origin/<branch>
```
