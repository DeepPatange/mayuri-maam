import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

# Per-drawing-type specialists + combined history
SPIRAL_MODEL_PATH = os.path.join(BASE_DIR, "model", "parkinsons_spiral.h5")
WAVE_MODEL_PATH = os.path.join(BASE_DIR, "model", "parkinsons_wave.h5")
CLASS_INDICES_PATH = os.path.join(BASE_DIR, "model", "class_indices.json")
TRAINING_HISTORY_PATH = os.path.join(BASE_DIR, "model", "training_history_per_type.json")
IMG_SIZE = 224

DATASET_DIR = os.path.join(PROJECT_ROOT, "augmented_hw_dataset")

# Built frontend (vite build output) served by Flask in production
FRONTEND_DIST = os.path.join(PROJECT_ROOT, "frontend", "dist")

# Upload
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
STATIC_FOLDER = os.path.join(BASE_DIR, "static")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "webp"}
MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB
