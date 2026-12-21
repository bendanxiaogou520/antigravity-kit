<div align="center">
  <img src="./assets/logo.svg" alt="antigravity-kit logo" width="96" height="96" />
  <h1>antigravity-kit</h1>
  <p><b>Native lifecycle hooks &amp; zero-dependency automation kit for Antigravity</b></p>
  <p>Anti-amnesia memory guard · Audio notifications · UTF-8 title helper · Silent Git backup</p>

  <p>
    <a href="https://github.com/bendanxiaogou520/antigravity-kit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/bendanxiaogou520/antigravity-kit/ci.yml?style=flat-square&logo=githubactions&logoColor=white&label=CI" alt="CI Status" /></a>
    <a href="https://github.com/bendanxiaogou520/antigravity-kit/stargazers"><img src="https://img.shields.io/github/stars/bendanxiaogou520/antigravity-kit?style=flat-square&logo=github" alt="GitHub Stars" /></a>
    <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-007AFF?style=flat-square" alt="MIT License" /></a>
    <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?style=flat-square&logo=windows&logoColor=white" alt="Windows" />
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/Dependencies-Zero-34C759?style=flat-square" alt="Zero Dependencies" />
  </p>

  <p>English | <a href="./README.zh-CN.md">简体中文</a></p>
</div>

---

## Why `antigravity-kit`?

| Pain Point | Without `antigravity-kit` | With `antigravity-kit` |
| :--- | :--- | :--- |
| **Memory drift** | Agent forgets to record new projects or big refactors; log files bloat past 8 KB and get truncated | `SessionStart` prunes `>7`-day logs & audits stale Git diffs; `Stop` nudges once when `>=3` files or `>=150` lines go unrecorded |
| **Missing prompts** | You look away while the agent works and miss `ask_question` prompts or turn completions | `sound_notify.py` plays distinct non-blocking Windows chimes on questions and turn ends (with 2s debounce & instant mute) |
| **Messy titles & backups** | Generic conversation titles and forgotten `git push` commits | `rename-conversation.ps1` sets UTF-8 titles; `auto_backup_watcher.pyw` commits silently after 120s quiet and pushes via proxy or direct |

## How It Works

```mermaid
flowchart LR
  A["SessionStart"] --> B["memory_guard.py<br/>Prune &gt;7d logs + audit Git &amp; sizes"]
  C["Agent asks question"] --> D["sound_notify.py --event ask<br/>Messaging chime (non-blocking)"]
  E["Turn ends (Stop)"] --> F{"Substantial diff<br/>without memory edit?"}
  F -- Yes --> G["Inject 1 reminder to sync"]
  F -- No --> H["sound_notify.py --event stop<br/>Calendar chime"]
```

## Quick Start (One-Command Install)

```powershell
git clone https://github.com/bendanxiaogou520/antigravity-kit.git
cd antigravity-kit
.\install.ps1
```

- Automatically locates your real `python.exe` (bypassing the Microsoft Store `WindowsApps` stub).
- Copies `memory_guard.py` and `sound_notify.py` into `~/.gemini/config/hooks/` and merges them cleanly into `~/.gemini/config/hooks.json` without overwriting your existing hooks.
- Prefer Chinese hook reminders? Run `.\install.ps1 -Lang zh`. Want to remove them? Run `.\install.ps1 -Uninstall`.

<details>
<summary><b>Manual Setup &amp; Optional Scripts</b></summary>

1. Merge `hooks/hooks.example.json` into `~/.gemini/config/hooks.json` with your absolute `python.exe` and script paths.
2. **Rename conversation title**:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\rename-conversation.ps1" "1211 Done | feat | My Task"
   ```
3. **Silent Git backup daemon**: Set `AGY_BACKUP_REPOS` (semicolon-separated) and optional `AGY_PROXY_HOST` / `AGY_PROXY_PORT`, then run `scripts/auto_backup_watcher.pyw` with `pythonw.exe`.

</details>

## Configuration & Environment Variables

| Variable / File | Purpose | Default |
| :--- | :--- | :--- |
| `AGY_LANG` | Hook message language (`en` or `zh`) | `en` |
| `AGY_WORKSPACES` | Semicolon-separated Git repo paths for `memory_guard.py` | Current working dir |
| `AGY_MEMORY_DIR` | Central memory bank directory path | `~/antigravity/.memory-bank` |
| `AGY_BACKUP_REPOS` | Semicolon-separated repo paths for `auto_backup_watcher.pyw` | `~/antigravity` |
| `AGY_PROXY_HOST` / `AGY_PROXY_PORT` | Local proxy check before `git push` | `127.0.0.1` / `7892` |
| `hooks/.sound_notify_muted` | Create this empty file to mute audio notifications | Unmuted |

## Directory Structure

```text
antigravity-kit/
├── assets/logo.svg
├── hooks/
│   ├── rehydrate_after_compact.py # Post-compaction context rehydration hook (PreInvocation)
│   ├── memory_guard.py            # SessionStart audit + Stop anti-amnesia gate
│   ├── sound_notify.py            # Detached Windows sound notifications
│   └── hooks.example.json         # Manual hooks.json template
├── scripts/
│   ├── rename-conversation.ps1  # UTF-8 ConversationService title updater
│   └── auto_backup_watcher.pyw  # Windowless Git auto-commit/push daemon
├── templates/memory-sync/
│   ├── SKILL.md                 # Cross-workspace memory skill (EN)
│   └── SKILL.zh-CN.md           # Cross-workspace memory skill (ZH)
├── install.ps1                  # One-command installer / uninstaller
└── .github/workflows/ci.yml     # Automated syntax & contract checks
```

## FAQ

- **Will a broken hook ever block Antigravity?** No. Both `memory_guard.py` and `sound_notify.py` wrap execution in fail-open handlers and always exit `0`.
- **Does `memory_guard.py` interrupt small edits or pure Q&A?** No. `Stop` only triggers when a new project directory appears or `>=3` business files / `>=150` lines changed without updating your memory bank.
- **What does `hooks/rehydrate_after_compact.py` do?** A clean-room MIT `PreInvocation` hook that automatically restores relevant file context after Antigravity compacts a long conversation, preventing lossy compaction amnesia.

## Companion Projects
- **[antigravity-hakimi-suite](https://github.com/bendanxiaogou520/antigravity-hakimi-suite)**: Dual-skin native Windows desktop pet (`HakimiPet`) + `Hakimi Starlight` Light/Dark theme plugin.

## Contributing & License

Issues and PRs are welcome — see [CONTRIBUTING.md](./CONTRIBUTING.md). Licensed under the [MIT License](./LICENSE).
