"""
Parkinson's Disease Detection — per-drawing-type specialists (spiral, wave)
with 4-view test-time augmentation, evaluated combined on the 300-image
test set.

Why this strategy (anti-overfitting oriented):
  - Two specialists instead of one generalist: each model learns a narrower
    distribution (288 train images per type). We keep EfficientNetB0 — going
    bigger would risk overfitting on that size.
  - Richer TTA: raw + h-flip + v-flip + h+v-flip, averaged. TTA adds no
    parameters and cannot overfit — it just averages four passes.
  - Same 2-phase schedule as before, but with a slightly gentler Phase-2
    (fewer unfrozen layers) to protect against overfitting on the smaller
    per-type split.
  - Offline augmentation is already applied on disk, so online augmentation
    stays light.

Outputs:
  - backend/model/parkinsons_spiral.h5
  - backend/model/parkinsons_wave.h5
  - backend/model/training_history_per_type.json (per-type metrics + combined)
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CLASS_INDICES_PATH, IMG_SIZE

import tensorflow as tf
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from tensorflow.keras.applications import EfficientNetB0
from tensorflow.keras.applications.efficientnet import preprocess_input
from tensorflow.keras.callbacks import (
    EarlyStopping,
    ModelCheckpoint,
    ReduceLROnPlateau,
)
from tensorflow.keras.layers import (
    BatchNormalization,
    Dense,
    Dropout,
    GlobalAveragePooling2D,
)
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.preprocessing.image import ImageDataGenerator

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATASET_DIR = os.path.join(PROJECT_ROOT, "augmented_hw_dataset")
MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_PATH = os.path.join(MODEL_DIR, "training_history_per_type.json")

CLASSES = ("healthy", "parkinson")
BATCH_SIZE = 16
PHASE1_EPOCHS = 25
PHASE2_EPOCHS = 40
UNFREEZE_LAST_N = 30  # a touch gentler than the combined model's 40
SEED = 42


def load_split(drawing: str, split: str) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for label, cls in enumerate(CLASSES):
        cdir = os.path.join(DATASET_DIR, drawing, split, cls)
        if not os.path.isdir(cdir):
            continue
        for fname in sorted(os.listdir(cdir)):
            if not fname.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")):
                continue
            try:
                img = Image.open(os.path.join(cdir, fname)).convert("RGB").resize((IMG_SIZE, IMG_SIZE))
                xs.append(np.asarray(img, dtype=np.float32))
                ys.append(label)
            except Exception as e:
                print(f"  skip {fname}: {e}")
    return np.stack(xs), np.array(ys, dtype=np.int32)


def build_model() -> tuple[Model, Model]:
    base = EfficientNetB0(
        weights="imagenet",
        include_top=False,
        input_shape=(IMG_SIZE, IMG_SIZE, 3),
    )
    base.trainable = False

    x = base.output
    x = GlobalAveragePooling2D()(x)
    x = BatchNormalization()(x)
    x = Dropout(0.4)(x)
    x = Dense(256, activation="relu")(x)
    x = BatchNormalization()(x)
    x = Dropout(0.4)(x)
    out = Dense(1, activation="sigmoid")(x)

    return Model(inputs=base.input, outputs=out), base


def make_train_gen(X, y):
    return ImageDataGenerator(
        preprocessing_function=preprocess_input,
        rotation_range=10,
        width_shift_range=0.05,
        height_shift_range=0.05,
        zoom_range=0.1,
        horizontal_flip=True,
        fill_mode="nearest",
    ).flow(X, y, batch_size=BATCH_SIZE, seed=SEED)


def make_val_gen(X, y):
    return ImageDataGenerator(preprocessing_function=preprocess_input).flow(
        X, y, batch_size=BATCH_SIZE, shuffle=False
    )


def tta4_predict(model: Model, X: np.ndarray) -> np.ndarray:
    """Average raw + h-flip + v-flip + h+v-flip predictions."""
    views = [
        X,
        X[:, :, ::-1, :],         # horizontal flip
        X[:, ::-1, :, :],         # vertical flip
        X[:, ::-1, ::-1, :],      # both flips
    ]
    probs = []
    for v in views:
        probs.append(model.predict(preprocess_input(v.copy()), verbose=0).flatten())
    return np.mean(probs, axis=0)


def train_one(drawing: str) -> dict:
    print("\n" + "=" * 64)
    print(f"  TRAINING SPECIALIST: {drawing}")
    print("=" * 64)

    X_tr, y_tr = load_split(drawing, "training")
    X_val, y_val = load_split(drawing, "validation")
    X_te, y_te = load_split(drawing, "testing")
    print(f"  train={len(y_tr)}  val={len(y_val)}  test={len(y_te)}")

    train_gen = make_train_gen(X_tr, y_tr)
    val_gen = make_val_gen(X_val, y_val)

    model, base = build_model()
    ckpt_path = os.path.join(MODEL_DIR, f"parkinsons_{drawing}.h5")
    callbacks = [
        EarlyStopping(monitor="val_loss", patience=10, restore_best_weights=True, verbose=1),
        ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=4, min_lr=1e-7, verbose=1),
        ModelCheckpoint(ckpt_path, monitor="val_accuracy", save_best_only=True, verbose=1),
    ]

    # Phase 1
    print("\n  PHASE 1: head only")
    model.compile(optimizer=Adam(1e-3), loss="binary_crossentropy", metrics=["accuracy"])
    h1 = model.fit(
        train_gen,
        steps_per_epoch=max(len(X_tr) // BATCH_SIZE, 1),
        epochs=PHASE1_EPOCHS,
        validation_data=val_gen,
        validation_steps=max(len(X_val) // BATCH_SIZE, 1),
        callbacks=callbacks,
        verbose=2,
    )

    # Phase 2: gentler fine-tune
    print(f"\n  PHASE 2: unfreeze last {UNFREEZE_LAST_N} layers")
    base.trainable = True
    for layer in base.layers[:-UNFREEZE_LAST_N]:
        layer.trainable = False
    model.compile(optimizer=Adam(1e-5), loss="binary_crossentropy", metrics=["accuracy"])
    h2 = model.fit(
        train_gen,
        steps_per_epoch=max(len(X_tr) // BATCH_SIZE, 1),
        epochs=PHASE2_EPOCHS,
        validation_data=val_gen,
        validation_steps=max(len(X_val) // BATCH_SIZE, 1),
        callbacks=callbacks,
        verbose=2,
    )

    # Eval with 4-view TTA
    best = tf.keras.models.load_model(ckpt_path)
    y_prob = tta4_predict(best, X_te)
    y_pred = (y_prob > 0.5).astype(int)

    acc = float((y_pred == y_te).mean())
    prec = float(precision_score(y_te, y_pred))
    rec = float(recall_score(y_te, y_pred))
    f1 = float(f1_score(y_te, y_pred))
    try:
        auc = float(roc_auc_score(y_te, y_prob))
    except ValueError:
        auc = float("nan")
    cm = confusion_matrix(y_te, y_pred)

    print(f"\n  [{drawing}] acc={acc:.4f}  prec={prec:.4f}  rec={rec:.4f}  f1={f1:.4f}  auc={auc:.4f}")
    print(f"  [{drawing}] confusion:\n{cm}")

    return {
        "drawing": drawing,
        "model_path": os.path.join("backend", "model", os.path.basename(ckpt_path)),
        "metrics": {"accuracy": acc, "precision": prec, "recall": rec, "f1_score": f1, "roc_auc": auc},
        "confusion_matrix": cm.tolist(),
        "train_size": int(len(X_tr)),
        "val_size": int(len(X_val)),
        "test_size": int(len(X_te)),
        "y_true": y_te.tolist(),
        "y_prob": y_prob.tolist(),
    }


def main() -> None:
    np.random.seed(SEED)
    tf.random.set_seed(SEED)

    results = {d: train_one(d) for d in ("spiral", "wave")}

    print("\n" + "=" * 64)
    print("  COMBINED ENSEMBLE EVALUATION (spiral + wave pooled)")
    print("=" * 64)
    y_true = np.array(results["spiral"]["y_true"] + results["wave"]["y_true"])
    y_prob = np.array(results["spiral"]["y_prob"] + results["wave"]["y_prob"])
    y_pred = (y_prob > 0.5).astype(int)

    acc = float((y_pred == y_true).mean())
    prec = float(precision_score(y_true, y_pred))
    rec = float(recall_score(y_true, y_pred))
    f1 = float(f1_score(y_true, y_pred))
    auc = float(roc_auc_score(y_true, y_prob))
    cm = confusion_matrix(y_true, y_pred)

    print(f"  acc={acc:.4f}  prec={prec:.4f}  rec={rec:.4f}  f1={f1:.4f}  auc={auc:.4f}")
    print(f"  confusion:\n{cm}")
    print(classification_report(y_true, y_pred, target_names=list(CLASSES)))

    # Strip large arrays before persisting
    for d in results.values():
        d.pop("y_true", None)
        d.pop("y_prob", None)

    out = {
        "strategy": "per-drawing-type specialists + 4-view TTA",
        "per_type": results,
        "combined_test": {
            "metrics": {"accuracy": acc, "precision": prec, "recall": rec, "f1_score": f1, "roc_auc": auc},
            "confusion_matrix": cm.tolist(),
            "test_size": int(len(y_true)),
        },
    }
    with open(HISTORY_PATH, "w") as f:
        json.dump(out, f, indent=2)
    with open(CLASS_INDICES_PATH, "w") as f:
        json.dump({"healthy": 0, "parkinson": 1}, f)

    print(f"\nHistory → {HISTORY_PATH}")
    print("Specialists saved to backend/model/parkinsons_{spiral,wave}.h5")


if __name__ == "__main__":
    main()
