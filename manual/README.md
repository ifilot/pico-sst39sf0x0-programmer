<!--
SPDX-FileCopyrightText: 2026 Ivo Filot <ivo@ivofilot.nl>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Handleiding: PICO Flasher

Dutch user manual for the PICO-SST39SF0x0 programmer, its GUI and its adapter boards, written in LaTeX. It uses the same A4 two-column layout and monochrome line drawings as the manual of the SD-card cartridge in `p2000t-sdcard`.

## Building the PDF

You need TeX Live with LuaLaTeX and `latexmk`. The Noto Sans fonts ship with TeX Live.

```sh
make            # or: latexmk
```

The PDF is written to `build/handleiding.pdf`. The `build/` folder is not tracked by git. GitHub Actions also builds the PDF on every push, and attaches it to each release as `pico-sst39sf0x0-programmer-handleiding.pdf`.

## Layout

| Path | Contents |
| --- | --- |
| `handleiding.tex` | Main document; `\versie` is the manual version, `\gui` and `\firmware` the versions it describes |
| `hoofdstukken/` | One file per chapter |
| `stijl/handleiding.sty` | House style: page layout, headings, warning boxes, LED and DIP-switch drawings, callouts |
| `img/renders/` | Blender line drawings and their callout anchors (`*-anchors.tex`), generated |
| `img/scherm-*.png` | Greyscale copies of the screenshots, generated |
| `render/` | Scripts that produce `img/`, and the colour screenshots in `render/schermen/` |

## Regenerating the drawings

```sh
make tekeningen                     # all views
python3 render/render.py omslag     # a single view
```

`render/render.py` exports the three boards in `../pcb` with `kicad-cli` and reads the enclosure from `../case/multi-material`. `render/scene.py` runs in Blender, cuts the mouse ears off the enclosure and draws the views. Parts without a CAD model come from `render/props.py`: the ZIF socket and its lever, the chips, the edge connector, a plain cartridge and a laptop. Their sizes are approximate; those of the ZIF socket are measured from the photos in `../img`.

Set `BLENDER` and `KICAD_CLI` to override the programs. The default is the newest Windows installation, else the program on the `PATH`. The KiCad 10 model library is required.

The callout text is set in LaTeX and points to the generated anchors, so a re-render does not move a label away from its part.

## Replacing the screenshots

Replace the files in `render/schermen/` and run `make schermen`. The current ones show GUI 1.10.3 on Linux, connected to the emulated programmer of `../gui/tests/support` (the port name `COM4` was filled in by hand). After replacing `hoofdvenster.png`, check the callout coordinates at the top of `hoofdstukken/06-gebruik.tex`.

After a new release, also update `\gui` and `\firmware` in `handleiding.tex` and the quoted screen messages (`\scherm{...}`), mainly in `hoofdstukken/09-problemen.tex`.
