"""Local visual cues from a single frame, with no identity tracking."""
import cv2
import numpy as np


class Gestures:
    def __init__(self):
        self.face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.smile = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_smile.xml")
        if self.face.empty() or self.smile.empty():
            raise RuntimeError("Faltan los clasificadores de OpenCV.")
        self.hits = 0

    def observe(self, image):
        frame = image.copy()
        frame.thumbnail((480, 320))
        gray = cv2.equalizeHist(np.asarray(frame.convert("L")))
        faces = self.face.detectMultiScale(gray, 1.12, 5, minSize=(52, 52))
        if not len(faces):
            self.hits = 0
            return "Sin rostros frontales detectados"
        x, y, width, height = max(faces, key=lambda rect: rect[2]*rect[3])
        mouth = gray[y + height // 2:y + height, x:x + width]
        smiles = self.smile.detectMultiScale(mouth, 1.15, 18, minSize=(20, 10))
        self.hits = min(2, self.hits + 1) if len(smiles) else 0
        return "Posible sonrisa visible" if self.hits >= 2 else f"Rostros frontales visibles: {len(faces)}"
