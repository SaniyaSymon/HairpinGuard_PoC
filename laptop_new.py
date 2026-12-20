import csv
import os
import re
import time
from datetime import datetime

import cv2
import numpy as np
import onnxruntime as ort
import serial
from serial.tools import list_ports

MODEL = "yolov8n.onnx"
CAM_INDEX = 0
PORT = None
BAUD = 115200
SITE_ID = "hairpin_01"
LOG_DIR = "logs"
CONF = 0.55
IOU = 0.45
SIZE = 640
ON_FRAMES = 3
OFF_FRAMES = 30
SEND_EVERY = 0.5

ANIMALS = {16: "dog", 17: "horse", 18: "sheep", 19: "cow",
           20: "elephant", 21: "bear", 22: "zebra", 23: "giraffe"}
IDS = list(ANIMALS.keys())

FIELDS = ["timestamp", "site_id", "event", "label", "confidence",
          "speed_kmh", "duration_s"]


class EventLog:
    def __init__(self):
        os.makedirs(LOG_DIR, exist_ok=True)
        name = datetime.now().strftime("events_%Y%m%d_%H%M%S.csv")
        self.path = os.path.join(LOG_DIR, name)
        self.f = open(self.path, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        self.w.writerow(FIELDS)
        self.f.flush()
        print("Logging to", self.path)

    def add(self, event, label="", conf="", speed="", dur=""):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if conf != "":
            conf = round(float(conf), 2)
        if speed != "":
            speed = round(float(speed), 1)
        self.w.writerow([ts, SITE_ID, event, label, conf, speed, dur])
        self.f.flush()

    def close(self):
        try:
            self.f.close()
        except Exception:
            pass


def find_port():
    if PORT:
        return PORT
    for p in list_ports.comports():
        desc = (p.description or "")
        if p.vid == 0x2E8A or "MicroPython" in desc or "USB Serial" in desc:
            return p.device
    return None


def open_serial():
    port = find_port()
    if not port:
        print("No Pico found - running in test mode (nothing is sent).")
        return None
    try:
        s = serial.Serial(port, BAUD, timeout=0)
        print("Pico connected on", port)
        return s
    except Exception as e:
        print("Could not open", port, "-", e)
        print("Close Thonny and try again. Running in test mode.")
        return None


def letterbox(img):
    h, w = img.shape[:2]
    r = min(SIZE / h, SIZE / w)
    nh, nw = int(round(h * r)), int(round(w * r))
    resized = cv2.resize(img, (nw, nh))
    canvas = np.full((SIZE, SIZE, 3), 114, np.uint8)
    top, left = (SIZE - nh) // 2, (SIZE - nw) // 2
    canvas[top:top + nh, left:left + nw] = resized
    return canvas, r, left, top


def detect(sess, inp, frame):
    canvas, r, left, top = letterbox(frame)
    blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, (SIZE, SIZE), swapRB=True)
    out = sess.run(None, {inp: blob})[0][0].T
    scores = out[:, 4:][:, IDS]
    best = scores.argmax(1)
    conf = scores.max(1)
    keep = conf > CONF
    if not keep.any():
        return []
    out, best, conf = out[keep], best[keep], conf[keep]
    cx, cy, w, h = out[:, 0], out[:, 1], out[:, 2], out[:, 3]
    x = (cx - w / 2 - left) / r
    y = (cy - h / 2 - top) / r
    boxes = np.stack([x, y, w / r, h / r], axis=1)
    idx = cv2.dnn.NMSBoxes(boxes.tolist(), conf.tolist(), CONF, IOU)
    idx = np.array(idx).flatten()
    res = []
    for i in idx:
        bx, by, bw, bh = boxes[i]
        res.append((int(bx), int(by), int(bw), int(bh),
                    ANIMALS[IDS[best[i]]], float(conf[i])))
    return res


def main():
    sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    inp = sess.get_inputs()[0].name
    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("Webcam not opened")
        return
    ser = open_serial()
    log = EventLog()
    log.add("SESSION_START")

    hits = miss = 0
    animal_on = False
    last_send = 0
    start_t = 0
    votes, peak = {}, {}
    lock_name, lock_conf = "", 0.0
    last_speed, last_speed_t = None, 0
    rx = ""

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            dets = detect(sess, inp, frame)
            was_on = animal_on

            if dets:
                hits += 1
                miss = 0
                for d in dets:
                    votes[d[4]] = votes.get(d[4], 0.0) + d[5]
                    peak[d[4]] = max(peak.get(d[4], 0.0), d[5])
                if animal_on:
                    lock_conf = max(lock_conf, peak.get(lock_name, 0.0))
            else:
                miss += 1
                hits = 0
                if not animal_on:
                    votes, peak = {}, {}
            if hits >= ON_FRAMES:
                animal_on = True
            if miss >= OFF_FRAMES:
                animal_on = False

            now = time.time()
            if animal_on and not was_on:
                start_t = now
                lock_name = max(votes, key=votes.get)
                lock_conf = peak[lock_name]
                log.add("ANIMAL_START", lock_name, lock_conf)
            if was_on and not animal_on:
                log.add("ANIMAL_END", lock_name, lock_conf, "",
                        round(now - start_t, 1))
                votes, peak = {}, {}
                lock_name, lock_conf = "", 0.0

            for (x, y, w, h, name, c) in dets:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(frame, "%s %.2f" % (name, c), (x, max(15, y - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            if now - last_send >= SEND_EVERY:
                last_send = now
                if ser:
                    try:
                        ser.write(b"C" if animal_on else b"N")
                    except Exception as e:
                        print("Serial error:", e)
                        ser = None

            if ser:
                try:
                    data = ser.read(ser.in_waiting or 1)
                    if data:
                        rx += data.decode(errors="ignore")
                except Exception:
                    pass
                while "\n" in rx:
                    line, rx = rx.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    print(line)
                    if "LOG:RADAR" in line:
                        m = re.search(r"speed=(-?\d+)", line)
                        if m:
                            last_speed = abs(int(m.group(1))) * 0.036
                            last_speed_t = now
                    elif "LOG:STATE" in line:
                        st = line.split()[-1]
                        if st in ("VEHICLE", "OVERSPEED"):
                            spd = ""
                            if last_speed is not None and now - last_speed_t < 3:
                                spd = last_speed
                            log.add("PICO_" + st, "", "", spd)

            status = "ANIMAL: SEND C" if animal_on else "CLEAR: SEND N"
            col = (0, 0, 255) if animal_on else (0, 200, 0)
            cv2.putText(frame, status, (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2)
            cv2.imshow("Hairpin Guard - press q to quit", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        if animal_on:
            log.add("ANIMAL_END", lock_name, lock_conf, "",
                    round(time.time() - start_t, 1))
        log.add("SESSION_END")
        log.close()
        if ser:
            try:
                ser.write(b"N")
                ser.close()
            except Exception:
                pass
        cap.release()
        cv2.destroyAllWindows()
        print("Log saved:", log.path)


main()