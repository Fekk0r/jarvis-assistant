"""Run this once to enroll your face for Jarvis's face-based
authentication.

Usage:
    python scripts/enroll_face.py "Your Name"

Captures ~40 face samples from your webcam, trains an LBPH recognizer,
and saves data/face_model.yml + data/labels.json. This gates
privileged assistant actions and the optional Assistant Lock overlay
-- it is NOT a replacement for Windows login.
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

import cv2
import numpy as np

SAMPLES_NEEDED = 40


def main():
    if len(sys.argv) < 2:
        print('Usage: python scripts/enroll_face.py "Your Name"')
        sys.exit(1)

    name = sys.argv[1].strip()
    label_id = 0

    labels_path = config.DATA_DIR / "labels.json"
    labels = {}
    if labels_path.exists():
        labels = json.loads(labels_path.read_text())
        existing = {v: int(k) for k, v in labels.items()}
        if name in existing:
            label_id = existing[name]
        else:
            label_id = max([int(k) for k in labels.keys()], default=-1) + 1

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("Could not open webcam.")
        sys.exit(1)

    print(f"Enrolling '{name}'. Look at the camera and move your head slightly.")
    print("Press 'q' to stop early.")

    faces_collected = []
    while len(faces_collected) < SAMPLES_NEEDED:
        ret, frame = cap.read()
        if not ret:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(100, 100))

        for (x, y, w, h) in faces:
            face = cv2.resize(gray[y:y + h, x:x + w], (200, 200))
            faces_collected.append(face)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 200, 0), 2)
            break  # one face per frame is enough

        cv2.putText(
            frame, f"Samples: {len(faces_collected)}/{SAMPLES_NEEDED}",
            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 0), 2,
        )
        cv2.imshow("Enroll Face - press q to cancel", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()

    if len(faces_collected) < 10:
        print("Not enough samples captured. Try again with better lighting.")
        sys.exit(1)

    model_path = config.DATA_DIR / "face_model.yml"
    recognizer = cv2.face.LBPHFaceRecognizer_create()

    if model_path.exists():
        try:
            recognizer.read(str(model_path))
        except Exception:
            pass  # start fresh if the existing model can't be read

    ids_arr = np.array([label_id] * len(faces_collected))

    if model_path.exists():
        recognizer.update(faces_collected, ids_arr)
    else:
        recognizer.train(faces_collected, ids_arr)

    recognizer.write(str(model_path))

    labels[str(label_id)] = name
    labels_path.write_text(json.dumps(labels, indent=2))

    print(f"Done. Enrolled '{name}' with {len(faces_collected)} samples as label {label_id}.")


if __name__ == "__main__":
    main()
