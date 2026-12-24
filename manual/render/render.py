# SPDX-FileCopyrightText: 2026 Ivo Filot <ivo@ivofilot.nl>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the monochrome line drawings of the manual in Blender.

    python3 render.py [view ...] [--samples N] [--px-per-mm N] [--debug]

Builds its inputs in build/render-work/ next to the manual sources:

    programmer.glb, slot1.glb, plcc.glb
                    the three boards of ../pcb, exported with kicad-cli

and reads the enclosure from ../case/multi-material/*.stl.

Set BLENDER and KICAD_CLI to override the programs. By default render.py uses
the newest Windows installations, else `blender` and `kicad-cli` on the PATH.

Writes, next to the manual sources:
    img/renders/<view>.png          greyscale line drawing on white
    img/renders/<view>-anchors.tex  TikZ coordinates of the callout anchors,
                                    in units of the image width and height
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
MANUAL = HERE.parent
REPO = MANUAL.parent
WORK = MANUAL / "build" / "render-work"
OUTPUT = MANUAL / "img" / "renders"
BOARDS = {
    "programmer": REPO / "pcb/pico-sst39sf0x0-pcb/pico-sst39sf0x0-pcb.kicad_pcb",
    "slot1": REPO / "pcb/p2000t-slot1-adapter-board/p2000t-slot1-adapter-board.kicad_pcb",
    "plcc": REPO / "pcb/plcc32-adapter-board/plcc32-adapter-board.kicad_pcb",
}
CASE = REPO / "case" / "multi-material"

# --------------------------------------------------------------------------
# Positions in the programmer frame (mm): origin at the middle of the case,
# +X to the right (Pico), +Y to the back (USB), Z 0 the underside. Taken from
# the case STLs and the PCB; see scene.py for the frame itself.
# --------------------------------------------------------------------------
CASE_TOP = 16.6
ZIF_TOP = 18.6
RST = (-38.4, -22.2, CASE_TOP)
READ = (-28.75, -22.1, CASE_TOP + 1.2)
WRITE = (-16.25, -22.1, CASE_TOP + 1.2)
BTSL = (27.85, 15.9, CASE_TOP)
USB = (31.75, 31.2, 9.8)
CHIP = (-19.93, -3.72, ZIF_TOP + 4.0)

TOP = (0.0, 0.0, 1.0)
BOTTOM = (0.0, 0.0, -1.0)
BACK = (0.0, 1.0, 0.0)
FRONT_LEFT = (-0.5, -1.0, 1.05)
CLOSED = ["bottom", "top", "pcb", "zif"]
DOWN = CLOSED + ["lever_down"]
UP = CLOSED + ["lever_up"]
SPOTS = {"rst": {"world": RST}, "read": {"world": READ}, "write": {"world": WRITE},
         "btsl": {"world": BTSL}, "usb": {"world": USB}, "zif": {"world": (1.5, -3.7, ZIF_TOP)},
         "chip": {"world": CHIP}, "lever": {"world": (-60.5, -14.8, 17.5)},
         "notch": {"world": (-40.6, -3.72, ZIF_TOP + 4.0)}}
REFS = ["U1", "U3", "U4", "D1", "D2", "D3", "SW1", "U5", "Q17", "Q6", "Q21", "Q2", "Q8", "RN8", "RN5"]

VIEWS = [
    {"name": "omslag", "groups": DOWN + ["chip"], "direction": FRONT_LEFT,
     "print_mm": 160, "outline_mm": 0.35, "detail_mm": 0.16},
    {"name": "programmer-3d", "groups": DOWN + ["chip"], "direction": FRONT_LEFT,
     "print_mm": 74, "anchors": {k: SPOTS[k] for k in
                                 ("rst", "read", "write", "btsl", "zif", "chip", "lever")}},
    {"name": "programmer-achter", "groups": DOWN + ["chip"], "direction": (0.55, 1.0, 0.6),
     "print_mm": 60, "fit_anchors": True,
     "anchors": {"usb": SPOTS["usb"], "usb_out": {"world": (USB[0], USB[1] + 30, USB[2])}}},
    {"name": "chip-open", "groups": UP + ["chip"], "direction": FRONT_LEFT,
     "place": {"chip": {"at": [0, 0, 24]}}, "print_mm": 46,
     "anchors": {"chip": {"world": (CHIP[0], CHIP[1], 41)},
                 "slot": {"world": (CHIP[0], CHIP[1], ZIF_TOP)},
                 "lever": {"world": (-49.0, -14.8, 36.0)}}},
    {"name": "chip-dicht", "groups": DOWN + ["chip"], "direction": FRONT_LEFT,
     "print_mm": 46, "anchors": {k: SPOTS[k] for k in ("chip", "lever", "notch")}},
    {"name": "bovenaanzicht", "groups": DOWN + ["chip"], "direction": TOP, "up": BACK,
     "print_mm": 66, "anchors": {k: SPOTS[k] for k in
                                 ("chip", "lever", "notch", "rst", "read", "write", "btsl")}},
    {"name": "btsl", "groups": UP + ["paperclip"], "direction": FRONT_LEFT,
     "print_mm": 46, "anchors": {"btsl": SPOTS["btsl"],
                                 "clip": {"world": (BTSL[0], BTSL[1], 50.0)}}},
    {"name": "plcc-adapter", "groups": DOWN + ["plccboard", "plccparts"], "direction": FRONT_LEFT,
     "print_mm": 60, "anchors": {"plcc": {"world": (14.35, -2.45, 30.0)},
                                 "board": {"world": (-26.0, -3.7, 22.0)}}},
    {"name": "slot1-adapter", "groups": DOWN + ["slot1board", "slot1parts"],
     "direction": FRONT_LEFT, "print_mm": 60,
     "anchors": {"board": {"world": (16.0, 4.0, 22.0)},
                 "connector": {"world": (-19.9, -3.7, 36.0)}}},
    {"name": "slot1-cartridge", "groups": DOWN + ["slot1board", "slot1parts", "slot1cart"],
     "direction": FRONT_LEFT, "print_mm": 60,
     "anchors": {"front": {"world": (-5.0, -12.0, 95.0)}}},
    {"name": "pcb-boven", "groups": ["pcb", "zif", "lever_down"], "direction": TOP, "up": BACK,
     "print_mm": 92,
     "anchors": {**{r: {"ref": r} for r in ("D2", "D3", "SW1", "U5")},
                 "U2": {"world": (1.5, -3.7, ZIF_TOP)}, "bootsel": {"world": (27.85, 15.9, 12)},
                 "usb": {"world": (31.75, 26.0, 12)}}},
    {"name": "pcb-onder", "groups": ["pcb"], "direction": BOTTOM, "up": BACK,
     "print_mm": 92, "anchors": {r: {"ref": r} for r in REFS if r not in ("D2", "D3", "SW1", "U5")}},
]

PICTO = {"outline_mm": 0.2, "detail_mm": 0.09, "margin": 0.04}
VIEWS += [
    {"name": "picto-pc", "groups": ["laptop"], "direction": (0.22, -1.0, 0.7),
     "print_mm": 34, **PICTO},
    {"name": "picto-programmer", "groups": DOWN + ["chip"], "direction": FRONT_LEFT,
     "print_mm": 34, **PICTO},
]


def windows_program(pattern):
    found = sorted(Path("/mnt/c/Program Files").glob(pattern))
    return str(found[-1]) if found else None


def blender_program():
    return (os.environ.get("BLENDER") or windows_program("Blender Foundation/Blender*/blender.exe")
            or shutil.which("blender") or "blender")


