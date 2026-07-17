# study_tracker.py
import os
import time
import platform
from datetime import datetime
import cv2
import pygetwindow as gw
from logger import log_study_session

THRESHOLD_SECONDS = int(os.getenv("STUDY_THRESHOLD_SEC", "60"))
CAM_INDEX = int(os.getenv("CAM_INDEX", "0"))
CENTER_TOL_X = 0.25
CENTER_TOL_Y = 0.20
DETECT_EVERY_N_FRAMES = 3

def is_leetcode_open() -> bool:
    try:
        return any("leetcode" in (t or "").lower() for t in gw.getAllTitles())
    except Exception:
        return False

def is_leetcode_focused() -> bool:
    try:
        title = gw.getActiveWindowTitle()
        return bool(title and "leetcode" in title.lower())
    except Exception:
        return False

def _bbox_center_ok(cx, cy, w, h) -> bool:
    fx, fy = w / 2, h / 2
    dx = abs(cx - fx) / (w / 2)
    dy = abs(cy - fy) / (h / 2)
    return dx <= CENTER_TOL_X and dy <= CENTER_TOL_Y

def _popup_warn(msg: str):
    if platform.system() == "Windows":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "Focus Lost", 0)
        except Exception:
            pass

def run_study_session(threshold_seconds: int = None):
    target = int(threshold_seconds or THRESHOLD_SECONDS)
    start_wait = time.time()
    while not is_leetcode_open():
        if time.time() - start_wait > 300:
            return None, "No"
        time.sleep(1)

    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cap.isOpened():
        raise RuntimeError("Unable to open webcam")

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        cap.release()
        raise RuntimeError("Failed to load Haar cascade")

    start_time = datetime.now()
    end_time = None
    active_elapsed = 0.0
    warning_count = 0
    last_ts = time.time()
    frame_idx = 0
    last_face = None
    last_popup = 0.0

    try:
        while True:
            ok, frame = cap.read()
            now = time.time()
            dt = now - last_ts
            last_ts = now
            if not ok:
                warning_count += 1
                time.sleep(0.05)
                continue

            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]

            frame_idx += 1
            if frame_idx % DETECT_EVERY_N_FRAMES == 0 or last_face is None:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
                if len(faces) > 0:
                    last_face = max(faces, key=lambda b: b[2] * b[3])

            on_leet = is_leetcode_focused()
            attentive = False
            if last_face is not None:
                x, y, fw, fh = last_face
                cx, cy = x + fw / 2, y + fh / 2
                attentive = _bbox_center_ok(cx, cy, w, h)
            else:
                warning_count += 1
                if now - last_popup > 10:
                    _popup_warn("Please return to LeetCode and stay visible on camera.")
                    last_popup = now

            if on_leet and attentive:
                active_elapsed += dt

            if active_elapsed >= target:
                end_time = datetime.now()
                break

            time.sleep(0.02)
    finally:
        try:
            cap.release()
        except Exception:
            pass

    if end_time is None:
        end_time = datetime.now()

    total_sec = int((end_time - start_time).total_seconds())
    otp, completed = log_study_session(
        start_time=start_time,
        end_time=end_time,
        total_seconds=total_sec,
        active_seconds=int(active_elapsed),
        warnings=int(warning_count)
    )
    return otp, completed

if __name__ == "__main__":
    otp, completed = run_study_session()
    print("Completed:", completed, "OTP:", otp)

