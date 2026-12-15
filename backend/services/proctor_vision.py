"""Transient, coarse face-count observations. Frames are never retained."""
import os
from threading import Lock

import cv2
import numpy as np


classifier_lock = Lock()
face_cascade = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
profile_cascade = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_profileface.xml"))


def frame_header_is_jpeg(data):
    """Bound JPEG dimensions before OpenCV allocates a decoded frame."""
    if not data.startswith(b"\xff\xd8"):
        return False
    offset = 2
    while offset + 4 < len(data) and data[offset] == 255:
        marker = data[offset + 1]
        if marker == 255:
            offset += 1
            continue
        if marker in (0, 0xD9, 0xDA):
            return False
        length = int.from_bytes(data[offset + 2:offset + 4], "big")
        if length < 2 or offset + 2 + length > len(data):
            return False
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            if length < 8:
                return False
            height = int.from_bytes(data[offset + 5:offset + 7], "big")
            width = int.from_bytes(data[offset + 7:offset + 9], "big")
            return 0 < width <= 1280 and 0 < height <= 1280
        offset += 2 + length
    return False


def analyze_frame(frame: np.ndarray) -> dict:
    try:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        with classifier_lock:
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
            profile = not len(faces) and not profile_cascade.empty() and any(
                len(profile_cascade.detectMultiScale(image, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)))
                for image in (gray, cv2.flip(gray, 1))
            )
    except cv2.error:
        return {"flags": [], "trust_penalty": 0}
    if len(faces) > 1:
        flags = ["MULTIPLE_FACES_OBSERVED"]
    elif profile:
        flags = ["FACE_PROFILE_OBSERVED"]
    else:
        flags = ["NO_FACE_OBSERVED"] if not len(faces) else []
    return {"flags": flags, "trust_penalty": 0}
