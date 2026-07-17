# youtube_control.py
import os
import sys
import time
import platform
import subprocess
import shutil
import tempfile

from otp_manager import verify_otp
from logger import log_event
from blocker import unblock_youtube, block_youtube  # hosts-based

# DEMO: 1 min study -> 1 min YouTube
# Set via env if you want different seconds
UNLOCK_SECONDS = int(os.getenv("UNLOCK_SECONDS", "60"))
YOUTUBE_URL = "https://www.youtube.com"

def _chrome_path():
    # Try to find Chrome (fallback to default names in PATH)
    system = platform.system()
    candidates = []
    if system == "Windows":
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            shutil.which("chrome"),
            shutil.which("msedge"),  # Edge as fallback
        ]
    elif system == "Darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            shutil.which("google-chrome"),
            shutil.which("chromium"),
        ]
    else:  # Linux
        candidates = [
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None

def _launch_youtube_app_window(url=YOUTUBE_URL):
    """
    Launch YouTube in its own isolated window so we can close it cleanly later.
    Returns (proc, user_data_dir_to_cleanup_or_None)
    """
    chrome = _chrome_path()
    if not chrome:
        # As a last resort, open default browser (can't auto-close reliably)
        import webbrowser
        webbrowser.open_new_tab(url)
        return None, None

    # Use a temporary profile so closing the process won't kill user's main browser
    tmp_dir = tempfile.mkdtemp(prefix="yt_temp_profile_")
    args = [
        chrome,
        f"--user-data-dir={tmp_dir}",
        "--no-first-run",
        "--new-window",
        f"--app={url}"
    ]
    # Start detached so Streamlit doesn't hang on it
    creationflags = 0
    if platform.system() == "Windows":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags
    )
    return proc, tmp_dir

def _close_proc(proc):
    try:
        if proc and proc.poll() is None:
            if platform.system() == "Windows":
                proc.terminate()
            else:
                proc.terminate()
            # give it a moment, then force
            for _ in range(30):
                if proc.poll() is not None:
                    break
                time.sleep(0.1)
            if proc.poll() is None:
                proc.kill()
    except Exception:
        pass

def _cleanup_dir(path):
    if not path:
        return
    try:
        import shutil
        shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass

def open_youtube_with_otp(code: str):
    """
    Verify OTP, temporarily unblock, open in isolated Chrome window,
    wait UNLOCK_SECONDS, then close and re-block.
    Returns: (ok: bool, message: str)
    """
    code = (code or "").strip()
    if not code.isdigit() or len(code) != 6:
        return False, "Please enter a valid 6-digit OTP."

    ok, msg = verify_otp(code)
    if not ok:
        log_event("otp_failed", note=f"code={code} msg={msg}")
        return False, msg

    # Try to unblock — if not admin/root, it may fail (YouTube might not load)
    try:
        unblock_youtube()
    except PermissionError:
        log_event("warn", note="hosts_permission_error_on_unblock")
        # Not fatal; user can still open if not blocked by hosts

    log_event("youtube_unlocked", note=f"code={code}; window={UNLOCK_SECONDS}s")

    # Launch YouTube in its own Chrome window we can close
    proc, temp_profile = _launch_youtube_app_window(YOUTUBE_URL)

    # Let them watch for the allotted time
    time.sleep(UNLOCK_SECONDS)

    # Close the window we opened
    _close_proc(proc)
    _cleanup_dir(temp_profile)

    # Re-block YouTube after time window
    try:
        block_youtube()
        log_event("auto_reblock", note=f"expired after {UNLOCK_SECONDS}s")
    except PermissionError:
        log_event("warn", note="hosts_permission_error_on_block")

    return True, f"YouTube session finished. Studied minutes unlock equal minutes of watch-time."


