---
name: memory-sync
description: >-
  Cross-workspace central memory bank sync specification. Trigger when new durable
  facts, architectural decisions, user corrections, or milestone completions occur
  to concisely update <YOUR_MEMORY_BANK> or project PROGRESS.md.
---

# Memory Sync (Cross-Workspace Memory Protocol)

## When to Write (4 Trigger Nodes — Avoid Noisy Mid-Debug Writes)
Skip updating the central memory bank on every minor edit during active debugging. Write only at these 4 nodes:
- **Corrections & Hard Rules (Immediate)**: User corrects you or sets a strict boundary -> append a row to `<YOUR_MEMORY_BANK>\lessons.md` with verbatim quote.
- **Major Decisions / Environment Changes (Immediate)**: Long-term stack choices, plugin installs, or tool path changes -> update `workspaceContext.md` / `userPreferences.md` / `progress.md` in place.
- **Milestone / Project Completion (Consolidated)**: Update `<PROJECT_DIR>\PROGRESS.md`, mark `✅` in `MEMORY.md`, and remove from `activeContext.md`.
- **Session Wrap-up / Topic Switch (Summary)**: Distill key decisions and rationale into `<YOUR_MEMORY_BANK>\recent.md`, pruning entries older than 7 days.
- **Native Safety Net (`memory-guard`)**: `SessionStart` audits stale diffs & prunes `>7`-day logs; `Stop` reminds once if substantial changes (`>=3` files / `>=150` lines / new dir) skipped memory sync.

## File Routing

| Category | Target File | Mode |
| :--- | :--- | :--- |
| Project trigger index | `<YOUR_MEMORY_BANK>\MEMORY.md` | One line per project (`✅` in place when done) |
| Profile & preferences | `<YOUR_MEMORY_BANK>\userPreferences.md` | Snapshot: overwrite in place |
| Paths, devices, tools | `<YOUR_MEMORY_BANK>\workspaceContext.md` | Snapshot: overwrite in place |
| Active focus & queue | `<YOUR_MEMORY_BANK>\activeContext.md` | Snapshot: active projects only |
| Rolling 7-day log | `<YOUR_MEMORY_BANK>\recent.md` | `## YYYY-MM-DD` bullets; keep last 7 days |
| Lessons & constraints | `<YOUR_MEMORY_BANK>\lessons.md` | Table row with verbatim quote |
| Milestones & plugins | `<YOUR_MEMORY_BANK>\progress.md` | Snapshot with real dates |

## Execution Rules
1. **Read before writing**: Inspect target file first; update snapshots in place without duplicating sections.
2. **Keep it tight**: Stay under 150 lines and **< 7.5 KB** per `.md` file to avoid 8 KB tool truncation.
3. **Verify timestamps**: Always use real system dates; never guess.
