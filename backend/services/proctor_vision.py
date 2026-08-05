import cv2
import numpy as np
import logging

logging.getLogger("ultralytics").setLevel(logging.WARNING)

# Initialize OpenCV Haar Cascade for Face Detection
import os
cascade_path = os.path.join(cv2.data.haarcascades, 'haarcascade_frontalface_default.xml')
face_cascade = cv2.CascadeClassifier(cascade_path)

# YOLO has been removed due to memory limits on Render (Free Tier 512MB RAM)
yolo_model = None

def analyze_frame(frame: np.ndarray) -> dict:
    """
    Process an image frame using OpenCV Haar Cascades.
    Detects face count to ensure exactly one person is present.
    Returns a dictionary with proctoring metrics.
    """
    face_count = 0
    trust_penalty = 0
    flags = []
    
    try:
        # Convert to grayscale for Haar Cascades
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect faces
        faces = face_cascade.detectMultiScale(gray_frame, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        face_count = len(faces)
        
        if face_count > 1:
            flags.append("PROXY_HELP_DETECTED")
            trust_penalty += 60
        elif face_count == 0:
            flags.append("ABSOLUTE_ABSENCE")
            trust_penalty += 60
            
    except Exception as e:
        print(f"DEBUG: OpenCV Error: {e}")
        flags.append("ABSOLUTE_ABSENCE")
        trust_penalty += 60
    
    return {
        "face_count": face_count,
        "flags": flags,
        "trust_penalty": trust_penalty
    }

def update_trust_score(current_score: float, metrics: dict) -> float:
    """
    Compute rolling trust score.
    """
    new_score = current_score - metrics.get("trust_penalty", 0)
    return max(0.0, new_score)
