---
name: mr-review
description: "Review a colleague's GitLab merge requests (one or more URLs, often one per repo of the same feature) on three axes: Standards (simplicity, repo conventions, code smells), Spec (does it do what the issue asked), Upstream (does a library release, official doc or protocol standard already solve or dictate this). Verifies every finding against the real code, then fixes on the branch or comments, with a short note per MR. Use when the user asks to review an MR/merge request or pastes gitlab.com MR links for review."
---

Forked from Matt Pocock's `code-review` skill (MIT, see LICENSE; upstream commit 7739eae), adapted to GitLab MRs and extended with the Upstream axis and a fix-on-branch finish.

The philosophy behind every axis: **don't reinvent the wheel**. Prefer the simplest change that solves the real problem. Flag workarounds and patch-on-patch. Before accepting new code, ask whether a newer library version, an upstream feature, the official documentation or the protocol's standard already answers it. Small fixes for niche problems, never a big solution.

## 1. Gather

For each MR URL, with `glab api` (read-only):
- Title, description, source/target branch, head SHA, pipeline status, and the diff (`/merge_requests/:iid/diffs`), saved to the scratchpad.
- The issues it closes or references, plus the epic if the description names one. The issue often holds the design and its rationale: read it before calling anything overkill.
- Existing discussions, so you don't repeat a reviewer.
- A failed pipeline: read the failing job's log and say whether the failure is expected (e.g. waiting on another MR's release) or real.

When several MRs belong to one feature, review them together: the contract between them (values keys, Secret names, env names, versions) is where bugs hide.

## 2. Identify the sources

- **Standards:** the repo's `AGENTS.md` (and `CLAUDE.md`), `CONTRIBUTING.md`/`CODING_STANDARDS.md` if present, the "Code style" section of the global CLAUDE.md, and the existing helpers and patterns next to the changed code. Read the repo at `origin/<target>`, never a stale checkout.
- **Spec:** the issue(s) from step 1. None found → ask; still none → the Spec axis reports "no spec available".
- **Consumers:** the code that reads what the MR produces (the service settings an env var feeds, the chart a values key feeds, the image version a chart pins). Read them at the released tag or `origin/main` via `git show`/`glab api`.

## 3. Review: three axes in parallel

Spawn three sub-agents together, in the foreground, each with a fresh context and `model: fable`. Give each the diff paths, the repos' paths, the sources from step 2 and its brief. **Give them the code, not your conclusions.**

**Standards**, with the smell baseline below pasted in full:
"Report, per file/hunk, (a) breaches of a documented repo standard, citing file and rule; (b) baseline smells, naming the smell and quoting the hunk; (c) duplication of a helper or mechanism that already exists in the repo, quoting the existing one; (d) the same rule checked twice (schema + template + app, validator + type). Documented standards are hard, smells are judgement calls, and the repo overrides the baseline. Skip what tooling enforces. Under 400 words."

**Spec**:
"Report (a) requirements missing or partial; (b) behaviour not asked for (scope creep); (c) requirements implemented wrongly. Quote the spec line for each. Under 400 words."

**Upstream**, with web search allowed:
"For each library, tool, API or protocol the diff relies on or works around, report: (a) whether a newer release of a dependency we use already fixes or provides it (cite the changelog/release); (b) what the official documentation recommends, and whether the diff deviates; (c) what the protocol's spec says (RFC, OpenAPI, OAuth/OIDC, Kubernetes/Helm/KEDA/External Secrets docs…), where one applies; (d) whether it re-implements something a widely used library or the platform already does. Cite the URL for each. Report nothing you could not source. Under 400 words."

### Smell baseline (Fowler, _Refactoring_ ch.3)

Each smell reads *what it is* → *how to fix*:
- **Mysterious Name**: a name that doesn't reveal what it does or holds. → rename; if no honest name comes, the design's murky.
- **Duplicated Code**: the same logic shape in more than one hunk or file. → extract it, call it from both.
- **Feature Envy**: a method that reaches into another object's data more than its own. → move it onto the data it envies.
- **Data Clumps**: the same few fields or params travelling together. → bundle them into one type.
- **Primitive Obsession**: a primitive standing in for a domain concept. → give the concept its own small type.
- **Repeated Switches**: the same `switch`/`if`-cascade recurring. → polymorphism, or one shared map.
- **Shotgun Surgery**: one logical change forcing scattered edits. → gather what changes together.
- **Divergent Change**: one module edited for unrelated reasons. → split it.
- **Speculative Generality**: options, parameters or hooks for needs the spec doesn't have. → delete; inline back until a real need shows.
- **Message Chains**: long `a.b().c().d()` navigation. → hide the walk behind one method.
- **Middle Man**: a function that mostly delegates. → cut it, call the target direct.
- **Refused Bequest**: an implementer ignoring most of what it inherits. → composition instead.
- **Workaround on workaround** (ours): a fix compensating for another fix instead of removing the cause. → fix the cause, drop both.

## 4. Verify

Sub-agent output is a lead, not a finding. For each item:
- Open the cited line yourself, on the MR head or the consumer's released code. Drop what doesn't hold, and keep a short "checked, fine" list: it reassures the author.
- Check the claim against the issue's stated rationale; a choice the issue justifies is a question, not a finding.
- Rank within each axis: bug > simplification > nit. Keep the axes separate in the report; don't pick one winner across them.

Present the verified findings to the user, per MR and per axis, then ask how to finish: **fix on the branch**, **comment on the MR**, or **report only**.

## 5a. Fix on the branch

- A worktree per repo in `~/.cache/claude-wt/<repo>-mr` on the MR's source branch (`git fetch` first). Build every edit path from the worktree root.
- Make only the verified changes. No epic, issue or phase references in code or comments: state the reason.
- Prove the change is behaviour-preserving where it should be: run the repo's tests/linters, and diff the output before and after (e.g. `helm template` of the old head vs the new one with the real deploy values; it should be identical, or differ only where intended). A test that can't express a check (e.g. helm-unittest on schema errors) is removed only after you've shown the check rejects the bad input by hand.
- Commit with conventional commits plus gitmoji after the type (`refactor(scope): ♻️ …`), and push only after the user confirms. Before pushing, check that the remote head still equals the SHA you reviewed; if the author pushed meanwhile, rebase and re-verify.

## 5b. Comment

Inline discussions on the diff (`/merge_requests/:iid/discussions` with `position` from `diff_refs`), one per finding, plus one summary note. Show the drafts before posting.

## 6. Note to the author

One note per MR, in Italian, keeping anglicisms (breaking change, workaround, render…):
- What changed (or what is suggested), each with a one-line why.
- A "Verificato:" line with the actual results (tests, lint, render diff).
- No references to the epic or issues, and no "Generated with" line.
Draft in the scratchpad, show it to the user, post with `glab api …/notes` after confirmation. Then report the new heads and pipeline status once, without polling.
