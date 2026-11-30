#!/usr/bin/env python3
"""Compare a screenshot with a reference image, region by region.

  python image_diff.py REF ACTUAL [--region x,y,w,h ...] [--mask x,y,w,h ...]
         [--tol 6] [--max-bad 0.01] [--pixel-tol 40] [--diff out.png] [--json]

Coordinates are in REF pixels. ACTUAL is resized to REF's size when they differ.
For each region (default: the whole image) it reports:
  mean  - mean absolute difference over RGB, 0-255
  bad   - share of pixels whose max channel difference exceeds --pixel-tol
A region fails if mean > --tol or bad > --max-bad. Exit 0 if all pass, 1 otherwise, 2 on usage errors.
Needs Pillow and NumPy.
"""
import argparse
import json
import sys

try:
    import numpy as np
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.stderr.write("image_diff.py needs Pillow and NumPy: pip install pillow numpy\n")
    sys.exit(2)


def box(text):
    try:
        x, y, w, h = (int(float(v)) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected x,y,w,h, got {text!r}")
    if w <= 0 or h <= 0:
        raise argparse.ArgumentTypeError(f"width and height must be positive: {text!r}")
    return x, y, w, h


def load(path):
    img = Image.open(path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img)
    return img.convert("RGB")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ref")
    ap.add_argument("actual")
    ap.add_argument("--region", type=box, action="append", default=[])
    ap.add_argument("--mask", type=box, action="append", default=[])
    ap.add_argument("--tol", type=float, default=6.0)
    ap.add_argument("--max-bad", type=float, default=0.01)
    ap.add_argument("--pixel-tol", type=int, default=40)
    ap.add_argument("--diff")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    try:
        ref_img, act_img = load(a.ref), load(a.actual)
    except (OSError, ValueError) as ex:
        sys.stderr.write(f"cannot read image: {ex}\n")
        return 2
    resized = act_img.size != ref_img.size
    if resized:
        act_img = act_img.resize(ref_img.size, Image.LANCZOS)
    ref = np.asarray(ref_img, dtype=np.int16)
    act = np.asarray(act_img, dtype=np.int16)
    H, W = ref.shape[:2]

    delta = np.abs(ref - act)
    keep = np.ones((H, W), dtype=bool)
    for x, y, w, h in a.mask:
        keep[max(0, y):min(H, y + h), max(0, x):min(W, x + w)] = False

    regions = a.region or [(0, 0, W, H)]
    report, ok = [], True
    for x, y, w, h in regions:
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            sys.stderr.write(f"region {x},{y},{w},{h} is outside the {W}x{H} reference\n")
            return 2
        sel = keep[y0:y1, x0:x1]
        d = delta[y0:y1, x0:x1][sel]
        if d.size == 0:
            mean, bad = 0.0, 0.0
        else:
            mean = float(d.mean())
            bad = float((d.max(axis=1) > a.pixel_tol).mean())
        passed = mean <= a.tol and bad <= a.max_bad
        ok &= passed
        report.append({"region": [x, y, w, h], "mean": round(mean, 2), "bad": round(bad, 4),
                       "passed": passed})

    if a.diff:
        heat = delta.max(axis=2) > a.pixel_tol
        out = (np.asarray(ref_img, dtype=np.float32) * 0.35 + 165).astype(np.uint8)
        out[heat & keep] = (230, 30, 30)
        img = Image.fromarray(out)
        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        for r in report:
            x, y, w, h = r["region"]
            draw.rectangle([x, y, x + w - 1, y + h - 1], outline=(0, 120, 255) if r["passed"] else (255, 0, 0), width=3)
        img.save(a.diff)

    if a.json:
        print(json.dumps({"passed": ok, "resized": resized, "size": [W, H], "regions": report}))
    else:
        if resized:
            print(f"note: actual resized to {W}x{H}")
        for r in report:
            x, y, w, h = r["region"]
            print(f"{'PASS' if r['passed'] else 'FAIL'}  region {x},{y},{w},{h}  "
                  f"mean {r['mean']} (tol {a.tol})  bad {r['bad']:.2%} (max {a.max_bad:.2%})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
