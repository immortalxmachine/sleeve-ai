"""Select single-label cap/dolman/kimono garment crops from Fashionpedia.

Usage: python build_fashionpedia_subset.py <annotations.json> <zip_url> <out_dir> <max_per_class> [zip_prefix]
Fetches ONLY the selected images from the remote zip via HTTP range requests.
"""
import collections
import io
import json
import random
import sys
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

TARGET = {207: "cap", 213: "dolman", 216: "kimono"}
GARMENTS = {"shirt, blouse", "top, t-shirt, sweatshirt", "sweater", "cardigan", "jacket", "vest",
            "coat", "dress", "jumpsuit", "cape"}


class HttpRangeFile(io.RawIOBase):
    BLOCK = 1 << 20

    def __init__(self, url):
        self.url, self.pos, self.cache = url, 0, {}
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _block(self, i):
        if i not in self.cache:
            start, end = i * self.BLOCK, min(self.size, (i + 1) * self.BLOCK) - 1
            req = urllib.request.Request(self.url, headers={"Range": f"bytes={start}-{end}"})
            for attempt in range(4):
                try:
                    with urllib.request.urlopen(req, timeout=120) as r:
                        self.cache[i] = r.read()
                    break
                except Exception:
                    if attempt == 3:
                        raise
            if len(self.cache) > 64:
                self.cache.pop(next(iter(self.cache)))
        return self.cache[i]

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        out = bytearray()
        while n > 0 and self.pos < self.size:
            i, off = divmod(self.pos, self.BLOCK)
            chunk = self._block(i)[off:off + n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return bytes(out)


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return ix * iy / max(aw * ah, 1)


def union(boxes):
    x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes); y1 = max(b[1] + b[3] for b in boxes)
    return [x0, y0, x1 - x0, y1 - y0]


def main():
    ann_path, zip_url, out_dir, max_per_class = sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4])
    d = json.load(open(ann_path))
    cats = {c["id"]: c["name"] for c in d["categories"]}
    attrs = {a["id"]: a for a in d["attributes"]}
    sleeve_nick = {a["id"] for a in d["attributes"] if "sleeve" in a["name"] and a.get("supercategory") == "nickname"} | {156}
    allowed_names = {"attribution license", "attribution-sharealike license", "public domain dedication",
                     "unsplash", "pexels", "freestocks", "burst"}
    lic_ok = {l["id"] for l in d["licenses"] if l["name"].strip().lower() in allowed_names}
    print("licenses allowed:", [(l["id"], l["name"]) for l in d["licenses"] if l["id"] in lic_ok])
    images = {im["id"]: im for im in d["images"]}
    by_img = collections.defaultdict(list)
    for a in d["annotations"]:
        by_img[a["image_id"]].append(a)

    pools = collections.defaultdict(list)
    for img_id, anns in by_img.items():
        im = images[img_id]
        if im.get("license") not in lic_ok:
            continue
        nick_attrs = {aid for a in anns for aid in a.get("attribute_ids", []) if aid in sleeve_nick}
        targets = nick_attrs & TARGET.keys()
        if len(targets) != 1:
            continue  # zero or several of our classes in one photo -> ambiguous
        tid = targets.pop()
        sleeves = [a["bbox"] for a in anns if tid in a.get("attribute_ids", [])]
        others = [a["bbox"] for a in anns
                  if set(a.get("attribute_ids", [])) & (sleeve_nick - {tid})]
        garments = [a for a in anns if cats[a["category_id"]] in GARMENTS]
        sb = union(sleeves)
        best = max(garments, key=lambda g: overlap(sb, g["bbox"]), default=None)
        box = union([sb, best["bbox"]]) if best and overlap(sb, best["bbox"]) > 0.3 else sb
        pad = 0.08 if best else 0.5
        x, y, w, h = box
        x0 = max(0, x - w * pad); y0 = max(0, y - h * pad)
        x1 = min(im["width"], x + w * (1 + pad)); y1 = min(im["height"], y + h * (1 + pad))
        if (x1 - x0) < 120 or (y1 - y0) < 120:
            continue
        crop_box = [x0, y0, x1 - x0, y1 - y0]
        # a differently-typed sleeve visible inside the crop would make the label ambiguous
        if any(overlap(o, crop_box) > 0.2 for o in others):
            continue
        pools[TARGET[tid]].append((im["file_name"], (x0, y0, x1, y1), im.get("license")))

    print("qualifying images:", {k: len(v) for k, v in pools.items()})
    random.seed(1234)
    chosen = {k: random.sample(v, min(len(v), max_per_class)) for k, v in pools.items()}

    import struct
    import zlib
    from concurrent.futures import ThreadPoolExecutor, as_completed

    zf = zipfile.ZipFile(HttpRangeFile(zip_url))  # reads only the central directory
    infos = {Path(i.filename).name: i for i in zf.infolist()}

    def fetch(info):
        """One ranged GET per member: local header + compressed bytes."""
        start = info.header_offset
        end = start + 30 + len(info.filename.encode()) + 1024 + info.compress_size
        req = urllib.request.Request(zip_url, headers={"Range": f"bytes={start}-{end}"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    blob = r.read()
                break
            except Exception:
                if attempt == 3:
                    raise
        name_len, extra_len = struct.unpack("<HH", blob[26:30])
        data = blob[30 + name_len + extra_len: 30 + name_len + extra_len + info.compress_size]
        return zlib.decompress(data, -15) if info.compress_type == zipfile.ZIP_DEFLATED else data

    def work(cls, fname, box, lic):
        dest = out_dir / cls / f"fp_{Path(fname).stem}.jpg"
        if not dest.exists():
            info = infos.get(fname)
            if info is None:
                return None
            with Image.open(io.BytesIO(fetch(info))) as img:
                crop = img.convert("RGB").crop(tuple(int(v) for v in box))
                crop.thumbnail((640, 640))
                crop.save(dest, quality=92)
        return {"file": str(dest.relative_to(out_dir)), "class": cls, "source": fname, "license_id": lic}

    manifest = []
    for cls in chosen:
        (out_dir / cls).mkdir(parents=True, exist_ok=True)
    jobs = [(cls, *item) for cls, items in chosen.items() for item in items]
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(work, *j) for j in jobs]
        for n, fut in enumerate(as_completed(futures), 1):
            try:
                m = fut.result()
                if m:
                    manifest.append(m)
            except Exception as exc:
                print("skip:", type(exc).__name__, flush=True)
            if n % 50 == 0:
                print(f"{n}/{len(jobs)}", flush=True)
    (out_dir / "manifest.json").write_text(json.dumps({"licenses": d["licenses"], "items": manifest}, indent=1))
    print("saved:", collections.Counter(m["class"] for m in manifest))


if __name__ == "__main__":
    main()
