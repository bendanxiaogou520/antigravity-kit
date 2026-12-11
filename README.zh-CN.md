# antigravity-kit

[English](./README.md) | 简体中文

> 给支持 Hooks 的 AI 编码客户端（Antigravity）用的一组轻量增强套件：防失忆守卫、交互提示音、中文标题自动维护、静默后台备份与跨工作区记忆模板。
> **Antigravity Efficiency & Anti-Amnesia Kit** — Native Python hooks, PowerShell title helper, silent Git backup watcher, and cross-workspace memory protocol template.

零第三方依赖，Windows 优先；钩子出错一律以 `0` 退出（fail-open），绝不阻塞或卡死客户端。

## 核心模块一览

| 模块 | 作用 | 触发时机 |
| :--- | :--- | :--- |
| `hooks/memory_guard.py` | 开场清理 `>7` 天过期日志并体检漏记项目/48h 未同步 Git/超 `7.8 KB` 文件；收尾检测新建目录或大改（`>=3` 文件或 `>=150` 行）未更新记忆时提醒补录一次 | `SessionStart` / `Stop` |
| `hooks/sound_notify.py` | AI 发起提问时播消息提示音，每轮结束准备继续派活时播完成提示音（2 秒防抖、无窗口后台播放，支持静音文件） | `PreToolUse` / `Stop` |
| `hooks/hooks.example.json` | 上述两个原生钩子的 `hooks.json` 配置模板 | — |
| `scripts/rename-conversation.ps1` | 调用本地 Antigravity ConversationService 自动设置 UTF-8 中文对话标题并回读校验 | 按需执行 |
| `scripts/auto_backup_watcher.pyw` | Windows 无窗口静默守护进程，文件静默 120 秒自动 `git commit`，检测到代理或直连可用时自动 `git push` | 开机自启 |
| `templates/memory-sync/SKILL.md` | 跨工作区中央记忆库同步规范模板（四类节点触发 + 状态快照原则） | 放入 `skills/` |

## 目录结构

```text
antigravity-kit/
├── hooks/
│   ├── memory_guard.py          # 原生防漏记守卫（SessionStart + Stop）
│   ├── sound_notify.py          # 原生提问 / 回合完成提示音（Windows winsound）
│   └── hooks.example.json       # hooks.json 配置模板
├── scripts/
│   ├── rename-conversation.ps1  # UTF-8 对话标题自动维护脚本
│   └── auto_backup_watcher.pyw  # Windows 无窗口静默 Git 自动备份守护
├── templates/
│   └── memory-sync/
│       └── SKILL.md             # 跨工作区记忆同步技能模板
├── .gitignore
├── LICENSE
└── README.md
```

## 快速开始

### 1. 启用原生钩子（`hooks.json`）

将 `hooks/hooks.example.json` 合并到 `~/.gemini/config/hooks.json`，把命令中的 `python` 与脚本路径替换为本机真实绝对路径（Windows 建议直接写 Python 3.12+ 绝对路径以避免 Microsoft Store 占位符干扰）：

- 通过环境变量自定义监控目录与记忆库位置：
  - `AGY_WORKSPACES`：要监控的 Git 仓库路径列表，多个用 `;` 分隔（默认当前工作目录）
  - `AGY_MEMORY_DIR`：中央记忆库目录路径（默认 `~/antigravity/.memory-bank`）
- 临时静音提示音：在 `hooks/` 目录下新建空文件 `.sound_notify_muted` 即可静音，删除恢复。

### 2. 对话标题维护（可选）

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scriptsename-conversation.ps1" "1211 🚧进行中 | 优化 | 示例标题"
```

自动读取客户端注入的 `ANTIGRAVITY_CONVERSATION_ID`、`ANTIGRAVITY_LS_ADDRESS` 与 `ANTIGRAVITY_CSRF_TOKEN`，使用 UTF-8 字节收发并校验回读结果。

### 3. 后台静默 Git 自动备份（可选）

设置环境变量 `AGY_BACKUP_REPOS`（多个仓库用 `;` 分隔）以及可选代理 `AGY_PROXY_HOST` / `AGY_PROXY_PORT`（默认 `127.0.0.1:7892`），用 `pythonw.exe` 运行 `scripts/auto_backup_watcher.pyw` 或加入 Windows 计划任务开机启动即可。

## 许可证

[MIT License](./LICENSE)
