"""Generate standalone PNG figures for the LaTeX report."""
from __future__ import annotations

import json
import os
import re
import sys

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from PIL import Image
from sklearn.metrics import (
    auc as auc_fn,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    roc_curve,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from config import IMG_SIZE, SPIRAL_MODEL_PATH, WAVE_MODEL_PATH

DATASET_DIR = os.path.join(ROOT, "augmented_hw_dataset")
HISTORY_PATH = os.path.join(ROOT, "backend", "model", "training_history_per_type.json")
LOG_PATH = os.path.join(ROOT, "logs", "train_per_type.log")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

CLASSES = ("healthy", "parkinson")
sns.set_theme(style="whitegrid", context="paper", font_scale=1.15)
plt.rcParams["axes.titleweight"] = "bold"
plt.rcParams["axes.titlesize"] = 12
plt.rcParams["savefig.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"


def save(name, fig):
    path = os.path.join(OUT, name)
    fig.savefig(path)
    plt.close(fig)
    print(" wrote", path)


# ----------------------------------------------------------- training log parse
def parse_log():
    text = open(LOG_PATH).read()
    parts = re.split(r"TRAINING SPECIALIST:\s*(\w+)", text)
    blocks = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
    epoch_re = re.compile(
        r"accuracy:\s*([\d.]+)\s*-\s*loss:\s*([\d.]+)\s*"
        r"-\s*val_accuracy:\s*([\d.]+)\s*-\s*val_loss:\s*([\d.]+)"
    )
    out = {}
    for drawing, body in blocks.items():
        phase_parts = re.split(r"PHASE\s+(\d):", body)
        phases = {}
        for i in range(1, len(phase_parts), 2):
            pid = int(phase_parts[i])
            rows = epoch_re.findall(phase_parts[i + 1])
            phases[pid] = {
                "acc": [float(r[0]) for r in rows],
                "loss": [float(r[1]) for r in rows],
                "vacc": [float(r[2]) for r in rows],
                "vloss": [float(r[3]) for r in rows],
            }
        out[drawing] = phases
    return out


# ----------------------------------------------------------- figures
def fig_dataset_distribution():
    rows = []
    for drawing in ("spiral", "wave"):
        for split in ("training", "validation", "testing"):
            for cls in CLASSES:
                d = os.path.join(DATASET_DIR, drawing, split, cls)
                n = sum(1 for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg")))
                rows.append((drawing, split, cls, n))
    fig, ax = plt.subplots(figsize=(7.2, 4))
    width = 0.18
    splits = ("training", "validation", "testing")
    x = np.arange(len(splits))
    palette = {"healthy": "#10b981", "parkinson": "#ef4444"}
    offsets = {"spiral": -1, "wave": 1}
    hatches = {"spiral": "", "wave": "//"}
    for cls in CLASSES:
        for drawing in ("spiral", "wave"):
            ys = [next(r[3] for r in rows if r[0] == drawing and r[1] == s and r[2] == cls) for s in splits]
            offset = (offsets[drawing] + (0.5 if cls == "parkinson" else -0.5)) * width
            ax.bar(x + offset, ys, width=width, label=f"{drawing} / {cls}",
                   color=palette[cls], hatch=hatches[drawing],
                   edgecolor="black", linewidth=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels([s.capitalize() for s in splits])
    ax.set_ylabel("Number of images")
    ax.set_title("Dataset distribution — augmented_hw_dataset")
    ax.legend(fontsize=8, ncols=2)
    save("dataset_distribution.png", fig)


def fig_sample_images():
    fig, axes = plt.subplots(4, 4, figsize=(8.2, 8.8))
    titles = [
        ("spiral", "healthy", "Spiral / Healthy"),
        ("spiral", "parkinson", "Spiral / Parkinson"),
        ("wave", "healthy", "Wave / Healthy"),
        ("wave", "parkinson", "Wave / Parkinson"),
    ]
    rng = np.random.default_rng(7)
    for row, (drawing, cls, title) in enumerate(titles):
        d = os.path.join(DATASET_DIR, drawing, "testing", cls)
        files = sorted(f for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg")))
        choices = rng.choice(files, size=4, replace=False)
        for col, fname in enumerate(choices):
            img = Image.open(os.path.join(d, fname)).convert("RGB")
            ax = axes[row, col]
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_edgecolor("#94a3b8")
        axes[row, 0].set_ylabel(title, fontsize=11, fontweight="bold", color="#1e3a8a", labelpad=8)
    fig.suptitle("Sample test-set images per class and drawing type", fontweight="bold")
    fig.subplots_adjust(left=0.10, right=0.98, top=0.95, bottom=0.02, wspace=0.08, hspace=0.10)
    save("sample_images.png", fig)


def fig_training_curves(history, drawing):
    p1, p2 = history[drawing][1], history[drawing][2]
    n1, n2 = len(p1["loss"]), len(p2["loss"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    e1 = np.arange(1, n1 + 1)
    e2 = np.arange(n1 + 1, n1 + n2 + 1)
    ax = axes[0]
    ax.plot(e1, p1["acc"], "-o", label="train (P1)", color="#3b82f6", markersize=3)
    ax.plot(e1, p1["vacc"], "-o", label="val (P1)", color="#10b981", markersize=3)
    ax.plot(e2, p2["acc"], "-o", label="train (P2)", color="#1d4ed8", markersize=3)
    ax.plot(e2, p2["vacc"], "-o", label="val (P2)", color="#047857", markersize=3)
    ax.axvline(n1 + 0.5, color="grey", linestyle=":", alpha=0.6)
    ax.set_xlabel("Epoch"); ax.set_ylabel("Accuracy")
    ax.set_title(f"{drawing.capitalize()} specialist — Accuracy")
    ax.set_ylim(0.4, 1.0); ax.legend(loc="lower right", fontsize=8)

    ax = axes[1]
    ax.plot(e1, p1["loss"], "-o", label="train (P1)", color="#3b82f6", markersize=3)
    ax.plot(e1, p1["vloss"], "-o", label="val (P1)", color="#10b981", markersize=3)
    ax.plot(e2, p2["loss"], "-o", label="train (P2)", color="#1d4ed8", markersize=3)
    ax.plot(e2, p2["vloss"], "-o", label="val (P2)", color="#047857", markersize=3)
    ax.axvline(n1 + 0.5, color="grey", linestyle=":", alpha=0.6)
    ax.set_xlabel("Epoch"); ax.set_ylabel("Binary cross-entropy loss")
    ax.set_title(f"{drawing.capitalize()} specialist — Loss")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    save(f"training_curves_{drawing}.png", fig)


def fig_confusion(cm, title, name):
    fig, ax = plt.subplots(figsize=(4.0, 3.6))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False,
                xticklabels=CLASSES, yticklabels=CLASSES, ax=ax,
                annot_kws={"size": 16, "weight": "bold"})
    ax.set_xlabel("Predicted"); ax.set_ylabel("True")
    ax.set_title(title)
    save(name, fig)


def fig_roc(eval_data):
    fig, ax = plt.subplots(figsize=(5.4, 4.6))
    for drawing, color in (("spiral", "#7c3aed"), ("wave", "#06b6d4")):
        y_true = np.array(eval_data[drawing]["y_true"])
        y_prob = np.array(eval_data[drawing]["y_prob"])
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        ax.plot(fpr, tpr, label=f"{drawing} (AUC = {auc_fn(fpr, tpr):.3f})",
                color=color, linewidth=2)
    y_true = np.array(eval_data["spiral"]["y_true"] + eval_data["wave"]["y_true"])
    y_prob = np.array(eval_data["spiral"]["y_prob"] + eval_data["wave"]["y_prob"])
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    ax.plot(fpr, tpr, label=f"combined (AUC = {auc_fn(fpr, tpr):.3f})",
            color="#dc2626", linewidth=2, linestyle="--")
    ax.plot([0, 1], [0, 1], color="grey", linestyle=":", linewidth=1)
    ax.set_xlabel("False Positive Rate"); ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC curves on held-out test set")
    ax.legend(loc="lower right", fontsize=9)
    save("roc_curves.png", fig)


def fig_metrics_bar(history_json):
    metrics = ["accuracy", "precision", "recall", "f1_score", "roc_auc"]
    labels = ["Accuracy", "Precision", "Recall", "F1-score", "ROC-AUC"]
    spiral = [history_json["per_type"]["spiral"]["metrics"][m] for m in metrics]
    wave = [history_json["per_type"]["wave"]["metrics"][m] for m in metrics]
    combined = [history_json["combined_test"]["metrics"][m] for m in metrics]
    x = np.arange(len(metrics))
    w = 0.27
    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    ax.bar(x - w, spiral, width=w, label="Spiral specialist", color="#7c3aed")
    ax.bar(x,     wave,   width=w, label="Wave specialist",   color="#06b6d4")
    ax.bar(x + w, combined, width=w, label="Combined pool",   color="#dc2626")
    for i, vals in enumerate(zip(spiral, wave, combined)):
        for j, v in enumerate(vals):
            ax.text(i + (j - 1) * w, v + 0.01, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Test-set metrics — per specialist and pooled (300 images)")
    ax.legend(loc="lower right", fontsize=9)
    save("metrics_bar.png", fig)


def fig_per_class_metrics(eval_data):
    """Per-class precision/recall/F1 bar chart for both specialists."""
    rows = []
    for drawing in ("spiral", "wave"):
        y = np.array(eval_data[drawing]["y_true"])
        p = (np.array(eval_data[drawing]["y_prob"]) > 0.5).astype(int)
        pr, rc, f1, _ = precision_recall_fscore_support(y, p, labels=[0, 1])
        for cls_idx, cls_name in enumerate(CLASSES):
            rows.append((drawing, cls_name, pr[cls_idx], rc[cls_idx], f1[cls_idx]))

    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    metric_names = ["Precision", "Recall", "F1"]
    labels = [f"{d}/{c}" for d in ("spiral", "wave") for c in CLASSES]
    x = np.arange(len(labels))
    width = 0.26
    colors = {"Precision": "#7c3aed", "Recall": "#06b6d4", "F1": "#dc2626"}
    for i, m in enumerate(metric_names):
        vals = [r[2 + i] for r in rows]
        ax.bar(x + (i - 1) * width, vals, width=width, label=m, color=colors[m])
        for xi, v in zip(x, vals):
            ax.text(xi + (i - 1) * width, v + 0.01, f"{v:.2f}",
                    ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Per-class precision / recall / F1 on the test set")
    ax.legend(loc="lower right", fontsize=9)
    save("per_class_metrics.png", fig)

    return rows  # for tex-table consumer


def fig_confidence_distribution(eval_data):
    """Histogram of model confidence on correct vs incorrect predictions."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, drawing in zip(axes, ("spiral", "wave")):
        y = np.array(eval_data[drawing]["y_true"])
        prob = np.array(eval_data[drawing]["y_prob"])
        pred = (prob > 0.5).astype(int)
        # Map confidence to "confidence-in-predicted-class"
        conf = np.where(pred == 1, prob, 1 - prob)
        correct = conf[pred == y]
        wrong = conf[pred != y]
        bins = np.linspace(0.5, 1.0, 21)
        ax.hist(correct, bins=bins, color="#10b981", alpha=0.85, label=f"correct (n={len(correct)})", edgecolor="black", linewidth=0.4)
        ax.hist(wrong, bins=bins, color="#ef4444", alpha=0.85, label=f"wrong   (n={len(wrong)})", edgecolor="black", linewidth=0.4)
        ax.set_xlabel("Confidence in predicted class")
        ax.set_title(f"{drawing.capitalize()} specialist")
        ax.legend(loc="upper center", fontsize=8)
        ax.set_xlim(0.5, 1.0)
    axes[0].set_ylabel("Number of test images")
    fig.suptitle("Confidence distribution — correct vs.\\ incorrect predictions",
                 fontsize=11, fontweight="bold")
    fig.tight_layout()
    save("confidence_distribution.png", fig)


def fig_comparison_old_vs_new(history_json):
    old = {"accuracy": 0.774, "precision": 0.722, "recall": 0.867, "f1_score": 0.788}
    new = history_json["combined_test"]["metrics"]
    labels = ["Accuracy", "Precision", "Recall", "F1-score"]
    keys = ["accuracy", "precision", "recall", "f1_score"]
    x = np.arange(len(labels))
    w = 0.35
    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    ax.bar(x - w/2, [old[k] for k in keys], width=w, label="Original CNN (Pradnya et al.)", color="#94a3b8")
    ax.bar(x + w/2, [new[k] for k in keys], width=w, label="This work (specialists + TTA)", color="#1d4ed8")
    for i, k in enumerate(keys):
        ax.text(i - w/2, old[k] + 0.01, f"{old[k]:.2f}", ha="center", fontsize=8)
        ax.text(i + w/2, new[k] + 0.01, f"{new[k]:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Comparison with prior baseline (Pradnya et al. simple CNN)")
    ax.legend(loc="lower right", fontsize=9)
    save("comparison_old_vs_new.png", fig)


def fig_architecture_diagram():
    blocks = [
        ("Input\n224×224×3 RGB",            "#e0f2fe"),
        ("EfficientNetB0 backbone\n(ImageNet, ~5.3M params)", "#bae6fd"),
        ("GlobalAveragePooling2D",          "#7dd3fc"),
        ("BatchNormalization + Dropout(0.4)", "#38bdf8"),
        ("Dense(256, ReLU)",                 "#0ea5e9"),
        ("BatchNormalization + Dropout(0.4)", "#0284c7"),
        ("Dense(1, Sigmoid)\n→ P(parkinson)", "#0369a1"),
    ]
    fig, ax = plt.subplots(figsize=(5.6, 7.0))
    ax.set_xlim(0, 10); ax.set_ylim(0, len(blocks) * 1.4 + 0.3)
    ax.axis("off")
    for i, (label, color) in enumerate(blocks):
        y = (len(blocks) - 1 - i) * 1.4 + 0.4
        rect = plt.Rectangle((1, y), 8, 1.0, facecolor=color,
                             edgecolor="#0c4a6e", linewidth=1.2)
        ax.add_patch(rect)
        txt_color = "white" if i >= 4 else "#0c4a6e"
        ax.text(5, y + 0.5, label, ha="center", va="center",
                fontsize=10, fontweight="bold", color=txt_color)
        if i < len(blocks) - 1:
            ax.annotate("", xy=(5, y - 0.05), xytext=(5, y + 0.05 - 0.4),
                        arrowprops=dict(arrowstyle="->", color="#0c4a6e", lw=1.4))
    ax.set_title("EfficientNetB0 specialist architecture", fontweight="bold")
    save("architecture.png", fig)


def fig_pipeline_diagram():
    nodes = [
        ("Upload / Canvas\n(spiral or wave)",       (0.5, 5), "#fde68a"),
        ("Preprocess\n(resize 224, RGB,\nEfficientNet)",  (2.5, 5), "#fcd34d"),
        ("Route by drawing_type", (4.5, 5), "#fbbf24"),
        ("Spiral specialist", (6.5, 6.5), "#a5b4fc"),
        ("Wave specialist",   (6.5, 3.5), "#a5b4fc"),
        ("4-view TTA\n(raw + h-flip + v-flip + hv-flip)", (8.5, 5), "#c4b5fd"),
        ("Confidence +\nGrad-CAM heatmap", (10.5, 5), "#7c3aed"),
    ]
    edges = [
        (0, 1), (1, 2), (2, 3), (2, 4),
        (3, 5), (4, 5), (5, 6),
    ]
    fig, ax = plt.subplots(figsize=(12.5, 4.2))
    ax.set_xlim(-0.5, 12); ax.set_ylim(2, 8); ax.axis("off")
    for label, (x, y), col in nodes:
        rect = plt.Rectangle((x - 0.9, y - 0.7), 1.8, 1.4, facecolor=col,
                             edgecolor="#1e293b", linewidth=1.2, alpha=0.95)
        ax.add_patch(rect)
        c = "white" if col == "#7c3aed" else "#0f172a"
        ax.text(x, y, label, ha="center", va="center", fontsize=9, fontweight="bold", color=c)
    for s, t in edges:
        x0, y0 = nodes[s][1]; x1, y1 = nodes[t][1]
        ax.annotate("", xy=(x1 - 0.95, y1), xytext=(x0 + 0.95, y0),
                    arrowprops=dict(arrowstyle="->", color="#1e293b", lw=1.4))
    ax.set_title("Inference pipeline", fontweight="bold", fontsize=12)
    save("pipeline.png", fig)


def fig_tta_diagram():
    sample_path = None
    for f in sorted(os.listdir(os.path.join(DATASET_DIR, "spiral", "testing", "parkinson"))):
        sample_path = os.path.join(DATASET_DIR, "spiral", "testing", "parkinson", f)
        break
    img = np.array(Image.open(sample_path).convert("RGB").resize((IMG_SIZE, IMG_SIZE)))
    views = [
        (img,                  "raw"),
        (img[:, ::-1, :],      "horizontal flip"),
        (img[::-1, :, :],      "vertical flip"),
        (img[::-1, ::-1, :],   "h + v flip"),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(9, 2.6))
    for ax, (v, name) in zip(axes, views):
        ax.imshow(v)
        ax.set_title(name, fontsize=10)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#94a3b8")
    fig.suptitle("4-view test-time augmentation — predictions are averaged across all four views",
                 fontsize=11, fontweight="bold")
    fig.tight_layout()
    save("tta_views.png", fig)


# --------------------------------------------------- TF re-eval for ROC
def reevaluate():
    import tensorflow as tf
    from tensorflow.keras.applications.efficientnet import preprocess_input

    def load_split(drawing):
        xs, ys = [], []
        for label, cls in enumerate(CLASSES):
            d = os.path.join(DATASET_DIR, drawing, "testing", cls)
            for f in sorted(os.listdir(d)):
                if not f.lower().endswith((".png", ".jpg", ".jpeg")):
                    continue
                img = Image.open(os.path.join(d, f)).convert("RGB").resize((IMG_SIZE, IMG_SIZE))
                xs.append(np.asarray(img, dtype=np.float32))
                ys.append(label)
        return np.stack(xs), np.array(ys, dtype=np.int32)

    def tta(model, X):
        views = [X, X[:, :, ::-1, :], X[:, ::-1, :, :], X[:, ::-1, ::-1, :]]
        return np.mean([model.predict(preprocess_input(v.copy()), verbose=0).flatten() for v in views], axis=0)

    out = {}
    for drawing, p in (("spiral", SPIRAL_MODEL_PATH), ("wave", WAVE_MODEL_PATH)):
        print(f"  evaluating {drawing}...")
        m = tf.keras.models.load_model(p)
        X, y = load_split(drawing)
        prob = tta(m, X)
        out[drawing] = {"y_true": y.tolist(), "y_prob": prob.tolist()}
    return out


def main():
    print("1/4 dataset & samples")
    fig_dataset_distribution()
    fig_sample_images()
    print("2/4 architecture & pipeline & TTA diagrams")
    fig_architecture_diagram()
    fig_pipeline_diagram()
    fig_tta_diagram()
    print("3/4 training curves from log")
    hist_log = parse_log()
    for d in ("spiral", "wave"):
        fig_training_curves(hist_log, d)
    print("4/4 results: CMs, ROC, metric bars, comparison")
    history_json = json.load(open(HISTORY_PATH))
    cm_s = np.array(history_json["per_type"]["spiral"]["confusion_matrix"])
    cm_w = np.array(history_json["per_type"]["wave"]["confusion_matrix"])
    cm_c = np.array(history_json["combined_test"]["confusion_matrix"])
    fig_confusion(cm_s, "Spiral specialist", "cm_spiral.png")
    fig_confusion(cm_w, "Wave specialist",   "cm_wave.png")
    fig_confusion(cm_c, "Combined (300 imgs)", "cm_combined.png")
    eval_data = reevaluate()
    fig_roc(eval_data)
    fig_metrics_bar(history_json)
    fig_comparison_old_vs_new(history_json)
    per_class_rows = fig_per_class_metrics(eval_data)
    fig_confidence_distribution(eval_data)
    # Save the per-class rows so the report can embed them
    with open(os.path.join(OUT, "per_class_metrics.json"), "w") as f:
        json.dump([
            {"drawing": r[0], "class": r[1],
             "precision": float(r[2]),
             "recall":    float(r[3]),
             "f1":        float(r[4])}
            for r in per_class_rows
        ], f, indent=2)
    print(" wrote", os.path.join(OUT, "per_class_metrics.json"))
    print("done.")


if __name__ == "__main__":
    main()
