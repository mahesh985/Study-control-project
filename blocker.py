# blocker.py
import os
import platform
import re

MARK = "# STUDYGATE_YT"
BLOCK_LINES = [
    "0.0.0.0 youtube.com",
    "0.0.0.0 www.youtube.com",
    "0.0.0.0 m.youtube.com",
    "0.0.0.0 youtu.be",
]

def _hosts_path():
    return r"C:\Windows\System32\drivers\etc\hosts" if platform.system()=="Windows" else "/etc/hosts"

def block_youtube():
    hp = _hosts_path()
    with open(hp, "r+", encoding="utf-8", errors="ignore") as f:
        data = f.read()
        if MARK not in data:
            f.write("\n" + MARK + "\n" + "\n".join(BLOCK_LINES) + "\n" + MARK + "\n")
    _flush_dns()

def unblock_youtube():
    hp = _hosts_path()
    with open(hp, "r+", encoding="utf-8", errors="ignore") as f:
        data = f.read()
        data = re.sub(rf"\n?{re.escape(MARK)}\n.*?\n{re.escape(MARK)}\n?", "\n", data, flags=re.S)
        f.seek(0); f.truncate(); f.write(data)
    _flush_dns()

def _flush_dns():
    if platform.system()=="Windows":
        os.system("ipconfig /flushdns >nul 2>&1")
    elif platform.system()=="Darwin":
        os.system("dscacheutil -flushcache; sudo killall -HUP mDNSResponder >/dev/null 2>&1 || true")
