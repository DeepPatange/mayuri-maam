# NeuroDetect - Parkinson's Disease Prediction Using Deep Learning

**Project by: Mayuri** | M.Tech Project 2026

A full-stack web application that uses two EfficientNetB0 specialists (one for spiral drawings, one for wave drawings) with transfer learning and test-time augmentation to detect Parkinson's disease from hand-drawn images.

Current held-out test performance (300 images, spiral + wave combined):

| Metric | Value |
|---|---:|
| Accuracy | 0.863 |
| Precision | 0.861 |
| Recall | 0.867 |
| F1 | 0.864 |
| ROC-AUC | 0.930 |

Per-type: spiral specialist 0.827 acc / 0.891 AUC, wave specialist 0.900 acc / 0.969 AUC.

---

## Features

- **AI-powered prediction** — upload a spiral/wave drawing and get a classification + confidence score
- **Specialist routing** — the backend picks the right model based on the drawing type submitted
- **4-view test-time augmentation** — raw + horizontal flip + vertical flip + both, averaged
- **Interactive drawing canvas** — draw directly in the browser
- **Grad-CAM visualisation** — heatmap showing what the model looked at
- **Model performance dashboard** — training curves, confusion matrix, metrics

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Tailwind CSS, Framer Motion, Vite |
| Backend | Python, Flask, Flask-CORS |
| ML Model | TensorFlow / Keras, EfficientNetB0 (two specialists) |
| Visualisation | Grad-CAM, OpenCV |
| Data | NumPy, Scikit-learn, Pillow |

---

## Project Structure

```
mayuri/
├── augmented_hw_dataset/       # Pre-split, pre-augmented training data
│   ├── spiral/{training,validation,testing}/{healthy,parkinson}/
│   └── wave/{training,validation,testing}/{healthy,parkinson}/
├── backend/
│   ├── app.py                  # Flask API (loads both specialists, TTA on predict)
│   ├── config.py               # Paths + constants
│   ├── requirements.txt
│   ├── model/
│   │   ├── train_per_type.py          # Trainer for the two specialists
│   │   ├── parkinsons_spiral.h5       # Spiral specialist
│   │   ├── parkinsons_wave.h5         # Wave specialist
│   │   ├── training_history_per_type.json
│   │   └── class_indices.json
│   └── utils/
│       ├── preprocessing.py
│       └── grad_cam.py
├── frontend/                   # Standalone React app (calls /api/*)
├── src/                        # Root Vite SPA (design surface)
└── index.html
```

---

## Setup & Run

### Prerequisites
- Python 3.9+ (TensorFlow 2.16.x)
- Node.js 18+
- pip, npm

### 1. Install dependencies
```bash
# Backend
cd backend
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

### 2. (Optional) Retrain the models
The repo ships with pre-trained specialists in `backend/model/`. To retrain on `augmented_hw_dataset/`:

```bash
python3 backend/model/train_per_type.py
```

Training takes ~15–20 minutes on CPU for both specialists combined. Outputs:
- `backend/model/parkinsons_spiral.h5`
- `backend/model/parkinsons_wave.h5`
- `backend/model/training_history_per_type.json`

### 3. Start the app
```bash
# Terminal 1: Backend (port 5001)
cd backend
python3 app.py

# Terminal 2: Frontend (port 5173)
cd frontend
npm run dev
```

Open http://localhost:5173.

---

## Model Architecture

Two EfficientNetB0 specialists (one per drawing type), each trained with a two-phase transfer-learning schedule:

```
EfficientNetB0 (ImageNet weights)
    → GlobalAveragePooling2D
    → BatchNormalization → Dropout(0.4)
    → Dense(256, ReLU)
    → BatchNormalization → Dropout(0.4)
    → Dense(1, Sigmoid)
```

- **Phase 1** — head only, LR 1e-3, 25 epochs
- **Phase 2** — last 30 base-model layers unfrozen, LR 1e-5, up to 40 epochs
- **Inference** — 4-view TTA (raw + h-flip + v-flip + both) averaged per prediction
- **Selection** — `ModelCheckpoint(val_accuracy)` + `EarlyStopping(val_loss)` + `ReduceLROnPlateau`

---

## API

| Method | Path | Body |
|---|---|---|
| GET | `/api/health` | — |
| GET | `/api/model-info` | — (returns `training_history_per_type.json`) |
| POST | `/api/predict` | `multipart/form-data` with `image` file + `drawing_type` (`spiral` or `wave`) |
| POST | `/api/predict-canvas` | JSON `{ image_data: base64, drawing_type: 'spiral' \| 'wave' }` |

Response:
```json
{
  "prediction": "parkinson" | "healthy",
  "confidence": 0.0 - 1.0,
  "drawing_type": "spiral" | "wave",
  "original_url": "/api/static/...",
  "grad_cam_url": "/api/static/..."
}
```

---

## Author

**Mayuri** — M.Tech Project, Parkinson's Disease Prediction Using Deep Learning
