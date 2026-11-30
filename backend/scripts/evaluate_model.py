"""Evaluate a Roboflow model version on labelled folders (<root>/<class>/*.jpg).

Usage (from backend/):
    .venv\\Scripts\\python scripts\\evaluate_model.py --version 3 data\\dataset-v3\\test data\\dataset-v3\\valid
Uses the same RoboflowClient as the app (real hosted inference, key from backend/.env).
"""
import argparse
import collections
import io
import sys
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import Settings  # noqa: E402
from app.services.roboflow import RoboflowClient  # noqa: E402

EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def to_jpeg(path: Path) -> bytes:
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("roots", nargs="+")
    args = ap.parse_args()

    settings = Settings()
    settings.roboflow_model_version = args.version
    rf = RoboflowClient(settings)

    for root in map(Path, args.roots):
        total = correct = 0
        confs, per_class = [], collections.defaultdict(lambda: [0, 0])
        confusion = collections.Counter()
        for img in sorted(p for p in root.rglob("*") if p.suffix.lower() in EXTS):
            truth = img.parent.name
            res = rf.classify(to_jpeg(img))
            pred = res.top_class
            total += 1
            correct += pred == truth
            per_class[truth][0] += pred == truth
            per_class[truth][1] += 1
            confs.append(res.confidence or 0)
            confusion[(truth, pred)] += 1
        if not total:
            print(f"{root}: no images")
            continue
        print(f"\n== v{args.version} on {root}  ({total} images)")
        print(f"accuracy {correct}/{total} = {correct / total:.1%} | mean top confidence {sum(confs) / len(confs):.1%}")
        for cls, (ok, n) in sorted(per_class.items()):
            print(f"  {cls:8s} {ok}/{n}")
        print("  confusion (truth -> pred):", dict(confusion))


if __name__ == "__main__":
    main()
