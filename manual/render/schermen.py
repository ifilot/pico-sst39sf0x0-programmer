# SPDX-FileCopyrightText: 2026 Ivo Filot <ivo@ivofilot.nl>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Greyscale copies of the screenshots for the manual, with a thin black frame.

    python3 render/schermen.py

Reads render/schermen/*.png and writes img/scherm-*.png.
"""
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent / "img"
BORDER = 3       # px of frame


def main():
    for source in sorted((HERE / "schermen").glob("*.png")):
        with Image.open(source) as im:
            grey = ImageOps.autocontrast(im.convert("RGB").convert("L"), cutoff=0.5)
        target = OUTPUT / f"scherm-{source.stem}.png"
        ImageOps.expand(grey, border=BORDER, fill=0).save(target, optimize=True)
        print(f"wrote img/{target.name}")


if __name__ == "__main__":
    main()
