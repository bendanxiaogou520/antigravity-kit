#!/usr/bin/env python3
"""Antigravity native SessionStart / Stop hook for zero-miss central memory."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

_env_ws = [Path(p.strip()) for p in os.environ.get("AGY_WORKSPACES", "").split(";") if p.strip()]
WORKSPACES = tuple(_env_ws) if _env_ws else (Path.cwd(),)
PRIMARY_WORKSPACE = WORKSPACES[0]
MEMORY_DIR = Path(os.environ.get("AGY_MEMORY_DIR") or (Path.home() / "antigravity" / ".memory-bank"))
STATE_FILE = Path(__file__).resolve().parent / ".memory_guard_state.json"
IS_ZH = os.environ.get("AGY_LANG", "en").strip().lower().startswith("zh")

IGNORE_DIR_NAMES = frozenset({
    ".git",
    ".memory-bank",
    ".vscode",
    ".agents",
    "tools",
    "dsh-bridge",
    "_tmp",
    "tmp",
    "dist",
    "build",
    ".gradle",
    "node_modules",
    "__pycache__",
})

IGNORE_PATH_PATTERNS = (
    ".memory-bank/",
    "phone-transfer/last-",
    "phone-transfer/history.json",
    "phone-transfer/beacon-config.json",
    "dist/",
    "build/",
    ".gradle/",
    "node_modules/",
    "__pycache__/",
    "_tmp/",
    ".tmp",
    ".log",
    ".bak",
    ".pyc",
)

DATE_HEADER_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\b")
STATE_TTL_SECONDS = 7 * 86400
MIN_FILES_THRESHOLD = 3
MIN_LINES_THRESHOLD = 150
MAX_SAFE_BYTES = 7800


def _run_git(repo: Path, args: list[str]) -> str | None:
    if not (repo / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout
    except Exception:
        return None


def _is_ignored_rel_path(rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/").lstrip("./")
    if not norm:
        return True
    wrapped = f"/{norm.lower()}"
    for pat in IGNORE_PATH_PATTERNS:
        p = pat.lower()
        if p.endswith("/"):
            if f"/{p}" in wrapped:
                return True
        elif p.startswith("."):
            if norm.lower().endswith(p) or f"/{p}" in wrapped:
                return True
        else:
            if norm.lower().startswith(p) or f"/{p}" in wrapped:
                return True
    return False


def _max_memory_mtime() -> float:
    if not MEMORY_DIR.exists():
        return 0.0
    mtimes = [p.stat().st_mtime for p in MEMORY_DIR.glob("*.md") if p.is_file()]
    return max(mtimes) if mtimes else 0.0


def _recent_mtime() -> float:
    p = MEMORY_DIR / "recent.md"
    return p.stat().st_mtime if p.is_file() else 0.0


def _load_memory_index_text() -> str:
    p = MEMORY_DIR / "MEMORY.md"
    if not p.is_file():
        return ""
    return p.read_text(encoding="utf-8", errors="replace").lower()


def _top_level_project_dirs() -> list[str]:
    if not PRIMARY_WORKSPACE.is_dir():
        return []
    dirs: list[str] = []
    for entry in PRIMARY_WORKSPACE.iterdir():
        if entry.is_dir() and not entry.name.startswith(".") and entry.name not in IGNORE_DIR_NAMES:
            dirs.append(entry.name)
    return sorted(dirs)


def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, target)


def _prune_recent_md(today: date) -> list[str]:
    recent_path = MEMORY_DIR / "recent.md"
    if not recent_path.is_file():
        return []
    raw = recent_path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    header_lines: list[str] = []
    sections: list[tuple[date | None, list[str]]] = []
    cur_date: date | None = None
    cur_lines: list[str] | None = None

    for line in lines:
        m = DATE_HEADER_RE.match(line)
        if m:
            if cur_lines is not None:
                sections.append((cur_date, cur_lines))
            try:
                cur_date = datetime.strptime(m.group(1), "%Y-%m-%d").date()
            except ValueError:
                cur_date = None
            cur_lines = [line]
        elif cur_lines is None:
            header_lines.append(line)
        else:
            cur_lines.append(line)

    if cur_lines is not None:
        sections.append((cur_date, cur_lines))

    kept_sections: list[list[str]] = []
    removed_dates: list[str] = []
    for sec_date, sec_lines in sections:
        if sec_date is not None and (today - sec_date).days > 7:
            removed_dates.append(sec_date.isoformat())
        else:
            kept_sections.append(sec_lines)

    if not removed_dates:
        return []

    out_parts: list[str] = []
    header_text = "\n".join(header_lines).rstrip()
    if header_text:
        out_parts.append(header_text)
    for sec_lines in kept_sections:
        sec_text = "\n".join(sec_lines).strip()
        if sec_text:
            out_parts.append(sec_text)
    new_content = "\n\n".join(out_parts) + "\n"
    _atomic_write_text(recent_path, new_content)
    return removed_dates


def _load_state() -> dict:
    if not STATE_FILE.is_file():
        return {"conversations": {}}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("conversations"), dict):
            return data
    except Exception:
        pass
    return {"conversations": {}}


def _save_state(state: dict) -> None:
    now = time.time()
    convs = state.get("conversations", {})
    cleaned = {
        cid: rec
        for cid, rec in convs.items()
        if isinstance(rec, dict) and (now - float(rec.get("saved_at", 0))) <= STATE_TTL_SECONDS
    }
    state["conversations"] = cleaned
    _atomic_write_text(STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def _parse_numstat(output: str | None) -> dict[str, int]:
    stats: dict[str, int] = {}
    if not output:
        return stats
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add_s, del_s, rel = parts[0], parts[1], parts[2]
        if _is_ignored_rel_path(rel):
            continue
        lines = 0
        if add_s.isdigit():
            lines += int(add_s)
        if del_s.isdigit():
            lines += int(del_s)
        stats[rel] = stats.get(rel, 0) + lines
    return stats


def _count_file_lines(path: Path) -> int:
    try:
        if not path.is_file() or path.stat().st_size > 262144:
            return 0
        with path.open("rb") as f:
            chunk = f.read(8192)
            if b"\x00" in chunk:
                return 0
            f.seek(0)
            return sum(1 for _ in f)
    except Exception:
        return 0


def _current_dirty_map(repo: Path) -> dict[str, int]:
    dirty: dict[str, int] = {}
    head_out = _run_git(repo, ["rev-parse", "HEAD"])
    diff_args = ["diff", "--numstat", "HEAD"] if head_out else ["diff", "--numstat"]
    dirty.update(_parse_numstat(_run_git(repo, diff_args)))

    status_out = _run_git(repo, ["status", "--porcelain", "-uall"])
    if status_out:
        for line in status_out.splitlines():
            if len(line) < 4 or not line.startswith("?? "):
                continue
            rel = line[3:].strip().strip('"')
            if _is_ignored_rel_path(rel):
                continue
            dirty[rel] = _count_file_lines(repo / rel)
    return dirty


def _collect_recent_unrecorded_git(recent_mtime: float) -> tuple[list[str], int]:
    files: set[str] = set()
    total_lines = 0
    for ws in WORKSPACES:
        out = _run_git(ws, ["log", "--since=48 hours ago", "--numstat", "--format=COMMIT:%ct"])
        if not out:
            continue
        include_commit = False
        for line in out.splitlines():
            if line.startswith("COMMIT:"):
                try:
                    ts = int(line.split(":", 1)[1].strip())
                    include_commit = ts > recent_mtime
                except ValueError:
                    include_commit = False
                continue
            if not include_commit:
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            add_s, del_s, rel = parts[0], parts[1], parts[2]
            if _is_ignored_rel_path(rel):
                continue
            files.add(f"{ws.name}/{rel}")
            if add_s.isdigit():
                total_lines += int(add_s)
            if del_s.isdigit():
                total_lines += int(del_s)
    return sorted(files), total_lines


def _handle_session_start(payload: dict) -> dict:
    recent_mtime_before = _recent_mtime()
    today = datetime.now().date()
    _prune_recent_md(today)

    index_text = _load_memory_index_text()
    top_dirs = _top_level_project_dirs()
    untracked_projects = [d for d in top_dirs if d.lower() not in index_text]

    stale_files, stale_lines = _collect_recent_unrecorded_git(recent_mtime_before)
    has_stale_git = len(stale_files) >= MIN_FILES_THRESHOLD or stale_lines >= MIN_LINES_THRESHOLD

    oversized: list[str] = []
    if MEMORY_DIR.is_dir():
        for md in sorted(MEMORY_DIR.glob("*.md")):
            sz = md.stat().st_size
            if sz > MAX_SAFE_BYTES:
                oversized.append(f"{md.name} ({sz} B)")

    cid = str(payload.get("conversationId") or "").strip()
    if cid:
        repos_state = {}
        for ws in WORKSPACES:
            head = (_run_git(ws, ["rev-parse", "HEAD"]) or "").strip()
            repos_state[str(ws)] = {
                "head": head,
                "dirty": _current_dirty_map(ws),
            }
        state = _load_state()
        state["conversations"][cid] = {
            "saved_at": time.time(),
            "memory_mtime": _max_memory_mtime(),
            "top_dirs": top_dirs,
            "repos": repos_state,
            "last_reminded_sig": "",
        }
        _save_state(state)

    warnings: list[str] = []
    if untracked_projects:
        if IS_ZH:
            warnings.append(f"• 未收录项目目录: {', '.join(untracked_projects)}（请核对是否补入 MEMORY.md）")
        else:
            warnings.append(f"• Untracked project dirs: {', '.join(untracked_projects)} (check if they belong in MEMORY.md)")
    if has_stale_git:
        preview = ", ".join(stale_files[:5]) + (" ..." if len(stale_files) > 5 else "")
        if IS_ZH:
            warnings.append(f"• 近48小时有较新 Git 业务改动未同步记忆（{len(stale_files)} 个文件 / {stale_lines} 行：{preview}）")
        else:
            warnings.append(f"• Recent 48h Git changes not yet synced to memory ({len(stale_files)} files / {stale_lines} lines: {preview})")
    if oversized:
        if IS_ZH:
            warnings.append(f"• 记忆文件接近 8 KB 截断线: {', '.join(oversized)}")
        else:
            warnings.append(f"• Memory files approaching 8 KB limit: {', '.join(oversized)}")

    if not warnings:
        return {}

    header = "[memory-guard 开场体检]\n" if IS_ZH else "[memory-guard startup audit]\n"
    msg = header + "\n".join(warnings)
    return {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}


def _handle_stop(payload: dict) -> dict:
    if payload.get("continuationActive"):
        return {}
    if payload.get("terminationReason") != "NO_TOOL_CALL":
        return {}
    if payload.get("fullyIdle") is False:
        return {}

    cid = str(payload.get("conversationId") or "").strip()
    if not cid:
        return {}

    state = _load_state()
    baseline = state.get("conversations", {}).get(cid)
    if not isinstance(baseline, dict):
        return {}

    if _max_memory_mtime() > float(baseline.get("memory_mtime", 0.0)):
        return {}

    index_text = _load_memory_index_text()
    baseline_dirs = set(baseline.get("top_dirs") or [])
    new_project_dirs = [
        d for d in _top_level_project_dirs()
        if d not in baseline_dirs and d.lower() not in index_text
    ]

    changed_files: list[str] = []
    total_lines = 0
    repos_baseline = baseline.get("repos") or {}

    for ws in WORKSPACES:
        ws_base = repos_baseline.get(str(ws)) or {}
        base_head = str(ws_base.get("head") or "").strip()
        base_dirty = ws_base.get("dirty") or {}

        ws_changes: dict[str, int] = {}
        cur_head = (_run_git(ws, ["rev-parse", "HEAD"]) or "").strip()
        if base_head and cur_head and base_head != cur_head:
            committed = _parse_numstat(_run_git(ws, ["diff", "--numstat", base_head, cur_head]))
            for rel, ln in committed.items():
                ws_changes[rel] = ws_changes.get(rel, 0) + ln

        cur_dirty = _current_dirty_map(ws)
        for rel, ln in cur_dirty.items():
            if rel in base_dirty:
                delta = ln - int(base_dirty[rel])
                if delta > 0:
                    ws_changes[rel] = ws_changes.get(rel, 0) + delta
            else:
                ws_changes[rel] = ws_changes.get(rel, 0) + ln

        for rel, ln in ws_changes.items():
            changed_files.append(f"{ws.name}/{rel}")
            total_lines += ln

    hit = (
        bool(new_project_dirs)
        or len(changed_files) >= MIN_FILES_THRESHOLD
        or total_lines >= MIN_LINES_THRESHOLD
    )
    if not hit:
        return {}

    sig_payload = json.dumps(
        {"files": sorted(changed_files), "lines": total_lines, "dirs": sorted(new_project_dirs)},
        ensure_ascii=False,
        sort_keys=True,
    )
    sig = hashlib.sha1(sig_payload.encode("utf-8")).hexdigest()[:12]
    if sig == baseline.get("last_reminded_sig"):
        return {}

    baseline["last_reminded_sig"] = sig
    state["conversations"][cid] = baseline
    _save_state(state)

    parts: list[str] = []
    if new_project_dirs:
        parts.append(("新建目录 " if IS_ZH else "new dirs ") + ", ".join(new_project_dirs))
    if changed_files:
        if IS_ZH:
            parts.append(f"{len(changed_files)} 个业务文件 / {total_lines} 行改动")
        else:
            parts.append(f"{len(changed_files)} files / {total_lines} changed lines")
    summary = ("，" if IS_ZH else ", ").join(parts)

    if IS_ZH:
        reason = (
            f"[memory-guard 收尾提醒] 检测到本轮存在实质项目改动（{summary}），"
            "但中央记忆库尚未更新。"
            "请按 memory-sync 规范精简同步 recent.md（必要时联动刷新 MEMORY.md / activeContext.md），"
            "完成后即可结束回复。"
        )
    else:
        reason = (
            f"[memory-guard reminder] Substantial changes detected ({summary}), "
            "but your central memory bank has not been updated yet. "
            "Please concisely update recent.md (and MEMORY.md / activeContext.md if project status changed) before finishing."
        )
    return {"decision": "continue", "reason": reason}


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--event", choices=("session_start", "stop"), required=True)
    args = parser.parse_args()

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        print("{}")
        return 0

    if args.event == "session_start":
        result = _handle_session_start(payload)
    else:
        result = _handle_stop(payload)

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("{}")
        raise SystemExit(0)
