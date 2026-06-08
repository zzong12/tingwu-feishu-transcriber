#!/usr/bin/env python3
"""
Check environment dependencies for tingwu-feishu-transcriber skill.
Verifies all required tools and packages are available.
"""
import shutil, sys, subprocess, importlib, os
from pathlib import Path

SKILL = "tingwu-feishu-transcriber"
PASS = "  \033[92m\u2713\033[0m"
FAIL = "  \033[91m\u2717\033[0m"
WARN = "  \033[93m\u26a0\033[0m"

HARD_BINS = {
    "yt-dlp": "audio download from YouTube/Bilibili",
    "ffprobe": "get audio duration metadata",
    "lark-cli": "create and update Feishu docs",
}

OPTIONAL_BINS = {
    "ffmpeg": "audio re-encoding (not required for most files)",
    "opencli": "browser JS eval for Tingwu API auth",
}

HARD_PIPS = {
    "oss2": "Aliyun OSS SDK for STS-based file upload",
}


def check_bin(name, purpose, optional=False):
    path = shutil.which(name)
    if path:
        print(f"{PASS} {name:12s}  {purpose}")
        print(f"      {path}")
        return True
    else:
        icon = WARN if optional else FAIL
        suffix = " (optional, skip)" if optional else " (REQUIRED)"
        print(f"{icon} {name:12s}  {purpose}{suffix}")
        return optional


def check_pip(package, purpose):
    try:
        importlib.import_module(package)
        print(f"{PASS} {package:12s}  {purpose}")
        return True
    except ImportError:
        print(f"{FAIL} {package:12s}  {purpose}  (REQUIRED)")
        print(f"      Install: pip install {package}")
        return False


def check_browser_session(session="yt7"):
    if not shutil.which("opencli"):
        print(f"{WARN} opencli         browser session check (opencli not installed)")
        return None
    try:
        result = subprocess.run(
            ["opencli", "browser", session, "eval", "1+1"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 and "2" in result.stdout:
            print(f"{PASS} browser {session}  Tingwu login session (bound and alive)")
            return True
        else:
            print(f"{WARN} browser {session}  session not responsive (run: opencli browser {session} bind)")
            return False
    except Exception:
        print(f"{WARN} browser {session}  could not check session")
        return None


def check_environment(require_session=False):
    """Run all environment checks. Returns True if all hard deps pass."""
    print(f"\nChecking {SKILL} environment...\n")

    all_ok = True

    print(" Binaries (required):")
    for name, purpose in HARD_BINS.items():
        if not check_bin(name, purpose):
            all_ok = False

    print(" Binaries (optional):")
    for name, purpose in OPTIONAL_BINS.items():
        check_bin(name, purpose, optional=True)

    print(" Python packages:")
    for name, purpose in HARD_PIPS.items():
        if not check_pip(name, purpose):
            all_ok = False

    print(" Browser session:")
    check_browser_session()

    print()
    if not all_ok:
        print(" Some required dependencies are missing. Fix them and try again.")
        return False

    if require_session:
        session_ok = check_browser_session()
        if session_ok is False:
            print(" Browser session is required for this operation.")
            print(" Run: opencli browser yt7 bind (after logging into https://tingwu.aliyun.com)")
            return False

    print(" All checks passed.\n")
    return True


if __name__ == "__main__":
    ok = check_environment(require_session=("--require-session" in sys.argv))
    sys.exit(0 if ok else 1)