def kicad_program():
    return (os.environ.get("KICAD_CLI") or windows_program("KiCad/*/bin/kicad-cli.exe")
            or shutil.which("kicad-cli") or "kicad-cli")


def native(program, path):
    """A path as the program sees it: Windows programs get a Windows path."""
    if str(program).lower().endswith(".exe"):
        return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip()
    return str(path)


def drop_models(text):
    """The board without the 3D models of its footprints."""
    while "(model " in text:
        start = text.index("(model ")
        depth, end = 0, start
        while True:
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            end += 1
            if depth == 0:
                break
        text = text[:start] + text[end:]
    return text


def export_board(name):
    """A populated board as GLB. The boards name the .wrl models of KiCad 6;
    current KiCad libraries have .step models under another variable."""
    kicad = kicad_program()
    text = BOARDS[name].read_text(encoding="utf-8")
    text = re.sub(r"\$\{KICAD6_3DMODEL_DIR\}/([^\"]+)\.wrl", r"${KICAD10_3DMODEL_DIR}/\1.step", text)
    text = re.sub(r'"[^"]*/Pico\.wrl"',
                  '"${KICAD10_3DMODEL_DIR}/Module.3dshapes/RaspberryPi_Pico.step"', text)
    if name != "programmer":         # a DIP chip or socket stands in for the header pins:
        text = drop_models(text)     # props.py draws the pins and connectors
    pcb = WORK / f"{name}.kicad_pcb"
    pcb.write_text(text, encoding="utf-8")
    glb = WORK / f"{name}.glb"
    subprocess.run([kicad, "pcb", "export", "glb", "--include-silkscreen", "-f",
                    "-o", native(kicad, glb), native(kicad, pcb)], check=True,
                   stdout=subprocess.DEVNULL)
    return glb


