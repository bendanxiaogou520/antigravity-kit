# antigravity-kit

English | [简体中文](./README.zh-CN.md)

> Lightweight native hooks and productivity scripts for Antigravity: anti-amnesia memory guard, audio notifications, UTF-8 conversation title maintenance, silent Git auto-backup, and a cross-workspace memory protocol template.

Zero third-party dependencies, Windows-first, and fail-open by design (every hook exits `0` on unexpected errors so it never blocks your agent).

## Modules

| Module | Purpose | Trigger |
| :--- | :--- | :--- |
| `hooks/memory_guard.py` | Prunes `>7`-day logs & audits untracked projects, unsynced 48h Git diffs, and oversized (`>7.8 KB`) memory files on start; nudges once on `Stop` if substantial changes (`>=3` files, `>=150` lines, or new project dir) haven't been saved to memory | `SessionStart` / `Stop` |
| `hooks/sound_notify.py` | Plays a crisp sound when the agent asks a question (`ask_question`) and when a turn finishes (`Stop`), with 2s debounce, detached background playback, and `.sound_notify_muted` toggle | `PreToolUse` / `Stop` |
| `hooks/hooks.example.json` | Ready-to-adapt `hooks.json` configuration template | — |
| `scripts/rename-conversation.ps1` | Sets and verifies UTF-8 conversation titles via the local Antigravity `ConversationService` API | On demand |
| `scripts/auto_backup_watcher.pyw` | Windowless Windows background daemon: commits after 120s of quiet and pushes automatically when proxy or direct GitHub access is available | Startup / Scheduled Task |
| `templates/memory-sync/SKILL.md` | Cross-workspace central memory bank sync skill template (English + [简体中文](./templates/memory-sync/SKILL.zh-CN.md)) | `skills/` |

## Directory Structure

```text
antigravity-kit/
├── hooks/
│   ├── memory_guard.py          # Native anti-amnesia guard (SessionStart + Stop)
│   ├── sound_notify.py          # Native ask/done audio notifications (Windows winsound)
│   └── hooks.example.json       # Example hooks.json configuration
├── scripts/
│   ├── rename-conversation.ps1  # UTF-8 conversation title updater
│   └── auto_backup_watcher.pyw  # Windowless silent Git backup watcher
├── templates/
│   └── memory-sync/
│       ├── SKILL.md             # Cross-workspace memory sync skill (EN)
│       └── SKILL.zh-CN.md       # Cross-workspace memory sync skill (ZH)
├── .gitignore
├── LICENSE
├── README.md
└── README.zh-CN.md
```

## Quick Start

### 1. Enable Native Hooks (`hooks.json`)

Merge `hooks/hooks.example.json` into `~/.gemini/config/hooks.json` and replace `python` and script paths with your absolute paths (on Windows, use the direct `python.exe` path rather than the Microsoft Store stub):

- **Bilingual hook messages (`AGY_LANG`)**: `memory_guard.py` defaults to English (`AGY_LANG=en`). Set `AGY_LANG=zh` if you prefer Chinese reminders.
- **Custom workspace & memory paths**:
  - `AGY_WORKSPACES`: Semicolon-separated list of Git repositories to watch (defaults to current working directory).
  - `AGY_MEMORY_DIR`: Central memory bank folder path (defaults to `~/antigravity/.memory-bank`).
- **Quick mute**: Create an empty file named `.sound_notify_muted` inside `hooks/` to silence notification sounds; delete it to unmute.

### 2. Conversation Title Helper (Optional)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\rename-conversation.ps1" "1211 Done | feat | My Task Title"
```

Reads `ANTIGRAVITY_CONVERSATION_ID`, `ANTIGRAVITY_LS_ADDRESS`, and `ANTIGRAVITY_CSRF_TOKEN` injected by Antigravity, sends UTF-8 bytes, and verifies the saved title.

### 3. Silent Background Git Backup (Optional)

Set `AGY_BACKUP_REPOS` (semicolon-separated repo paths) and optional `AGY_PROXY_HOST` / `AGY_PROXY_PORT` (defaults to `127.0.0.1:7892`), then launch `scripts/auto_backup_watcher.pyw` with `pythonw.exe` or register it in Windows Task Scheduler.

## License

[MIT License](./LICENSE)
