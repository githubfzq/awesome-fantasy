---
name: magpie-provider-plugin-dev
description: "Magpie provider plugin fix: test, live-verify, deploy, PR."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [magpie, provider-plugin, magpie-providers-hub, qiniu]
    related_skills: [github-pr-workflow]
---

# Magpie Provider Plugin Development

## When to Use
Developing or fixing a provider channel inside `magpie-providers-hub`
(`/home/reese/projects/magpie-providers-hub`): changing a `src/<channel>.mjs`,
its tests or README, then verifying against real data and shipping — via the
fork + PR workflow to the upstream repo. Also use when a provider's usage/quota
card shows numbers that disagree with the provider's own console.

Also use when diagnosing an **installed** Magpie provider plugin's live
behavior (quota/usage card empty, sign-in or usage errors) without touching a
repo — Windows host layout, CLI probes from WSL, and the agy-cli quota
mechanism are in `references/installed-plugin-diagnosis.md`.

## Facts
- The user maintains a fork and submits cross-repo PRs to the upstream
  (`Gyl1219/magpie-providers-hub`). Work happens on the PR branch, pushed to
  the fork (`githubfzq/magpie-providers-hub`); the push remote for the fork is
  `fork`, not `origin` (origin points at the upstream). See `github-pr-workflow`
  § Fork Workflow for the push-through-mirror command.
- **Magpie runs the installed copy, not the repo:**
  `~/.config/magpie/plugins/node_modules/magpie-providers-hub/`. A repo-side
  fix is invisible until the file is copied there — and the installed copy can
  lag the repo by whole fixes.
- Plugin options (AK/SK and similar) live in the magpie config:
  `~/.config/magpie/plugins.json` → `plugins[i].options`.
- Tests per channel: `node --test tests/<channel>.test.mjs`. The suite stubs
  `fetch` with URL-substring matching. Test fixtures may carry
  `{{SECRET_...}}` placeholders that resolve to real API keys at runtime and
  must match the masked keys the stub returns — restore them when editing
  key-matching fixtures instead of substituting literals. **Tool output redacts
  key-shaped strings**, so reading a fixture line may show `***` or
  `{{SECRET_...}}` when the actual on-disk bytes are a clean literal (and
  vice-versa). When verifying what you wrote landed correctly, read the real
  bytes with `sed -n '<N>p' file | od -An -c` instead of trusting the redacted
  display; a redacted echo is not proof the file is wrong.

## Steps
1. **Fix in the repo**: `src/<channel>.mjs` (+ tests + README). Repo
   conventions: comments carry the *why*; usage-window fields are whitelisted
   to name/used/display/resetsAt/aside — numeric values must also go into
   `display` text; never attach a limit/percentage the provider does not
   actually grant.
2. **Unit tests**: `node --test tests/<channel>.test.mjs`, all green before
   moving on. Other channels' pre-existing failures in the full suite are
   noise — note them, don't chase them.
3. **Real-machine verification (before declaring done)**:
   - Read the channel's real credentials from the magpie config into a temp
     JSON file via in-memory code (execute_code/python) — never echo them;
     tool output redacts key-shaped strings, so displayed values are not
     trustworthy and must not be typed back.
   - Write a small `.mjs` that imports the fixed module and calls the channel
     function (`usage(credential, { options })` or similar), print the windows.
   - Compare against the provider's authoritative source (its console or its
     official API). Plugin numbers must match exactly, not "approximately".
4. **Deploy**: copy the changed source files to
   `~/.config/magpie/plugins/node_modules/magpie-providers-hub/` and verify
   with `diff -q`. Re-run the verification script against the installed copy's
   path. Tell the user to restart/reload magpie for it to take effect.
5. **Ship**: commit on the PR branch, push to the fork, open a new PR to the
   upstream (`gh pr create --repo <upstream> --head <fork-owner>:<branch>`).

## Pitfalls
- **Check `git status` and stage only intended files.** Runtime artifacts
  (e.g. `page/snapshot.js`) get rewritten by the running plugin and must never
  be committed.
- **Never compute a provider's quota/credits from cost data by hand.**
  Official deduction rules (off-peak multipliers, price coefficients, reset
  windows) live server-side; hand-rolled conversions drift from the console
  even when the arithmetic is textbook-correct. Read the provider's official
  quota endpoint and pass its numbers through verbatim; use cost-derived
  figures only as a degraded fallback, and never attach a limit to a fallback
  the provider did not grant. Worked example: `references/qiniu-credits.md`.
- **A fallback's degrade guard must trigger on ANY missing component, not only
  when the total is zero.** A cost/price fallback that returns a number whenever
  `points > 0` will silently undercount when only *some* billing items lack a
  price (e.g. 900k of 1M tokens unpriced → reports 10% of the true figure, still
  a positive number so the "all-missing" guard never fires). Track the count of
  unpriced tokens/items and bail to the safe caliber whenever that count is
  non-zero — a partial sum is a wrong number, not a smaller right one.
- **Match the account's own key with a strong discriminator, not a short
  prefix.** Matching a masked key by `startsWith(realKey.slice(0, 5))` compares
  only `sk-` plus ~2 random chars, so two keys on one account collide and one
  account's usage leaks into another. Use the visible tail (≥4 chars) plus a
  visible prefix of ≥6 chars; both are near-unique, a 5-char prefix is not.
- **Verify the deployed copy, not just the repo**: diff installed vs repo
  before trusting any live behavior, and re-verify after every deploy.
