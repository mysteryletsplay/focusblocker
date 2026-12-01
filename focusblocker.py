#!/usr/bin/env python3
"""
FocusBlocker - a self-control website blocker for Windows.

Blocks domains through the hosts file. Removing the block (or uninstalling the
tool) first requires a mandatory 24-hour waiting period and a second
confirmation. During the waiting period the sites stay blocked.

This is a commitment device, not tamper-proof security: anyone with admin
rights can still remove it by hand. It only adds enough friction to stop an
impulsive click.

Usage (run in a command prompt / PowerShell AS ADMINISTRATOR):

    python focusblocker.py install                  set up the background tasks
    python focusblocker.py block youtube.com reddit.com
    python focusblocker.py status                   show blocked sites and remaining wait
    python focusblocker.py unblock                  start the 24h timer / finish after it
    python focusblocker.py cancel                   cancel a pending unblock (block stays)
    python focusblocker.py uninstall                like unblock, then removes the tasks
    python focusblocker.py enforce                  (internal, called by the scheduled tasks)
"""

import ctypes
import datetime as dt
import json
import os
import shutil
import subprocess
import sys

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
DELAY_HOURS = 24
STATE_DIR = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "FocusBlocker")
STATE_FILE = os.path.join(STATE_DIR, "state.json")
INSTALLED_SCRIPT = os.path.join(STATE_DIR, "focusblocker.py")
HOSTS_FILE = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                          "System32", "drivers", "etc", "hosts")
MARK_BEGIN = "# >>> FocusBlocker START - do not edit by hand >>>"
MARK_END = "# <<< FocusBlocker END <<<"
REDIRECT = "0.0.0.0"
TASK_MINUTE = "FocusBlocker_Reapply"
TASK_LOGON = "FocusBlocker_Logon"


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def require_admin():
    if not is_admin():
        print("ERROR: Please run this in a command prompt / PowerShell "
              "started as Administrator (the hosts file cannot be changed otherwise).")
        sys.exit(1)


def now() -> dt.datetime:
    return dt.datetime.now()


def load_state() -> dict:
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    state.setdefault("domains", [])
    state.setdefault("unblock_requested_at", None)
    state.setdefault("uninstall_after_unblock", False)
    return state


def save_state(state: dict):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_FILE)


