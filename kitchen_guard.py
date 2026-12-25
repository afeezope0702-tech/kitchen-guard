"""Kitchen Guard: warns you when cooking is left unattended.

Window 1: enter the cooking time and how long the alarm rings, press Start.
Window 2: click 4 points around the cooking area.
Keys: k add 5 minutes, c redraw the points, r new dish, q quit.
"""
import shutil
import subprocess
import time
import tkinter as tk

import cv2
import numpy as np
from ultralytics import YOLO

DEMO = False  # True only for quick testing
MINUTE = 1 if DEMO else 60
WARN_BEFORE = 2   # call the cook this many minutes before the food is ready
ABSENT_WAIT = 3   # seconds unseen before "away" (ignores detection flicker)

points = []  # the 4 clicked corners


def click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
        points.append((x, y))


def person_in_zone(model, frame, zone):
    """True if a detected person covers at least 5% of the zone."""
    result = model(frame, classes=[0], conf=0.5, verbose=False)[0]  # 0 = person
    found = False
    for box in result.boxes.xyxy.tolist():
        x1, y1, x2, y2 = map(int, box)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 200, 0), 2)
        corners = np.array([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], np.float32)
        overlap, _ = cv2.intersectConvexConvex(corners, zone.astype(np.float32))
        if overlap > 0.05 * cv2.contourArea(zone):
            found = True
    return found


voice = None  # the speech process that is currently running


def alert(message):
    """Play a sound, then read the message aloud (Windows)."""
    global voice
    if voice is not None and voice.poll() is None:
        return  # still speaking
    if shutil.which("powershell") is None:
        print("\a" + message)
        return
    command = (
        "[System.Media.SystemSounds]::Exclamation.Play(); "
        "Start-Sleep -Milliseconds 700; "
        "Add-Type -AssemblyName System.Speech; "
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
        f".Speak('{message}')"
    )
    voice = subprocess.Popen(["powershell", "-NoProfile", "-Command", command])


def stop_alert():
    if voice is not None and voice.poll() is None:
        voice.terminate()


def write(frame, text, line, colour=(255, 255, 255)):
    pos = (10, 30 * line)
    cv2.putText(frame, text, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
    cv2.putText(frame, text, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.7, colour, 2)


def clock(seconds):
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes:02d}:{secs:02d}"


def warn_time(total):
    """Seconds of cooking after which being away sets off the alarm."""
    return max(total - WARN_BEFORE * MINUTE, total / 2)


def should_alarm(cooked, total, unseen):
    """cooked, total and unseen are all in seconds."""
    return cooked >= warn_time(total) and unseen >= ABSENT_WAIT


def setup():
    """Window 1. Returns (cooking minutes, ring seconds), or None if closed."""
    root = tk.Tk()
    root.title("Kitchen Guard setup")
    values = []

    def entry(label, default):
        tk.Label(root, text=label).pack(padx=40, pady=(15, 3))
        box = tk.Entry(root, justify="center", font=("Arial", 14))
        box.insert(0, default)
        box.pack()
        return box

    cooking = entry("Total cooking time (minutes)", "")
    ringing = entry("Alarm rings for (seconds)", "30")
    error = tk.Label(root, fg="red")

    def start():
        try:
            minutes, seconds = int(cooking.get()), int(ringing.get())
            if minutes <= 0 or seconds <= 0:
                raise ValueError
        except ValueError:
            error.config(text="Enter whole numbers above 0")
            return
        values.extend([minutes, seconds])
        root.destroy()

    error.pack()
    tk.Button(root, text="Start", width=15, command=start).pack(pady=(0, 20))
    root.bind("<Return>", lambda event: start())
    cooking.focus()
    root.mainloop()
    return tuple(values) if values else None


def cook(model, minutes, ring_seconds):
    """Window 2. Returns True to set up a new dish, False to quit."""
    started = last_seen = time.time()  # cooking starts when Start is pressed
    total = minutes * MINUTE
    ring_start = None    # when the current alarm began
    last_beep = 0
    again = False
    points.clear()

    cap = cv2.VideoCapture(0)
    cv2.namedWindow("Kitchen Guard")
    cv2.setMouseCallback("Kitchen Guard", click)

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Cannot read the camera")
            break

        now = time.time()
        present = False
        if len(points) == 4:
            zone = cv2.convexHull(np.array(points, np.int32))
            present = person_in_zone(model, frame, zone)
            cv2.polylines(frame, [zone], True, (0, 255, 0), 2)
        for p in points:
            cv2.circle(frame, p, 5, (0, 0, 255), -1)

        # Until the area is marked, we cannot say the cook is away
        if present or len(points) < 4:
            last_seen = now

        cooked = now - started
        write(frame, f"Cooking {clock(cooked)} / {clock(total)}", 1)
        if len(points) < 4:
            write(frame, "Click 4 points around the cooking area", 2)
        else:
            write(frame, "You are here" if present else "You are away", 2)

        if should_alarm(cooked, total, now - last_seen):
            state = "should be ready" if cooked >= total else "is almost ready"
            message = f"Go back. Your food {state}"
            write(frame, message, 3, (0, 0, 255))
            if ring_start is None:
                ring_start = now
            if now - ring_start >= ring_seconds:
                stop_alert()
            elif now - last_beep > 6:
                alert(message)
                last_beep = now
        else:
            if ring_start is not None:
                stop_alert()
                ring_start = None
                last_beep = 0
            if cooked >= total:
                write(frame, "Time is up. Check your food", 3, (0, 255, 255))
        write(frame, "k: +5 min  c: redraw  r: new  q: quit", 4)
        write(frame, f"Alarm can start at {clock(warn_time(total))}", 5)

        cv2.imshow("Kitchen Guard", frame)
        key = chr(cv2.waitKey(1) & 0xFF)

        if key == "q" or cv2.getWindowProperty("Kitchen Guard",
                                               cv2.WND_PROP_VISIBLE) < 1:
            break
        elif key == "r":
            again = True
            break
        elif key == "k":
            total = max(total, cooked) + 5 * MINUTE
        elif key == "c":
            points.clear()

    stop_alert()
    cap.release()
    cv2.destroyAllWindows()
    return again


def main():
    model = YOLO("yolov8n.pt")  # downloads once, on the first run
    while True:
        values = setup()
        if values is None or not cook(model, *values):
            break


if __name__ == "__main__":
    main()
