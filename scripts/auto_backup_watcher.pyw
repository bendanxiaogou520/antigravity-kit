"""Silent background auto-backup watcher for Antigravity workspaces.

Monitors configured Git repositories for file changes with 120s quiet
debounce, commits locally without spawning visible console windows, and pushes
to GitHub whenever the local proxy (127.0.0.1:7892) or direct GitHub access
is available.
"""

from __future__ import annotations

import ctypes
from datetime import datetime
import os
import socket
import subprocess
import sys
import time

_env_repos = [p.strip() for p in os.environ.get("AGY_BACKUP_REPOS", "").split(";") if p.strip()]
WATCH_REPOS = tuple(_env_repos) if _env_repos else (
    os.path.join(os.path.expanduser("~"), "antigravity"),
)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "build", ".gradle"}
SCAN_INTERVAL_SEC = 15
DEBOUNCE_SEC = 120
PROXY_RETRY_SEC = 30
DIRECT_CATCHUP_SEC = 600
PROXY_HOST = os.environ.get("AGY_PROXY_HOST", "127.0.0.1")
PROXY_PORT = int(os.environ.get("AGY_PROXY_PORT", "7892"))
MUTEX_NAME = "Local\\AntigravityAutoBackupWatcherMutex"
CREATE_NO_WINDOW = 0x08000000

LOG_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
    "AntigravityAutoBackup",
)
LOG_PATH = os.path.join(LOG_DIR, "watcher.log")
MAX_LOG_LINES = 200


def log(msg: str) -> None:
    """Append a bounded timestamped line to the local log outside watched repos."""
    os.makedirs(LOG_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}\n"
    try:
        lines: list[str] = []
        if os.path.exists(LOG_PATH):
            with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        lines.append(line)
        if len(lines) > MAX_LOG_LINES:
            lines = lines[-MAX_LOG_LINES:]
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            f.writelines(lines)
    except OSError:
        pass


def acquire_single_instance_mutex():
    """Hold a Windows named mutex to prevent duplicate background watchers."""
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return None
    return handle


def is_ignored_name(name: str) -> bool:
    """Skip transient Office lock files, runtime state JSONs, and temporary scratch markers."""
    if name in {"last-phone.json", "last-goudrop-phone.json", "history.json", "tray-settings.json", "beacon-config.json"}:
        return True
    return name.startswith("~$") or name.endswith(".tmp") or name.endswith(".old_run")


def scan_repo_tree(root: str) -> dict[str, tuple[int, int]]:
    """Return a lightweight (mtime_ns, size) snapshot of non-ignored workspace files."""
    snapshot: dict[str, tuple[int, int]] = {}
    if not os.path.isdir(os.path.join(root, ".git")):
        return snapshot

    stack = [root]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    name = entry.name
                    if entry.is_dir(follow_symlinks=False):
                        if name not in SKIP_DIRS:
                            stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        if is_ignored_name(name):
                            continue
                        try:
                            st = entry.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        rel = os.path.relpath(entry.path, root)
                        snapshot[rel] = (st.st_mtime_ns, st.st_size)
        except OSError:
            continue
    return snapshot