def normalize_domain(raw: str) -> str:
    d = raw.strip().lower()
    for prefix in ("https://", "http://"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    d = d.split("/")[0]
    if d.startswith("www."):
        d = d[4:]
    return d


# -----------------------------------------------------------------------------
# hosts file
# -----------------------------------------------------------------------------
def _strip_block(text: str) -> str:
    out, skipping = [], False
    for line in text.splitlines():
        if line.strip() == MARK_BEGIN:
            skipping = True
            continue
        if line.strip() == MARK_END:
            skipping = False
            continue
        if not skipping:
            out.append(line)
    return "\n".join(out).rstrip("\n")


def apply_hosts(domains):
    """Rewrite the FocusBlocker section of the hosts file."""
    with open(HOSTS_FILE, "r", encoding="utf-8", errors="replace") as f:
        original = f.read()
    cleaned = _strip_block(original)
    if domains:
        lines = [MARK_BEGIN]
        for d in domains:
            lines.append(f"{REDIRECT} {d}")
            lines.append(f"{REDIRECT} www.{d}")
        lines.append(MARK_END)
        new_text = cleaned + "\n\n" + "\n".join(lines) + "\n"
    else:
        new_text = cleaned + "\n"
    if new_text != original.replace("\r\n", "\n"):
        with open(HOSTS_FILE, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(new_text)
        subprocess.run(["ipconfig", "/flushdns"], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)


# -----------------------------------------------------------------------------
# Commands
# -----------------------------------------------------------------------------
def cmd_install():
    require_admin()
    os.makedirs(STATE_DIR, exist_ok=True)
    # Keep a copy next to the state so the tasks keep working if the repo moves.
    if os.path.abspath(__file__) != os.path.abspath(INSTALLED_SCRIPT):
        shutil.copyfile(os.path.abspath(__file__), INSTALLED_SCRIPT)
    save_state(load_state())

    command = f'"{sys.executable}" "{INSTALLED_SCRIPT}" enforce'
    for name, schedule in ((TASK_MINUTE, ["/SC", "MINUTE", "/MO", "1"]),
                           (TASK_LOGON, ["/SC", "ONLOGON"])):
        subprocess.run(["schtasks", "/Create", "/TN", name, "/TR", command,
                        *schedule, "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"],
                       check=True, stdout=subprocess.DEVNULL)
    print("Installed. The block is re-applied every minute and at every logon.")
    print("Now block some sites, e.g.:  python focusblocker.py block youtube.com")


def cmd_block(domains):
    require_admin()
    if not domains:
        print("Please give at least one domain, e.g.: block youtube.com reddit.com")
        return
    state = load_state()
    for raw in domains:
        d = normalize_domain(raw)
        if d and d not in state["domains"]:
            state["domains"].append(d)
    save_state(state)
    apply_hosts(state["domains"])
    print("Blocked:", ", ".join(state["domains"]))


def _remaining(state):
    """Return time left until unblock is allowed (timedelta), or None if no request."""
    requested = state.get("unblock_requested_at")
    if not requested:
        return None
    due = dt.datetime.fromisoformat(requested) + dt.timedelta(hours=DELAY_HOURS)
    return due - now()


def cmd_status():
    state = load_state()
    print("Blocked sites:", ", ".join(state["domains"]) or "(none)")
    left = _remaining(state)
    if left is None:
        print("No unblock request pending.")
    elif left.total_seconds() > 0:
        hours, rem = divmod(int(left.total_seconds()), 3600)
        print(f"Unblock requested - waiting period ends in {hours} h {rem // 60} min. "
              "Sites stay blocked until then.")
    else:
        print("Waiting period is over. Run 'unblock' again to confirm.")


def cmd_unblock(from_uninstall=False):
    require_admin()
    state = load_state()
    if not state["domains"] and not from_uninstall:
        print("Nothing is blocked.")
        return
    left = _remaining(state)

    if left is None:
        state["unblock_requested_at"] = now().isoformat(timespec="seconds")
        state["uninstall_after_unblock"] = from_uninstall
        save_state(state)
        print(f"Request recorded. The sites stay blocked for the next {DELAY_HOURS} hours.")
        print("Run the same command again after that to confirm.")
        return

    if left.total_seconds() > 0:
        hours, rem = divmod(int(left.total_seconds()), 3600)
        print(f"Still waiting: {hours} h {rem // 60} min left. Nothing changed.")
        return

    answer = input("The waiting period is over. Really remove the block? (yes/no): ")
    if answer.strip().lower() not in ("yes", "y"):
        print("Cancelled. The block stays active.")
        return

    state["domains"] = []
    state["unblock_requested_at"] = None
    apply_hosts([])
    if from_uninstall or state.get("uninstall_after_unblock"):
        _remove_tasks()
        shutil.rmtree(STATE_DIR, ignore_errors=True)
        print("Block removed and FocusBlocker uninstalled.")
    else:
        state["uninstall_after_unblock"] = False
        save_state(state)
        print("Block removed.")


def cmd_cancel():
    require_admin()
    state = load_state()
    state["unblock_requested_at"] = None
    state["uninstall_after_unblock"] = False
    save_state(state)
    print("Pending request cancelled. The block stays active.")


def cmd_enforce():
    """Called by the scheduled tasks: put the hosts entries back."""
    state = load_state()
    apply_hosts(state["domains"])


def _remove_tasks():
    for name in (TASK_MINUTE, TASK_LOGON):
        subprocess.run(["schtasks", "/Delete", "/TN", name, "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# -----------------------------------------------------------------------------
# Entry point
# -----------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    cmd, rest = args[0].lower(), args[1:]
    if cmd == "install":
        cmd_install()
    elif cmd == "block":
        cmd_block(rest)
    elif cmd == "status":
        cmd_status()
    elif cmd == "unblock":
        cmd_unblock(from_uninstall=False)
    elif cmd == "uninstall":
        cmd_unblock(from_uninstall=True)
    elif cmd == "cancel":
        cmd_cancel()
    elif cmd == "enforce":
        cmd_enforce()
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()
