# main.py
import sys
import os
import signal
import subprocess
from pathlib import Path
import streamlit as st

from youtube_control import open_youtube_with_otp  # returns (ok: bool, msg: str)

st.set_page_config(page_title="Study Control App", layout="centered")
st.title("📚 Study Control Productivity Tool")

OVERLAY_SCRIPT = Path(__file__).parent / "overlay_webcam.py"

# Hold process handle in session so we can stop it
if "overlay_proc" not in st.session_state:
    st.session_state.overlay_proc = None

choice = st.radio(
    "What do you want to do?",
    ["🧠 Start Studying (Overlay)", "🎬 Use YouTube with OTP"],
    horizontal=True
)

if choice == "🧠 Start Studying (Overlay)":
    st.info("Overlay shows webcam + timer; counts only when LeetCode is focused and you’re attentive.")
    cols = st.columns(2)
    with cols[0]:
        start_clicked = st.button("▶️ Start Overlay")
    with cols[1]:
        stop_clicked = st.button("⏹️ Stop Overlay", type="secondary")

    if start_clicked:
        if not OVERLAY_SCRIPT.exists():
            st.error(f"overlay_webcam.py not found at: {OVERLAY_SCRIPT}")
        elif st.session_state.overlay_proc and st.session_state.overlay_proc.poll() is None:
            st.warning("Overlay already running.")
        else:
            try:
                st.session_state.overlay_proc = subprocess.Popen(
                    [sys.executable, str(OVERLAY_SCRIPT)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=str(Path(__file__).parent)
                )
                st.success("Overlay launched. Keep Chrome on LeetCode with remote debugging enabled (optional).")
            except Exception as e:
                st.error(f"Failed to launch overlay: {e}")

    if stop_clicked:
        proc = st.session_state.overlay_proc
        if proc and proc.poll() is None:
            try:
                if os.name == "nt":
                    proc.terminate()
                else:
                    os.kill(proc.pid, signal.SIGTERM)
                st.success("Overlay stopped.")
            except Exception as e:
                st.error(f"Failed to stop overlay: {e}")
        else:
            st.info("No overlay process running.")

elif choice == "🎬 Use YouTube with OTP":
    st.write("Enter the one-time password generated after finishing your study time.")
    otp_input = st.text_input("Enter 6-digit OTP", max_chars=6, help="Valid for a short time, single use.")
    submit = st.button("Submit OTP & Unlock")

    if submit:
        if not otp_input or not otp_input.isdigit() or len(otp_input) != 6:
            st.error("Please enter a valid 6-digit numeric OTP.")
        else:
            ok, msg = open_youtube_with_otp(otp_input.strip())
            if ok:
                st.success(msg)
            else:
                st.error(msg)


