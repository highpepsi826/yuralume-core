# Antigravity-specific

Antigravity loads `AGENTS.md` and this file automatically as workspace rules.
All rules in `AGENTS.md` apply to Antigravity unchanged; this file only adds
what is specific to Antigravity. Do not restate `AGENTS.md` rules here — a
second copy drifts (see `docs/atlas/invariants.md`, "AGENTS.md 與 CLAUDE.md 的
重複內容").

## Start here — every task

Same order as `CLAUDE.md` "Start here":

1. `git status --short` and `git log -1 --oneline`.
2. `.codex-round.md` — resume from its `Next action`; do not redo completed
   inventory. Read `待修.md` only when it applies.
3. `docs/atlas/INDEX.md` before scanning `src/`, then the "First stop" table in
   `AGENTS.md` (bug → `PENDING_FIXES.md`, idea → `IDEAS_BACKLOG.md` and
   `FORK_DELTA.md`, upstream → `FORK_DELTA.md`, must-not-break →
   `docs/atlas/invariants.md`).

## Working alongside Codex and Claude Code

- Three assistants share this repository: Codex, Claude Code, and Antigravity.
  They coordinate only through committed files; there is no live channel.
- Mark every new entry in `.codex-round.md`, `UPDATE_PROGRESS_LOG.md`,
  `IDEAS_BACKLOG.md`, and `PENDING_FIXES.md` with `(by Antigravity)`.
- `.codex-round.md` is the shared live checkpoint. Update it after each
  verified small step with the exact next action, test result, changed files,
  and any blocker, so another assistant can continue.
- Do not edit files another assistant has left uncommitted unless the owner
  says so. Stage explicitly by path; never `git add -A` over someone else's
  dirty work.
- `.claude/` is gitignored and machine-local; Antigravity does not load
  `CLAUDE.md` or `.claude/agents/`. Antigravity's equivalents live in this file
  and `.agents/agents/`.

## Models and subagents

Antigravity offers Claude Opus and Sonnet in this setup (no Haiku).

| Role | Model | Definition |
|---|---|---|
| Main session (design, review, release) | Opus | — |
| `scanner` — read-only evidence gathering | Sonnet | `.agents/agents/scanner.md` |
| `implementer` — executes an approved design checklist | Sonnet | `.agents/agents/implementer.md` |

If a definition is not discovered automatically, define the subagent from the
file body for that conversation and pick the model from the table. Subagents
never commit, push, or deploy; the main session owns review and release.

## Antigravity sandbox

- Commands run in a sandbox without network by default. SSH to the OVH host,
  GitHub/GHCR, and the Coolify API need the owner's per-command approval; run
  only that single step outside the sandbox and keep build/test steps inside.
- A server started inside the sandbox is reachable only from the same command;
  start and probe it in one command.
- The owner-facing PowerShell rules in `AGENTS.md` still apply to every
  command handed to the owner.