def config(blender, args, glbs):
    return {
        "glb": {name: native(blender, glb) for name, glb in glbs.items()},
        "case": {part: native(blender, CASE / f"pico-{stem}.stl")
                 for part, stem in (("bottom", "case-bottom"), ("top", "case-top"),
                                    ("label", "label"), ("logo", "oshw-logo"))},
        "zif_top": ZIF_TOP,
        "btsl": BTSL,
        "dark": 0.50,
        "silk": 0.60,
        "views": VIEWS,
        "only": args.views,
        "samples": args.samples,
        "px_per_mm": args.px_per_mm,
        "outline_mm": 0.25,
        "detail_mm": 0.12,
        "out_dir": native(blender, WORK / "frames"),
        "debug": args.debug,
    }


def anchors_tex(meta):
    lines = [f"% Generated by render/render.py from {meta['name']}.png: do not edit.",
             "% Coordinates in units of the image width (x) and height (y), origin bottom left."]
    for name, (x, y) in sorted(meta["anchors"].items()):
        lines.append(f"\\coordinate ({name}) at ({x:.4f},{y:.4f});")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("views", nargs="*", help="views to render (default: all)")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--px-per-mm", type=float, default=20.0)
    parser.add_argument("--debug", action="store_true",
                        help="print the bounding box of every part of the programmer board")
    args = parser.parse_args()
    unknown = set(args.views) - {v["name"] for v in VIEWS}
    if unknown:
        raise SystemExit(f"Unknown views: {', '.join(sorted(unknown))}")

    blender = blender_program()
    (WORK / "frames").mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        glbs = dict(zip(BOARDS, pool.map(export_board, BOARDS)))
    cfg = WORK / "config.json"
    cfg.write_text(json.dumps(config(blender, args, glbs), indent=1), encoding="utf-8")
    subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1",
                    "--python", native(blender, HERE / "scene.py"), "--", native(blender, cfg)],
                   check=True)

    for view in VIEWS:
        if args.views and view["name"] not in args.views:
            continue
        frame = WORK / "frames" / f"{view['name']}.png"
        with Image.open(frame) as rgba:
            white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            white.alpha_composite(rgba.convert("RGBA"))
            white.convert("L").save(OUTPUT / f"{view['name']}.png", optimize=True,
                                    dpi=(args.px_per_mm * 25.4,) * 2)
        meta = json.loads((WORK / "frames" / f"{view['name']}.json").read_text())
        anchors = OUTPUT / f"{view['name']}-anchors.tex"
        if meta["anchors"]:
            anchors.write_text(anchors_tex(meta), encoding="utf-8")
        elif anchors.exists():
            anchors.unlink()
        print(f"wrote img/renders/{view['name']}.png", flush=True)


if __name__ == "__main__":
    main()
