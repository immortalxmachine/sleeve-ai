# Training the local sleeve classifier

The app can serve either the hosted Roboflow model or this **local ONNX model**
(`INFERENCE_PROVIDER=local|roboflow` in `backend/.env`).

## Method

1. **Data**
   - The Roboflow project's own export (`backend/data/dataset-v3`, splits train 34 / valid 9 / test 4).
   - Plus **466 garment crops from Fashionpedia train2020** (250 cap, 143 dolman, 73 kimono), selected by
     `build_fashionpedia_subset.py`:
     - Images carrying Fashionpedia's `cap (sleeve)`, `dolman (sleeve), batwing (sleeve)` or `kimono (sleeve)` attribute.
     - Exactly one of our three classes per photo, and no differently-typed sleeve inside the crop.
     - Cropped to the garment that carries the sleeve.
     - **Licences restricted to** CC BY, CC BY-SA, public domain, Unsplash, Pexels, freestocks and Burst
       (NoDerivatives, NonCommercial and "all rights reserved" excluded).
     - Fetched with HTTP range requests, so the 3.2 GB zip is never downloaded in full.
   - Held-out evaluation set: Fashionpedia **val2020** crops (22 cap, 3 dolman) built the same way, never trained on.
2. **Model**
   - Frozen pretrained backbone, features = CLS + mean patch token, L2-normalised.
   - Class-balanced logistic regression head; horizontal-flip copies of the training images.
   - Three backbones compared: DINOv2-small, DINOv2-base and CLIP ViT-B/16.
   - The backbone and regularisation are chosen **only** on the validation split; test sets are reported once.
3. **Export**: backbone + head + softmax go into one ONNX file (`backend/models/sleeve_classifier.onnx`, 347 MB).
   - Input: RGB float32 in [0,1], stretched to 224×224, same as the app.
   - ONNX vs PyTorch max difference: 1.7e-6.

## Results (2026-11-29)

| | Your held-out images (valid 9 + test 4) | Mean top confidence | Fashionpedia val (25) |
|---|---|---|---|
| Roboflow v3 (hosted) | 11/13 | ~37% | 21/25, **dolman 0/3** |
| **Local DINOv2-base (selected)** | **13/13** | **~86–96%** | 21/25, dolman 1/3 |
| Local CLIP ViT-B/16 | 10/13 | ~81% | 23/25, dolman 3/3 |

The evaluation sets are small, especially for dolman and kimono, so treat these numbers as indicative. Kimono remains the
class with the least training data (84 images).

## Reproduce

```powershell
cd SLEEVE-AI
python -m venv training\.venv
training\.venv\Scripts\pip install --no-cache-dir -r training\requirements.txt --extra-index-url https://download.pytorch.org/whl/cu126
# 1. dataset export from Roboflow -> backend\data\dataset-v3 (see docs/TESTING.md)
# 2. Fashionpedia crops (needs instances_attributes_{train,val}2020.json from the official CVDF mirror)
training\.venv\Scripts\python training\build_fashionpedia_subset.py <train.json> https://s3.amazonaws.com/ifashionist-dataset/images/train2020.zip training\data\fashionpedia\train 250
training\.venv\Scripts\python training\build_fashionpedia_subset.py <val.json> https://s3.amazonaws.com/ifashionist-dataset/images/val_test2020.zip training\data\fashionpedia\eval 1000
# 3. train + export (GPU used automatically if available; ~1 min on an RTX 4060 after model download)
training\.venv\Scripts\python training\train.py
```

`training/.venv`, `training/.hf_cache`, `training/data` and the `.onnx` file are gitignored.

**Attribution:** Fashionpedia (Jia et al., ECCV 2020), https://fashionpedia.github.io. Per-image licences are recorded in
`training/data/fashionpedia/*/manifest.json`.
