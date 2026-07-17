# overlay_webcam.py
import os
import cv2
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, Image
from datetime import datetime
import time
import pygetwindow as gw
from logger import log_study_session

# ================== CONFIG ==================
THRESHOLD_SECONDS = int(os.getenv("STUDY_THRESHOLD_SEC", "60"))  # set 10800 for 3h goal
CAM_INDEX = int(os.getenv("CAM_INDEX", "0"))

# Attention tolerance (loosened a bit)
CENTER_TOL_X = 0.35  # fraction of half-width (bigger = more lenient)
CENTER_TOL_Y = 0.30  # fraction of half-height
DETECT_EVERY_N_FRAMES = 3
WINDOW_W, WINDOW_H = 320, 240
# ============================================

# --- LeetCode “open anywhere” check ---
def is_leetcode_open() -> bool:
    """Returns True if any window title contains 'leetcode' (focus NOT required)."""
    try:
        return any("leetcode" in (t or "").lower() for t in gw.getAllTitles())
    except Exception:
        return False

def bbox_center_ok(cx, cy, w, h) -> bool:
    fx, fy = w / 2, h / 2
    dx = abs(cx - fx) / (w / 2)
    dy = abs(cy - fy) / (h / 2)
    return dx <= CENTER_TOL_X and dy <= CENTER_TOL_Y

class WebcamOverlay:
    def __init__(self):
        # --- UI ---
        self.root = tk.Tk()
        self.root.title("StudyCam Overlay")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.geometry(f"{WINDOW_W}x{WINDOW_H+36}+20+20")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.label = tk.Label(self.root, bg="#000000")
        self.label.pack(fill="both", expand=True)

        # --- Camera ---
        self.cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if not self.cap.isOpened():
            messagebox.showerror("Camera Error", "Unable to open webcam.")
            self.root.destroy()
            return

        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        if self.face_cascade.empty():
            messagebox.showerror("OpenCV Error", "Failed to load Haar cascade.")
            self.cap.release()
            self.root.destroy()
            return

        # --- State ---
        self.running = True
        self.start_time = datetime.now()
        self.end_time = None
        self.active_elapsed_sec = 0.0
        self.warning_count = 0
        self._last_loop_ts = time.time()
        self._frame_idx = 0
        self._last_face = None

        self.root.after(0, self.update)
        self.root.mainloop()

    def update(self):
        if not self.running:
            return

        ok, frame = self.cap.read()
        now_ts = time.time()
        dt = now_ts - self._last_loop_ts
        self._last_loop_ts = now_ts

        if not ok:
            self.warning_count += 1
            self.draw_fallback("⚠️ Camera read failed")
            self.root.after(66, self.update)
            return

        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]

        # Throttled face detection
        self._frame_idx += 1
        if self._frame_idx % DETECT_EVERY_N_FRAMES == 0 or self._last_face is None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=4, minSize=(60, 60)
            )
            if len(faces) > 0:
                self._last_face = max(faces, key=lambda b: b[2] * b[3])

        # Gate conditions
        on_leetcode = is_leetcode_open()  # <-- focus NOT required now
        attentive = False
        warn_text = ""

        if self._last_face is not None:
            x, y, fw, fh = self._last_face
            cx = x + fw / 2
            cy = y + fh / 2

            # draw face box
            cv2.rectangle(frame, (x, y), (x + fw, y + fh), (0, 255, 0), 2)

            # draw center box
            box_w, box_h = int(w * CENTER_TOL_X), int(h * CENTER_TOL_Y)
            cv2.rectangle(frame, (w//2 - box_w, h//2 - box_h),
                          (w//2 + box_w, h//2 + box_h), (255, 255, 0), 1)

            if bbox_center_ok(cx, cy, w, h):
                attentive = True
            else:
                warn_text = "⚠ Head not centered"
        else:
            warn_text = "⚠ No face detected"

        # Timer logic
        if on_leetcode and attentive:
            self.active_elapsed_sec += dt
            status = "✅ Studying…"
            status_color = (0, 220, 0)
            reason_text = "Counting"
        else:
            status = "⏸️ Paused (need LeetCode open + attention)"
            status_color = (0, 0, 220)
            if warn_text:
                self.warning_count += 1
            # debug reason
            reasons = []
            if not on_leetcode: reasons.append("LeetCode not open")
            if not attentive:   reasons.append("Not attentive")
            reason_text = " | ".join(reasons) if reasons else "Paused"

        # HUD
        mins = int(self.active_elapsed_sec // 60)
        secs = int(self.active_elapsed_sec % 60)
        timer_text = f"{mins:02d}:{secs:02d}"

        cv2.rectangle(frame, (0, 0), (w, 54), (0, 0, 0), -1)
        cv2.putText(frame, f"Timer {timer_text}", (10, 36),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        cv2.putText(frame, status, (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)
        cv2.putText(frame, reason_text, (10, 96),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        if warn_text:
            cv2.rectangle(frame, (0, h - 40), (w, h), (0, 0, 255), -1)
            cv2.putText(frame, warn_text, (10, h - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # Render in Tk
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb).resize((WINDOW_W, WINDOW_H))
        imgtk = ImageTk.PhotoImage(image=img)
        self.label.imgtk = imgtk
        self.label.configure(image=imgtk)

        # Completion
        if self.active_elapsed_sec >= THRESHOLD_SECONDS:
            self.end_session()
            return

        self.root.after(66, self.update)  # ~15 FPS

    def end_session(self):
        self.running = False
        self.end_time = datetime.now()
        try:
            self.cap.release()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

        total_time = int((self.end_time - self.start_time).total_seconds())
        otp, completed = log_study_session(
            start_time=self.start_time,
            end_time=self.end_time,
            total_seconds=total_time,
            active_seconds=int(self.active_elapsed_sec),
            warnings=int(self.warning_count)
        )

        print("\n=== Session Summary ===")
        print(f"Start Time: {self.start_time.strftime('%H:%M:%S')}")
        print(f"End Time:   {self.end_time.strftime('%H:%M:%S')}")
        print(f"Tracked Study Seconds: {int(self.active_elapsed_sec)}")
        print(f"Warnings: {self.warning_count}")
        if str(completed).lower() in {"yes", "true", "1"}:
            print(f"🎉 OTP Unlocked: {otp}")
        else:
            print("ℹ️ OTP not unlocked yet. Keep studying!")

    def on_close(self):
        self.running = False
        try:
            self.cap.release()
        except Exception:
            pass
        self.root.destroy()

    def draw_fallback(self, text):
        canvas = Image.new("RGB", (WINDOW_W, WINDOW_H), color=(30, 30, 30))
        imgtk = ImageTk.PhotoImage(canvas)
        self.label.imgtk = imgtk
        self.label.configure(image=imgtk)
        self.root.title(text)

if __name__ == "__main__":
    WebcamOverlay()

