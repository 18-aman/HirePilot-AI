import cv2
import mediapipe as mp
import numpy as np
from ultralytics import YOLO
import logging

logging.getLogger("ultralytics").setLevel(logging.WARNING)

# Initialize MediaPipe Face Detection
mp_face_detection = mp.solutions.face_detection
face_detection = mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)

# Initialize YOLOv8 for cell phone detection
try:
    yolo_model = YOLO("yolov8n.pt")
except Exception as e:
    print(f"Failed to load YOLO model: {e}")
    yolo_model = None

def analyze_frame(frame: np.ndarray) -> dict:
    """
    Process an image frame using OpenCV and MediaPipe.
    Detects face count and basic gaze/abnormalities.
    Returns a dictionary with proctoring metrics.
    """
    face_count = 0
    trust_penalty = 0
    flags = []
    
    # YOLOv8 Cell Phone Detection (COCO Class 67 = cell phone)
    if yolo_model is not None:
        try:
            yolo_results = yolo_model(frame, classes=[67], verbose=False)
            for r in yolo_results:
                if len(r.boxes) > 0:
                    flags.append("PHONE_DETECTED")
                    trust_penalty += 60
                    break
        except Exception as e:
            print(f"DEBUG: YOLO error: {e}")
    else:
        print("DEBUG: yolo_model is None, skipping phone detection")
        
    try:
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = face_detection.process(rgb_frame)
        
        if results and results.detections:
            face_count = len(results.detections)
            if face_count > 1:
                flags.append("PROXY_HELP_DETECTED")
                trust_penalty += 60
        else:
            flags.append("ABSOLUTE_ABSENCE")
            trust_penalty += 60
    except Exception as e:
        print(f"DEBUG: MediaPipe Error: {e}")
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
