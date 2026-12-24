<div align="center">
  <img src="./assets/logo.svg" alt="antigravity-kit logo" width="96" height="96" />
  <h1>antigravity-kit</h1>
  <p><b>Antigravity 原生生命周期钩子与零依赖自动化增强套件</b></p>
  <p>防失忆记忆守卫 · 提问/完成提示音 · UTF-8 中文标题维护 · 静默后台 Git 自动备份</p>

  <p>
    <a href="https://github.com/bendanxiaogou520/antigravity-kit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/bendanxiaogou520/antigravity-kit/ci.yml?style=flat-square&logo=githubactions&logoColor=white&label=CI" alt="CI Status" /></a>
    <a href="https://github.com/bendanxiaogou520/antigravity-kit/stargazers"><img src="https://img.shields.io/github/stars/bendanxiaogou520/antigravity-kit?style=flat-square&logo=github" alt="GitHub Stars" /></a>
    <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-007AFF?style=flat-square" alt="MIT License" /></a>
    <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?style=flat-square&logo=windows&logoColor=white" alt="Windows" />
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/Dependencies-Zero-34C759?style=flat-square" alt="Zero Dependencies" />
  </p>

  <p>简体中文 | <a href="./README.en.md">English</a></p>
</div>

---

## 为什么做 `antigravity-kit`？

| 常见痛点 | 没有 `antigravity-kit` | 装上 `antigravity-kit` |
| :--- | :--- | :--- |
| **记忆漏记与截断** | 做完新项目忘了写记忆，日志越攒越大超过 8 KB 被截断 | `SessionStart` 自动清理 `>7` 天旧日志并体检漏记 Git 改动；`Stop` 在 `>=3` 文件或 `>=150` 行大改未记时自动拦查一次 |
| **错过提问与完成** | 挂机等 AI 干活时低头玩手机，错过选择题或回合结束 | `sound_notify.py` 在提问与每轮结束时后台零阻塞播提示音（带 2 秒防连响与静音开关） |
| **标题杂乱 / 忘推送** | 对话标题杂乱，改完代码经常忘记提交推送 | `rename-conversation.ps1` 自动维护 UTF-8 中文标题；`auto_backup_watcher.pyw` 静默 120 秒自动提交并随代理补推 |

## 工作流程

```mermaid
flowchart LR
  A["SessionStart 开场"] --> B["memory_guard.py<br/>清 &gt;7天日志 + Git/体积体检"]
  C["AI 发起提问"] --> D["sound_notify.py --event ask<br/>播放消息提示音（零阻塞）"]
  E["本轮结束 (Stop)"] --> F{"大改动且未写记忆?"}
  F -- 是 --> G["提醒 AI 精简补录记忆"]
  F -- 否 --> H["sound_notify.py --event stop<br/>播放完成提示音"]
```

## 一键安装（一行命令搞定）

```powershell
git clone https://github.com/bendanxiaogou520/antigravity-kit.git
cd antigravity-kit
.\install.ps1 -Lang zh
```

- 自动定位本机真实 `python.exe`（自动跳过微软商店 `WindowsApps` 占位符）。
- 自动复制 `memory_guard.py` 与 `sound_notify.py` 到 `~/.gemini/config/hooks/`，并安全合并到 `~/.gemini/config/hooks.json`（完整保留你原有的其他钩子）。
- 支持 `-Lang en`（默认英文）与 `-Uninstall` 一键卸载。

<details>
<summary><b>手动配置与可选脚本</b></summary>

1. 参考 `hooks/hooks.example.json` 手动合并到 `~/.gemini/config/hooks.json`。
2. **对话标题维护**：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\rename-conversation.ps1" "1211 ✅已完成 | 优化 | 示例标题"
   ```
3. **无窗口后台 Git 自动备份**：设置环境变量 `AGY_BACKUP_REPOS`（多个仓库用 `;` 分隔）与 `AGY_PROXY_HOST` / `AGY_PROXY_PORT`，用 `pythonw.exe` 启动 `scripts/auto_backup_watcher.pyw`。

</details>

## 环境变量与配置项

| 变量 / 文件 | 作用 | 默认值 |
| :--- | :--- | :--- |
| `AGY_LANG` | 钩子提醒语言（`en` 或 `zh`） | `en` |
| `AGY_WORKSPACES` | `memory_guard.py` 监控的 Git 仓库（`;` 分隔） | 当前工作目录 |
| `AGY_MEMORY_DIR` | 中央记忆库路径 | `~/antigravity/.memory-bank` |
| `AGY_BACKUP_REPOS` | `auto_backup_watcher.pyw` 监听的仓库（`;` 分隔） | `~/antigravity` |
| `AGY_PROXY_HOST` / `AGY_PROXY_PORT` | 推送前检测的本地代理 | `127.0.0.1` / `7892` |
| `hooks/.sound_notify_muted` | 在 `hooks/` 下建此空文件即可临时静音 | 未静音 |

## 常见问题

- **钩子出错会卡死 Antigravity 吗？** 不会，两个钩子全流程 fail-open 兜底，任何异常都返回退出码 `0`。
- **日常纯问答或小修小补会打扰吗？** 不会，只有新建业务目录或改动 `>=3` 个文件 / `>=150` 行且未更新记忆时才会提醒一次。

- **新增可选钩子 `hooks/rehydrate_after_compact.py`**：MIT 开源 `PreInvocation` 钩子，在长对话触发有损压缩后自动补回关键文件上下文，进一步防失忆（合并 `hooks/hooks.example.json` 即可启用）。

## 姊妹项目推荐
- **[antigravity-hakimi-suite](https://github.com/bendanxiaogou520/antigravity-hakimi-suite)**：哈基米双形态原生 Windows 互动桌宠（5.5 头身少女 / 2.3 头身 Q 版秒切）+ `Hakimi Starlight` 浅/深双模式主题插件。

## 参与贡献与许可证

欢迎提 Issue 或 PR，参见 [CONTRIBUTING.md](./CONTRIBUTING.md)。基于 [MIT License](./LICENSE) 开源。
