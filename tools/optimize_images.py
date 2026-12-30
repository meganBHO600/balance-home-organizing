#!/usr/bin/env python3
"""Shrink the site's photos so pages load fast.

Photos wider than a phone or laptop ever shows are scaled down (1800px at most,
1000px for the small blog-card copies) and re-saved at a quality the eye cannot
tell from the original. Safe to run again: a file is only rewritten when the
result is smaller. Originals stay in git history.
"""
import os, sys
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "site", "assets", "img")

def box(name):
    """Largest width and height a photo is ever shown at, doubled for sharp screens."""
    return (1000, 1000) if name.startswith("thumb-") else (1800, 1800)

def main():
    before = after = changed = 0
    for d, _, files in os.walk(IMG):
        for n in sorted(files):
            p = os.path.join(d, n)
            ext = n.rsplit(".", 1)[-1].lower()
            if ext not in ("jpg", "jpeg", "png"):
                continue
            size = os.path.getsize(p); before += size
            try:
                im = ImageOps.exif_transpose(Image.open(p))
            except Exception as err:
                print("skip", n, err); after += size; continue
            bw, bh = box(n)
            k = min(bw / im.width, bh / im.height, 1)
            if k < 1:
                im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
            tmp = p + ".tmp"
            if ext == "png":
                if n == "logo.png":
                    after += size; continue
                im.save(tmp, "PNG", optimize=True)
            else:
                im.convert("RGB").save(tmp, "JPEG", quality=85, optimize=True, progressive=True)
            new = os.path.getsize(tmp)
            if new < size * 0.95:
                os.replace(tmp, p); after += new; changed += 1
            else:
                os.remove(tmp); after += size
    print(f"{changed} files made smaller: {before/1e6:.1f} MB -> {after/1e6:.1f} MB")

if __name__ == "__main__":
    main()
