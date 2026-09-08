"""Webcam-based face recognition using OpenCV's LBPH recognizer
(opencv-contrib-python). This is a lightweight, fully offline, personal
convenience gate -- good for "is the enrolled user probably in front of the PC",
not bank-vault security. See scripts/enroll_face.py to train it, and
README.md for a note on using real Windows Hello instead, if your
hardware supports it.
"""
import json
import time
import threading
from pathlib import Path

from core.logging_utils import add_log

try:
    import cv2
except ImportError:
    cv2 = None


class FaceAuthenticator:
    def __init__(self, data_dir: Path, confidence_threshold=70.0, auth_timeout=25.0):
        self.data_dir = data_dir
        self.model_path = data_dir / "face_model.yml"
        self.labels_path = data_dir / "labels.json"
        self.confidence_threshold = confidence_threshold
        self.auth_timeout = auth_timeout

        self.cascade = None
        self.recognizer = None
        self.labels = {}

        self.running = False
        self.thread = None

        self.user = None
        self.last_seen = 0
        self.last_frame = None  # latest BGR frame, for the lock-screen preview
        self.lock = threading.Lock()

        if cv2 is not None:
            self.cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            self.load_model()
        else:
            add_log("face", "opencv-contrib-python not installed; face auth disabled.")

    def load_model(self):
        if not self.model_path.exists() or not self.labels_path.exists():
            add_log("face", "No face model found. Run scripts/enroll_face.py first.")
            return
        try:
            self.recognizer = cv2.face.LBPHFaceRecognizer_create()
            self.recognizer.read(str(self.model_path))
            self.labels = json.loads(self.labels_path.read_text())
            add_log("face", "Face model loaded.")
        except Exception as e:
            add_log("face", f"Failed to load face model: {e}")

    def start(self):
        if self.running or cv2 is None:
            return
        self.running = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def run(self):
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)  # CAP_DSHOW opens faster on Windows
        if not cap.isOpened():
            add_log("face", "Camera unavailable.")
            self.running = False
            return

        while self.running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(1)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = ()
            if self.cascade is not None:
                faces = self.cascade.detectMultiScale(
                    gray, scaleFactor=1.2, minNeighbors=5, minSize=(100, 100)
                )

            current_user = None
            # NOTE: use len(faces), never a bare "if faces:" -- detectMultiScale
            # returns a numpy array when it finds anything, and numpy raises
            # "truth value of an array is ambiguous" on a plain truthiness check.
            if len(faces) and self.recognizer is not None:
                x, y, w, h = max(faces, key=lambda rect: rect[2] * rect[3])
                face = cv2.resize(gray[y:y + h, x:x + w], (200, 200))
                try:
                    label, confidence = self.recognizer.predict(face)
                except Exception:
                    label, confidence = -1, 999.0

                if label != -1 and confidence <= self.confidence_threshold:
                    current_user = self.labels.get(str(label), "unknown")
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 200, 0), 2)
                else:
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 200), 2)

            with self.lock:
                self.last_frame = frame
                if current_user:
                    self.user = current_user
                    self.last_seen = time.time()
                elif time.time() - self.last_seen > self.auth_timeout:
                    self.user = None

            time.sleep(0.08)

        cap.release()

    def get_user(self):
        with self.lock:
            if self.user and time.time() - self.last_seen <= self.auth_timeout:
                return self.user
            return None

    def get_preview_frame(self):
        with self.lock:
            return None if self.last_frame is None else self.last_frame.copy()
