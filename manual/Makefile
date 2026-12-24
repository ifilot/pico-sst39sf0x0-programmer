# SPDX-FileCopyrightText: 2026 Ivo Filot <ivo@ivofilot.nl>
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Handleiding bouwen:     make            -> build/handleiding.pdf
# Tekeningen opnieuw:     make tekeningen (Blender, KiCad; zie README.md)
# Schermafbeeldingen:     make schermen   (uit render/schermen/)
.PHONY: all pdf tekeningen schermen clean

all: pdf

pdf:
	latexmk

tekeningen:
	python3 render/render.py

schermen:
	python3 render/schermen.py

clean:
	rm -rf build
