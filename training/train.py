"""Train the SLEEVE AI sleeve classifier (cap / dolman / kimono).

Frozen pretrained backbone + class-balanced logistic-regression head, exported to ONNX.

Data layout: every split dir is <root>/<class>/*.jpg
  train : backend/data/dataset-v3/train + training/data/fashionpedia/train
  val   : backend/data/dataset-v3/valid           (model/backbone selection)
  test  : backend/data/dataset-v3/test, training/data/fashionpedia/eval   (reported once)

Usage (from SLEEVE-AI/):
  training\\.venv\\Scripts\\python training\\train.py
"""
import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("HF_HOME", str(ROOT / "training" / ".hf_cache"))  # keep model cache off C:

import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import confusion_matrix  # noqa: E402
from transformers import AutoModel, CLIPVisionModelWithProjection  # noqa: E402

CLASSES = ["cap", "dolman", "kimono"]
SIZE = 224
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
BACKBONES = {
    "dinov2-small": ("facebook/dinov2-small", [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    "dinov2-base": ("facebook/dinov2-base", [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    "clip-b16": ("openai/clip-vit-base-patch16", [0.4815, 0.4578, 0.4082], [0.2686, 0.2613, 0.2758]),
}
SPLITS = {
    "train": [ROOT / "backend/data/dataset-v3/train", ROOT / "training/data/fashionpedia/train"],
    "val": [ROOT / "backend/data/dataset-v3/valid"],
    "test_user": [ROOT / "backend/data/dataset-v3/test"],
    "test_fashionpedia": [ROOT / "training/data/fashionpedia/eval"],
}


def list_images(roots):
    items = []
    for root in roots:
        for cls in CLASSES:
            d = root / cls
            if d.is_dir():
                items += [(p, CLASSES.index(cls)) for p in sorted(d.iterdir()) if p.suffix.lower() in EXTS]
    return items


def load(path: Path) -> Image.Image:
    with Image.open(path) as img:
        # same preprocessing as inference: orient, RGB, stretch to 224x224
        return ImageOps.exif_transpose(img).convert("RGB").resize((SIZE, SIZE), Image.BICUBIC)


class Backbone(torch.nn.Module):
    """Pixel tensor (N,3,224,224) in [0,1] -> L2-normalised embedding."""

    def __init__(self, key):
        super().__init__()
        name, mean, std = BACKBONES[key]
        self.is_clip = key.startswith("clip")
        self.model = (CLIPVisionModelWithProjection if self.is_clip else AutoModel).from_pretrained(
            name, use_safetensors=True)
        self.register_buffer("mean", torch.tensor(mean).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(std).view(1, 3, 1, 1))

    def forward(self, x):
        x = (x - self.mean) / self.std
        if self.is_clip:
            f = self.model(pixel_values=x).image_embeds
        else:
            h = self.model(pixel_values=x).last_hidden_state
            f = torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=1)  # CLS + mean patch token
        return torch.nn.functional.normalize(f, dim=1)


class Classifier(torch.nn.Module):
    def __init__(self, backbone, W, b):
        super().__init__()
        self.backbone = backbone
        self.head = torch.nn.Linear(W.shape[1], W.shape[0])
        self.head.weight.data = torch.tensor(W, dtype=torch.float32)
        self.head.bias.data = torch.tensor(b, dtype=torch.float32)

    def forward(self, x):
        return torch.softmax(self.head(self.backbone(x)), dim=1)


def to_tensor(imgs):
    arr = np.stack([np.asarray(i, dtype=np.float32) / 255.0 for i in imgs]).transpose(0, 3, 1, 2)
    return torch.from_numpy(arr)


@torch.no_grad()
def embed(backbone, items, device, flip=False, bs=32):
    feats = []
    for i in range(0, len(items), bs):
        imgs = [load(p) for p, _ in items[i:i + bs]]
        if flip:
            imgs = [ImageOps.mirror(im) for im in imgs]
        feats.append(backbone(to_tensor(imgs).to(device)).float().cpu().numpy())
    return np.concatenate(feats) if feats else np.zeros((0, 1))


def evaluate(clf, X, y):
    if len(y) == 0:
        return None
    p = clf.predict_proba(X)
    pred = p.argmax(1)
    per = {c: f"{int(((pred == i) & (y == i)).sum())}/{int((y == i).sum())}" for i, c in enumerate(CLASSES) if (y == i).any()}
    recalls = [float((pred[y == i] == i).mean()) for i in range(len(CLASSES)) if (y == i).any()]
    return {"n": int(len(y)), "accuracy": float((pred == y).mean()), "balanced_accuracy": float(np.mean(recalls)),
            "mean_top_conf": float(p.max(1).mean()),
            "per_class": per, "confusion": confusion_matrix(y, pred, labels=[0, 1, 2]).tolist()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backbones", nargs="+", default=list(BACKBONES))
    ap.add_argument("--out", default=str(ROOT / "backend" / "models"))
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    data = {k: list_images(v) for k, v in SPLITS.items()}
    print("device:", device, "| counts:", {k: {c: sum(1 for _, y in v if y == i) for i, c in enumerate(CLASSES)} for k, v in data.items()})

    results = {}
    for key in args.backbones:
        t = time.time()
        bb = Backbone(key).to(device).eval()
        X = {k: embed(bb, v, device) for k, v in data.items()}
        X_train = np.concatenate([X["train"], embed(bb, data["train"], device, flip=True)])
        y = {k: np.array([c for _, c in v]) for k, v in data.items()}
        y_train = np.concatenate([y["train"], y["train"]])
        best = None
        for C in [0.3, 1, 3, 10, 30]:
            clf = LogisticRegression(C=C, max_iter=5000, class_weight="balanced").fit(X_train, y_train)
            val = evaluate(clf, X["val"], y["val"])
            score = (val["balanced_accuracy"], val["mean_top_conf"])
            if best is None or score > best[0]:
                best = (score, C, clf)
        _, C, clf = best
        res = {"C": C, **{k: evaluate(clf, X[k], y[k]) for k in ["val", "test_user", "test_fashionpedia"]},
               "seconds": round(time.time() - t, 1)}
        results[key] = (res, clf, bb)
        print(f"\n== {key} (C={C})")
        for k in ["val", "test_user", "test_fashionpedia"]:
            r = res[k]
            if r:
                print(f"  {k:18s} acc {r['accuracy']:.1%}  bal-acc {r['balanced_accuracy']:.1%}  "
                      f"conf {r['mean_top_conf']:.1%}  {r['per_class']}")

    # choose by validation only (accuracy, then confidence) — tests are not used for selection
    key = max(results, key=lambda k: (results[k][0]["val"]["balanced_accuracy"], results[k][0]["val"]["mean_top_conf"]))
    res, clf, bb = results[key]
    print(f"\nselected backbone: {key}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model = Classifier(bb.cpu().float(), clf.coef_, clf.intercept_).eval()
    dummy = torch.rand(1, 3, SIZE, SIZE)
    onnx_path = out / "sleeve_classifier.onnx"
    torch.onnx.export(model, dummy, onnx_path, input_names=["pixels"], output_names=["probs"],
                      dynamic_axes={"pixels": {0: "n"}, "probs": {0: "n"}}, opset_version=17, dynamo=False)
    meta = {
        "classes": CLASSES, "input_size": SIZE, "input": "RGB float32 NCHW in [0,1], stretched to 224x224",
        "backbone": BACKBONES[key][0], "head": "logistic regression (class-balanced)",
        "model_id": f"sleeve-ai-local/{key}-logreg", "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "train_counts": {c: int(sum(1 for _, yy in data["train"] if yy == i)) for i, c in enumerate(CLASSES)},
        "metrics": {k: res[k] for k in ["val", "test_user", "test_fashionpedia"]},
        "all_backbones": {k: {s: v[0][s] for s in ["val", "test_user", "test_fashionpedia"]} for k, v in results.items()},
        "data_sources": ["Roboflow project ai-driven-sleeve-identification v3 (train split)",
                         "Fashionpedia train2020 garment crops (CC BY / BY-SA / PD / Unsplash / Pexels licences only)"],
    }
    (out / "sleeve_classifier.json").write_text(json.dumps(meta, indent=1))

    # parity check: ONNX vs sklearn on validation images
    import onnxruntime as ort
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    imgs = to_tensor([load(p) for p, _ in data["val"]]).numpy()
    onnx_p = sess.run(None, {"pixels": imgs})[0]
    print("onnx parity (max abs diff vs torch):",
          float(np.abs(onnx_p - model(torch.from_numpy(imgs)).detach().numpy()).max()))
    print("saved", onnx_path, f"{onnx_path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
