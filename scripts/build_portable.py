"""Build a self-contained, double-click Windows copy of SLEEVE AI.

Result: <out>/SLEEVE-AI/  (+ SLEEVE-AI-portable.zip)
  Start SLEEVE AI.bat      <- the only thing the user clicks
  launcher.py
  runtime/python/          <- official Python 3.13 embeddable build + runtime packages (CPU only)
  backend/app, backend/models/sleeve_classifier.onnx, backend/.env (local model, NO API key)
  frontend/dist            <- prebuilt website, served by the backend (no Node.js needed)

Usage (from SLEEVE-AI/, with the frontend already built):
  python scripts\\build_portable.py --embed D:\\projects\\resume\\SLEEVE-AI-build\\python-embed.zip --out D:\\projects\\resume\\SLEEVE-AI-build
Must be run with Python 3.13 (same version as the embeddable build) so wheels match.
"""
import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_REQS = [
    "fastapi==0.165.0", "uvicorn==0.55.0", "python-multipart==0.0.34", "pydantic==2.14.4",
    "pydantic-settings==2.16.3", "httpx==0.29.0", "pillow==13.0.0", "numpy==2.5.5", "onnxruntime==1.32.0",
]
ENV = """# SLEEVE AI portable configuration
# The local model runs on the CPU - no GPU and no internet needed.
INFERENCE_PROVIDER=local
LOCAL_MODEL_THREADS=4

# Optional: to use the hosted Roboflow model instead, set INFERENCE_PROVIDER=roboflow
# and paste your own private API key below.
ROBOFLOW_API_KEY=
ROBOFLOW_WORKSPACE=   # the Roboflow workspace slug that owns the project
ROBOFLOW_PROJECT=ai-driven-sleeve-identification
ROBOFLOW_MODEL_VERSION=3
ROBOFLOW_API_URL=https://classify.roboflow.com
"""
README = """SLEEVE AI — garment sleeve classifier (cap / dolman / kimono)
=================================================================

HOW TO START
  1. Extract the zip (right-click > Extract All).  Do not run it from inside the zip.
  2. Open the extracted folder and double-click:   Start SLEEVE AI.bat
  3. Your browser opens SLEEVE AI automatically. Keep the black window open while you use it;
     close that window to stop the app.

  If Windows shows "Windows protected your PC", click "More info" > "Run anyway".
  (It appears because the .bat file came from another computer.)

REQUIREMENTS
  Windows 10/11, 64-bit. No GPU, no Python, no Node.js and no internet needed —
  everything is included. About 1 GB of free disk space.

USING IT
  Analyze image -> drop a garment photo (JPG/PNG/WEBP, up to 10 MB) -> Analyze.
  History, Model and Settings pages are in the left sidebar.
  Your analysed images and history are stored in backend\\data on this computer only.

TROUBLESHOOTING
  * Nothing opens: look at the black window for an error, or open http://127.0.0.1:5000 yourself.
  * "port in use": SLEEVE AI picks the next free port (5000-5010); the window shows the address.
  * Slow predictions on older PCs: 1-3 seconds per image is normal on a CPU.

Model: DINOv2-base features + logistic-regression head, trained on a Roboflow dataset plus
licensed Fashionpedia images (CC BY / BY-SA / public domain). See docs\\ for details.
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embed", required=True, help="python-3.13.x-embed-amd64.zip")
    ap.add_argument("--out", required=True)
    ap.add_argument("--from-venv", action="store_true",
                    help="copy packages from backend/.venv instead of downloading them")
    args = ap.parse_args()
    if sys.version_info[:2] != (3, 13):
        sys.exit("Run this with Python 3.13 so the bundled packages match the embeddable runtime.")

    out_root = Path(args.out)
    app_dir = out_root / "SLEEVE-AI"
    if app_dir.exists():
        shutil.rmtree(app_dir)
    py_dir = app_dir / "runtime" / "python"
    py_dir.mkdir(parents=True)

    print("1/5 extracting embeddable Python")
    with zipfile.ZipFile(args.embed) as z:
        z.extractall(py_dir)
    pth = next(py_dir.glob("python3*._pth"))
    lines = [l for l in pth.read_text().splitlines() if l.strip() and not l.startswith("#")]
    pth.write_text("\n".join(lines + ["Lib\\site-packages", "import site"]) + "\n")

    site = py_dir / "Lib" / "site-packages"
    venv_site = ROOT / "backend" / ".venv" / "Lib" / "site-packages"
    if args.from_venv and venv_site.is_dir():
        # Offline/fast path: reuse the backend venv's already-installed packages (same Python 3.13 ABI),
        # minus dev/test-only tools.
        print("2/5 copying runtime packages from backend/.venv (CPU only)")
        skip = ("pip", "pytest", "_pytest", "pluggy", "iniconfig", "onnx", "protobuf", "google",
                "ml_dtypes", "py.py", "_virtualenv", "distutils-precedence.pth", "__pycache__")
        site.mkdir(parents=True)
        for item in venv_site.iterdir():
            base = item.name.split("-")[0].lower()
            if item.name.lower() in skip or base in skip or (base == "onnx" and "runtime" not in item.name.lower()):
                continue
            (shutil.copytree if item.is_dir() else shutil.copy2)(item, site / item.name)
    else:
        print("2/5 installing runtime packages (CPU only)")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--no-cache-dir", "--quiet",
                               "--only-binary=:all:", "--target", str(site), *RUNTIME_REQS])

    print("3/5 copying app")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "backend" / "app", app_dir / "backend" / "app", ignore=ignore)
    models = app_dir / "backend" / "models"
    models.mkdir(parents=True)
    for f in ["sleeve_classifier.onnx", "sleeve_classifier.json"]:
        src = ROOT / "backend" / "models" / f
        if not src.is_file():
            sys.exit(f"missing {src} — train the model first (training/train.py)")
        shutil.copy2(src, models / f)
    (app_dir / "backend" / ".env").write_text(ENV, encoding="utf-8")
    (app_dir / "backend" / ".env.example").write_text(ENV, encoding="utf-8")
    dist = ROOT / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        sys.exit("frontend/dist missing — run `npm run build` in frontend/ first")
    shutil.copytree(dist, app_dir / "frontend" / "dist")
    shutil.copytree(ROOT / "docs", app_dir / "docs")
    for f in ["launcher.py", "Start SLEEVE AI.bat", "README.md"]:
        shutil.copy2(ROOT / f, app_dir / f)
    (app_dir / "READ ME FIRST.txt").write_text(README, encoding="utf-8-sig")

    print("4/5 smoke test with the bundled runtime")
    subprocess.check_call([str(py_dir / "python.exe"), "-c",
                           "import sys; sys.path.insert(0, r'%s'); "
                           "import onnxruntime, fastapi, uvicorn, PIL, numpy; from app.main import create_app; "
                           "print('  imports ok, providers:', onnxruntime.get_available_providers())"
                           % (app_dir / "backend")], cwd=app_dir / "backend")

    shutil.rmtree(app_dir / "backend" / "data", ignore_errors=True)  # created by the smoke test; start clean
    print("5/5 zipping")
    zip_path = out_root / "SLEEVE-AI-portable.zip"
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(app_dir.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(out_root))
    size = sum(p.stat().st_size for p in app_dir.rglob("*") if p.is_file())
    print(f"done: {app_dir}  ({size / 1e6:.0f} MB)\n      {zip_path}  ({zip_path.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
