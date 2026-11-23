"""
Parkinson's Disease Prediction - Flask API Server

Loads two drawing-type specialists (spiral, wave) and routes predictions based
on the `drawing_type` the client submits. Uses 4-view test-time augmentation
(raw + h-flip + v-flip + h+v-flip) for the most stable prediction.

Endpoints:
    GET  /api/health         - Health check
    POST /api/predict        - Predict from uploaded image
    POST /api/predict-canvas - Predict from canvas drawing (base64)
    GET  /api/model-info     - Model performance statistics
"""

from __future__ import annotations

import os
import json
import uuid
import base64
from io import BytesIO

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from PIL import Image
import numpy as np

from config import (
    SPIRAL_MODEL_PATH, WAVE_MODEL_PATH, TRAINING_HISTORY_PATH, CLASS_INDICES_PATH,
    UPLOAD_FOLDER, STATIC_FOLDER, ALLOWED_EXTENSIONS, MAX_CONTENT_LENGTH, IMG_SIZE,
    FRONTEND_DIST
)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
CORS(app, resources={r"/api/*": {"origins": "*"}})

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(STATIC_FOLDER, exist_ok=True)

MODELS = {}  # drawing_type -> loaded keras Model


def load_models():
    import tensorflow as tf
    for drawing_type, path in (("spiral", SPIRAL_MODEL_PATH), ("wave", WAVE_MODEL_PATH)):
        if os.path.exists(path):
            MODELS[drawing_type] = tf.keras.models.load_model(path)
            print(f"Loaded {drawing_type} specialist from {path}")
        else:
            print(f"WARNING: {drawing_type} model not found at {path}")


def resolve_drawing_type(raw: str | None) -> str:
    """Normalise to 'spiral' or 'wave'. Defaults to spiral when unknown."""
    value = (raw or "").strip().lower()
    return value if value in ("spiral", "wave") else "spiral"


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def predict_with_tta(model, img_array: np.ndarray) -> tuple[str, float]:
    """
    4-view TTA: raw + horizontal-flip + vertical-flip + both-flipped.
    img_array shape: (1, H, W, 3), already preprocessed.
    """
    views = [
        img_array,
        img_array[:, :, ::-1, :],
        img_array[:, ::-1, :, :],
        img_array[:, ::-1, ::-1, :],
    ]
    probs = [float(model.predict(v, verbose=0)[0][0]) for v in views]
    confidence = float(np.mean(probs))
    if confidence > 0.5:
        return "parkinson", confidence
    return "healthy", 1.0 - confidence


# ==================== ROUTES ====================

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "models_loaded": sorted(MODELS.keys()),
    })


@app.route("/api/predict", methods=["POST"])
def predict():
    """Predict from an uploaded image file."""
    drawing_type = resolve_drawing_type(request.form.get("drawing_type"))
    model = MODELS.get(drawing_type)
    if model is None:
        return jsonify({"error": f"{drawing_type} model not loaded."}), 503

    if "image" not in request.files:
        return jsonify({"error": "No image file provided."}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400
    if not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type. Use PNG, JPG, or JPEG."}), 415

    try:
        ext = file.filename.rsplit(".", 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        from utils.preprocessing import preprocess_image
        img_array = preprocess_image(filepath)

        label, confidence = predict_with_tta(model, img_array)

        from utils.grad_cam import generate_grad_cam
        grad_cam_filename = generate_grad_cam(model, img_array, filepath)

        original_filename = f"original_{filename}"
        original_dest = os.path.join(STATIC_FOLDER, original_filename)
        Image.open(filepath).convert("RGB").resize((IMG_SIZE, IMG_SIZE)).save(original_dest)

        response = {
            "prediction": label,
            "confidence": confidence,
            "drawing_type": drawing_type,
            "original_url": f"/api/static/{original_filename}",
            "grad_cam_url": f"/api/static/{grad_cam_filename}" if grad_cam_filename else None,
        }

        os.remove(filepath)
        return jsonify(response)

    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500


@app.route("/api/predict-canvas", methods=["POST"])
def predict_canvas():
    """Predict from a base64-encoded canvas drawing."""
    data = request.get_json() or {}
    drawing_type = resolve_drawing_type(data.get("drawing_type"))
    model = MODELS.get(drawing_type)
    if model is None:
        return jsonify({"error": f"{drawing_type} model not loaded."}), 503

    if "image_data" not in data:
        return jsonify({"error": "No image data provided."}), 400

    try:
        base64_data = data["image_data"]
        img_b64 = base64_data.split(",", 1)[1] if "," in base64_data else base64_data

        img_bytes = base64.b64decode(img_b64)
        temp_filename = f"{uuid.uuid4().hex}.png"
        temp_path = os.path.join(UPLOAD_FOLDER, temp_filename)

        canvas_img = Image.open(BytesIO(img_bytes)).convert("RGB")
        inverted = Image.fromarray(255 - np.array(canvas_img))
        inverted.save(temp_path)

        from utils.preprocessing import preprocess_canvas_image
        img_array = preprocess_canvas_image(base64_data)

        label, confidence = predict_with_tta(model, img_array)

        from utils.grad_cam import generate_grad_cam
        grad_cam_filename = generate_grad_cam(model, img_array, temp_path)

        original_filename = f"original_{temp_filename}"
        original_dest = os.path.join(STATIC_FOLDER, original_filename)
        inverted.resize((IMG_SIZE, IMG_SIZE)).save(original_dest)

        response = {
            "prediction": label,
            "confidence": confidence,
            "drawing_type": drawing_type,
            "original_url": f"/api/static/{original_filename}",
            "grad_cam_url": f"/api/static/{grad_cam_filename}" if grad_cam_filename else None,
        }

        os.remove(temp_path)
        return jsonify(response)

    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500


@app.route("/api/model-info", methods=["GET"])
def model_info():
    if not os.path.exists(TRAINING_HISTORY_PATH):
        return jsonify({"error": "No training data found. Train the model first."}), 404
    with open(TRAINING_HISTORY_PATH, "r") as f:
        return jsonify(json.load(f))


@app.route("/api/static/<path:filename>", methods=["GET"])
def serve_static(filename):
    return send_from_directory(STATIC_FOLDER, filename)


# -------------- Serve built React SPA (production mode) --------------

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_spa(path):
    """Serve the built frontend; fall back to index.html for client-side routing."""
    if not os.path.isdir(FRONTEND_DIST):
        return jsonify({
            "error": "Frontend not built. Run `npm run build` in frontend/."
        }), 503
    target = os.path.join(FRONTEND_DIST, path)
    if path and os.path.isfile(target):
        return send_from_directory(FRONTEND_DIST, path)
    return send_from_directory(FRONTEND_DIST, "index.html")


# Load models at import time so production WSGI servers (e.g. gunicorn) have
# them ready before the first request. With `--preload`, this runs once in
# the master process and is forked into workers.
load_models()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