def run_git(repo: str, args: list[str], timeout: int = 30) -> tuple[int, str, str]:
    """Run git silently without creating a console window."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (subprocess.TimeoutExpired, OSError) as exc:
        return 1, "", str(exc)


def is_proxy_listening(host: str = PROXY_HOST, port: int = PROXY_PORT) -> bool:
    """Check quickly whether local Clash/v2cloudCore proxy port accepts TCP."""
    try:
        with socket.create_connection((host, port), timeout=0.35):
            return True
    except OSError:
        return False


def get_branch_and_ahead(repo: str) -> tuple[str, int]:
    """Return active branch name and number of unpushed local commits."""
    rc, branch, _ = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    if rc != 0 or not branch or branch == "HEAD":
        branch = "main"
    rc_up, upstream, _ = run_git(
        repo, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"]
    )
    if rc_up != 0 or not upstream:
        return branch, 1
    rc_cnt, cnt_str, _ = run_git(repo, ["rev-list", "--count", "@{u}..HEAD"])
    if rc_cnt != 0 or not cnt_str.isdigit():
        return branch, 0
    return branch, int(cnt_str)


def commit_repo_if_dirty(repo: str) -> bool:
    """Stage and create a local snapshot commit if git sees tracked/untracked edits."""
    if not os.path.isdir(os.path.join(repo, ".git")):
        return False
    rc_add, _, err_add = run_git(repo, ["add", "-A"], timeout=30)
    if rc_add != 0:
        log(f"git add skipped ({repo}): {err_add}")
        return False
    rc_st, st_out, _ = run_git(repo, ["status", "--porcelain"], timeout=20)
    if rc_st != 0 or not st_out:
        return False
    changed_count = len([ln for ln in st_out.splitlines() if ln.strip()])
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    msg = f"auto: snapshot {stamp} ({changed_count} files)"
    rc_cm, _, err_cm = run_git(repo, ["commit", "-m", msg], timeout=30)
    if rc_cm != 0:
        log(f"git commit skipped ({repo}): {err_cm}")
        return False
    _, sha, _ = run_git(repo, ["rev-parse", "--short", "HEAD"])
    log(f"committed {sha} in {repo} ({changed_count} files)")
    return True


def push_repo_if_ready(repo: str, allow_direct_probe: bool) -> bool:
    """Push unpushed commits silently if proxy or direct GitHub access works."""
    branch, ahead = get_branch_and_ahead(repo)
    if ahead <= 0:
        return True

    proxy_args: list[str] = []
    if is_proxy_listening():
        proxy_url = f"http://{PROXY_HOST}:{PROXY_PORT}"
        proxy_args = ["-c", f"http.proxy={proxy_url}", "-c", f"https.proxy={proxy_url}"]
    else:
        if not allow_direct_probe:
            return False
        rc_probe, _, _ = run_git(repo, ["ls-remote", "--exit-code", "origin", "HEAD"], timeout=8)
        if rc_probe != 0:
            return False

    rc_push, _, err_push = run_git(
        repo, [*proxy_args, "push", "-u", "origin", branch], timeout=60
    )
    if rc_push != 0:
        log(f"push deferred ({repo}): {err_push}")
        return False
    _, sha, _ = run_git(repo, ["rev-parse", "--short", "HEAD"])
    log(f"pushed {sha} to origin/{branch} ({repo})")
    return True


class RepoState:
    def __init__(self, path: str) -> None:
        self.path = path
        self.snapshot = scan_repo_tree(path)
        self.dirty_pending = False
        self.last_change_at = 0.0
        self.last_push_attempt_at = 0.0
        self.last_direct_probe_at = 0.0


def check_initial_dirty(states: list[RepoState], now: float) -> None:
    """Detect any pre-existing uncommitted work at watcher startup."""
    for st in states:
        rc, out, _ = run_git(st.path, ["status", "--porcelain"], timeout=20)
        if rc == 0 and out:
            st.dirty_pending = True
            st.last_change_at = now
        _, ahead = get_branch_and_ahead(st.path)
        if ahead > 0:
            push_repo_if_ready(st.path, allow_direct_probe=False)
            st.last_push_attempt_at = now


def main_loop() -> int:
    mutex = acquire_single_instance_mutex()
    if mutex is None:
        return 0

    log("watcher started")
    states = [RepoState(p) for p in WATCH_REPOS if os.path.isdir(os.path.join(p, ".git"))]
    check_initial_dirty(states, time.monotonic())

    try:
        while True:
            time.sleep(SCAN_INTERVAL_SEC)
            now = time.monotonic()
            for st in states:
                new_snap = scan_repo_tree(st.path)
                if new_snap != st.snapshot:
                    st.snapshot = new_snap
                    st.dirty_pending = True
                    st.last_change_at = now

                if st.dirty_pending and (now - st.last_change_at) >= DEBOUNCE_SEC:
                    committed = commit_repo_if_dirty(st.path)
                    st.dirty_pending = False
                    if committed:
                        allow_direct = (now - st.last_direct_probe_at) >= DIRECT_CATCHUP_SEC
                        if allow_direct:
                            st.last_direct_probe_at = now
                        push_repo_if_ready(st.path, allow_direct_probe=allow_direct)
                        st.last_push_attempt_at = now
                        continue

                if (now - st.last_push_attempt_at) >= PROXY_RETRY_SEC:
                    _, ahead = get_branch_and_ahead(st.path)
                    if ahead > 0:
                        allow_direct = (now - st.last_direct_probe_at) >= DIRECT_CATCHUP_SEC
                        if allow_direct:
                            st.last_direct_probe_at = now
                        push_repo_if_ready(st.path, allow_direct_probe=allow_direct)
                    st.last_push_attempt_at = now
    finally:
        ctypes.windll.kernel32.CloseHandle(mutex)


def print_status() -> int:
    """Print local dirty/unpushed status and recent log lines."""
    for repo in WATCH_REPOS:
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        _, st_out, _ = run_git(repo, ["status", "--porcelain"])
        branch, ahead = get_branch_and_ahead(repo)
        dirty = len([ln for ln in st_out.splitlines() if ln.strip()]) if st_out else 0
        print(f"{repo} [{branch}]: dirty={dirty}, ahead={ahead}")
    print(f"proxy {PROXY_HOST}:{PROXY_PORT}: {'open' if is_proxy_listening() else 'closed'}")
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-5:]
        if tail:
            print("recent logs:")
            for ln in tail:
                print("  " + ln.rstrip())
    return 0


if __name__ == "__main__":
    if "--status" in sys.argv:
        sys.exit(print_status())
    sys.exit(main_loop())
