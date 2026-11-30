---
name: housekeep
description: Pick pending GitLab issues in a repo (or group/epic), verify them against code and MRs, get an independent Fable review per issue, agree a plan with the user, then implement up to green MRs.
disable-model-invocation: true
argument-hint: "[repo|group path|&epic] [max issues, default 3]"
---

# Housekeep pending issues

Turn a backlog into a few green MRs without surprises. Nothing is written before the user
picks the issues at the checkpoint, and nothing goes past green MRs without an explicit
go-ahead.

`$ARGUMENTS`: an optional scope (a repo path, a group path or an `&epic`) and an optional
number of issues to shortlist (default 3). Without a scope, use the current repo's `origin`.

## 1. Sync and scope

- `git pull` on the default branch. In a worktree, resolve paths from `git rev-parse --show-toplevel`.
- List with `glab api --paginate` (`projects/<id>/issues` or `groups/<id>/issues`,
  `state=opened`). One page silently drops issues.
- Keep issues that are unassigned or assigned to the user. Skip Dependency Dashboards and
  issues assigned only to others.
- Note due dates, labels, and the epic each issue belongs to.

## 2. Verify state before proposing

The issue text is a claim, not a fact. For every candidate:

- Read the description and its latest notes.
- Look at linked and related MRs, merged and open, in every repo they touch.
- Grep `origin/main` (or `origin/test` for `-iac`/`-deploy` repos) for the code the issue cites.
- Check timing gates written in the issue, e.g. "after the next prod release". Check them
  against the running version, not the chart or the pipeline.
- Stale check, from the same reads plus memory and the parent epic (fetch each epic once):
  is the cited code still there in that shape? Did a later decision supersede the issue
  (epic note, sibling issue, merged MR, AGENTS.md, memory)? Is the target component retired,
  frozen or without consumers? Cite the evidence and its date against the issue's date.

Classify each one: **DO NOW**, **ALREADY DONE** (propose closing it), **STALE** (superseded
or no longer relevant; propose closing, with evidence), **RE-SCOPE** (the need is real, the
asked solution is wrong or oversized), **BLOCKED/TIMING**, **SOMEONE ELSE'S** (in progress by
another author), **NEEDS A DECISION**.

## 3. Shortlist

Pick up to N **DO NOW** issues. Prefer bugs with production impact, then due dates, then the
user's own. For each issue that would rank high but is excluded, write one line on why.
List every STALE and RE-SCOPE issue in one line each, for the checkpoint.

## 4. Independent review (Fable)

One `Plan` agent per shortlisted issue, `model: "fable"`, in parallel, at most 3. Each brief
contains the issue text (or the `glab` command that fetches it), repo paths and file:line
pointers. **Do not include your conclusion**: the review is only useful unanchored. Ask for:

- whether the issue is still valid on main, with evidence
- whether it still fits how the overall flow is designed today and where it is heading
  (point Fable at AGENTS.md, the portal doc and the epic, don't paste them): is the use case
  recurring or niche, is the solution proportionate, would a smaller change, a doc or
  "won't do" serve better
- the root cause, checked rather than restated
- the options and a recommendation
- the files and tests to change
- semver impact and risks
- the three solution-principle questions below, each answered explicitly

## Solution principles

These apply to the review and to the plan. A plan that ignores them is not ready.

- **Simplify before adding.** Can existing code be simplified or removed so the problem goes
  away? Prefer the smaller diff and fewer moving parts. A proposal that adds a layer must say
  why simplifying the existing code does not work. Keep it proportionate to the flow: a
  feature for a niche case, or a mechanism heavier than the problem, is a reason to re-scope
  or decline, not to build.
- **Standards and protocols: docs over custom code.** When the issue touches a standard
  (OAuth/OIDC and RFCs, A2A/MCP, HTTP semantics, SSE, the Redis protocol…), read the spec or
  the official guideline first. Follow the documented mechanism rather than a custom one, and
  cite the section.
- **Library problems: check upstream first.** Look for a newer version that fixes or
  simplifies the case: changelog, release notes, upstream issues. Prefer a version bump, a
  floor or an exclusion, or a documented option, to a local workaround. Example: a failover
  bug thought to need retry logic was mostly fixed by a redis-py minor upgrade, and the retry
  only covered what remained.

## 5. Checkpoint with the user

For each shortlisted issue:

- a 2-3 line TLDR
- the Fable suggestion, flagging where Fable disagrees with the issue or with you
- which solution principle applies, or "none"
- the stale verdict in one line: relevant, stale or re-scope, with the evidence

Then ask one `AskUserQuestion` (multiSelect) to choose the issues, plus any design choice
Fable left open. Offer "close as stale" or "re-scope" for the flagged issues. If Fable and your own evidence disagree, say so rather than picking one
silently. Write the plan file and call ExitPlanMode.

## 6. Implement up to green MRs

Per repo:

- Create a worktree under `~/.cache/claude-wt` (not `/tmp`) and set up the environment first
  (`uv sync`, `npm ci`, ...).
- **Reproduce first** when the cause is unverified. Use a real dependency in docker (Redis,
  Postgres, ...) when the bug lives in the client/server interaction, not a fake.
- Make the smallest change that follows the solution principles.
- Write tests, plus a **negative control**: revert the fix and show that the new tests fail.
  A test that passes without the fix guards nothing. Check that CI actually runs the tests:
  markers, extras and deselected jobs can silently skip them.
- Run the full suite and the linter.
- Commit as `type(scope): ✨ ...` (gitmoji after the type, or semantic-release ignores it).
  Add `Closes #N` only when this MR alone completes the issue, PROD included.
- Write the MR description in Italian (keep anglicisms such as "breaking change"): cause,
  change, tests, negative control, follow-ups.
- `glflow mr-wait <iid>` until green. On a red pipeline, read the failing job before
  retrying, and say when a failure is unrelated.
- For a library change, open the consumer MRs only after the release tag exists
  (`glflow wait-tag --mr <iid>`). Renovate races open MRs.

## 7. Stop and report

- Show a table: issue -> MR -> CI state -> what is left (merge, release, TEST, PROD, ops
  steps, decisions).
- Post a short status note on each issue (Italian), with open checkboxes for what remains.
  For issues the user agreed are stale, post the closing note with the evidence and close
  them; for re-scoped ones, rewrite the description with the smaller shape.
- **Stop here.** Merging, releases, TEST/PROD rollout, throwaway keys or probes, and any write
  to a shared environment need an explicit go-ahead. When given, follow the global rules:
  `glflow mr-merge`, `wait-tag`, `wait-image`, the manual `helm-install` on `main`, and verify
  the cluster rather than the pipeline. Revoke anything created for a probe.
- Never leave an issue closed while its PROD half is open. If `Closes #N` closed it early,
  reopen it and say why.
