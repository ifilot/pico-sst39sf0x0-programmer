# SPDX-FileCopyrightText: 2026 Ivo Filot <ivo@ivofilot.nl>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Parts of the drawings without a CAD model, built from boxes and cylinders in
Blender: the ZIF socket with its lever, the SST39SF0x0 chips, the edge
connector of the SLOT 1 adapter, a plain cartridge, the PLCC-32 socket, a paper clip and a
laptop. Imported by scene.py.

All sizes in mm, in the programmer frame of scene.py. The sizes of the ZIF
socket and its lever are measured from the photos in ../../img.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

DARK = 0.50
METAL = 0.93
PINS_X = [-38.98 + 2.54 * i for i in range(16)]     # pin columns of the ZIF socket
PINS_Y = (-11.34, 3.90)                             # pins 1-16, pins 17-32
CHIP_X = (-41.0, 1.1)
CHIP_Y = (-10.6, 3.2)
LEVER_Y = -14.8


class Builder:
    """Makes meshes in one collection, painted with scene.py's materials."""

    def __init__(self, material, coll, nolines, parent):
        self.material, self.coll, self.nolines, self.parent = material, coll, nolines, parent
        self.objects = []

    def _link(self, name, mesh, grey, shade, lines, matrix, bevel):
        obj = bpy.data.objects.new(name, mesh)
        (self.coll if lines else self.nolines).objects.link(obj)
        obj.parent = self.parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = matrix
        mesh.materials.append(self.material(grey, shade))
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel, 3, "ANGLE"
        self.objects.append(obj)
        return obj

    def boxes(self, name, boxes, grey, shade=True, lines=True, matrix=None, bevel=0.0):
        """One mesh of axis-aligned boxes ((x0, x1), (y0, y1), (z0, z1))."""
        bm = bmesh.new()
        for (x0, x1), (y0, y1), (z0, z1) in boxes:
            geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
            bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=geom)
            bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=geom)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        return self._link(name, mesh, grey, shade, lines, matrix or Matrix.Identity(4), bevel)

    def cylinder(self, name, base, axis, radius, length, grey, shade=True, lines=True,
                 matrix=None, segments=48):
        """A cylinder from base along axis (a unit vector), radius and length."""
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                              radius2=radius, depth=length)
        bmesh.ops.translate(bm, vec=(0, 0, length / 2), verts=bm.verts)
        rot = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(base) @ rot, verts=bm.verts)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        return self._link(name, mesh, grey, shade, lines, matrix or Matrix.Identity(4), 0.0)

    def prism(self, name, profile, x0, x1, grey, shade=True, bevel=0.0, axis="x"):
        """Extrude a profile from x0 to x1: a (y, z) profile along X, or with
        axis 'y' an (x, z) profile along Y."""
        bm = bmesh.new()
        if axis == "x":
            ring0 = [bm.verts.new((x0, y, z)) for y, z in profile]
            ring1 = [bm.verts.new((x1, y, z)) for y, z in profile]
        else:
            ring0 = [bm.verts.new((x, x0, z)) for x, z in profile]
            ring1 = [bm.verts.new((x, x1, z)) for x, z in profile]
        bm.faces.new(list(reversed(ring0)))
        bm.faces.new(ring1)
        n = len(profile)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        return self._link(name, mesh, grey, shade, True, Matrix.Identity(4), bevel)


def build_zif(b, top):
    b.boxes("zif", [((-49.2, 6.9), (-13.2, 7.6), (7.6, top)),
                    ((-44.0, 6.9), (-15.6, -13.2), (7.6, top))], 0.90, bevel=0.6)
    slots = [((x - 0.65, x + 0.65), (y - 2.0, y + 2.0), (top, top + 0.05))
             for x in PINS_X for y in PINS_Y]
    b.boxes("zif_slots", slots, 0.35, shade=False, lines=False)
    for x in (-47.0, 4.7):
        b.cylinder(f"zif_screw{x}", Vector((x, -3.7, top)), (0, 0, 1), 1.4, 0.2, METAL)


def build_lever(b, top, up):
    """The lever at the front left corner: down it clamps the chip."""
    pivot = Vector((-46.5, LEVER_Y, 15.6))
    axis = Vector((0, 0, 1)) if up else Vector((-1, 0, 0.12)).normalized()
    b.cylinder("lever", pivot, axis, 0.9, 12.0, 0.6, segments=24)
    b.cylinder("knob", pivot + axis * 10.5, axis, 2.3, 7.0, 0.90, segments=32)


def build_chip(b, top):
    """SST39SF0x0 in DIP-32, notch towards the lever, seated in the socket."""
    z = top + 0.5
    b.boxes("chip", [(CHIP_X, CHIP_Y, (z, z + 3.6))], DARK, bevel=0.25)
    b.cylinder("notch", Vector((CHIP_X[0] + 0.3, -3.72, z + 3.6)), (0, 0, 1), 1.4, 0.05, 0.25,
               shade=False)
    b.cylinder("pin1", Vector((CHIP_X[0] + 2.4, CHIP_Y[0] + 2.0, z + 3.6)), (0, 0, 1), 0.7, 0.05,
               0.25, shade=False)
    legs = []
    for x in PINS_X:
        for y, side in ((PINS_Y[0], CHIP_Y[0]), (PINS_Y[1], CHIP_Y[1])):
            legs.append(((x - 0.7, x + 0.7), tuple(sorted((y, side))), (z + 1.6, z + 1.9)))
            legs.append(((x - 0.7, x + 0.7), (y - 0.15, y + 0.15), (z - 0.5, z + 1.9)))
            legs.append(((x - 0.25, x + 0.25), (y - 0.15, y + 0.15), (z - 3.4, z - 0.5)))
    b.boxes("chip_legs", legs, METAL)


def build_controls(b):
    """Button cap and LED domes, which reach the top of the case."""
    b.cylinder("rst", Vector((-38.38, -22.2, 9.0)), (0, 0, 1), 1.75, 6.8, DARK)
    for x, grey in ((-28.72, 0.80), (-16.27, 0.55)):
        b.cylinder(f"led{x}", Vector((x, -22.2, 8.6)), (0, 0, 1), 2.45, 7.0, grey)
        dome = bmesh.new()
        bmesh.ops.create_uvsphere(dome, u_segments=48, v_segments=24, radius=2.45)
        mesh = bpy.data.meshes.new("dome")
        dome.to_mesh(mesh)
        dome.free()
        for poly in mesh.polygons:
            poly.use_smooth = True
        b._link(f"dome{x}", mesh, grey, True, True, Matrix.Translation((x, -22.2, 15.6)), 0.0)


def build_paperclip(b, hole):
    """A straightened paper clip in the BTSL hole."""
    b.cylinder("wire", Vector((hole[0], hole[1], 9.0)), (0, 0, 1), 0.5, 41.0, 0.6, segments=16)


def build_slot1_parts(b, zif_top, board):
    """Header pins into the ZIF socket and the 2x15 edge connector."""
    b.boxes("pins", [((x - 0.3, x + 0.3), (y - 0.3, y + 0.3), (zif_top - 1, board + 2.4))
                     for x in PINS_X for y in PINS_Y], METAL)
    z0 = board + 1.6
    x, y = -19.93, -3.74
    b.boxes("connector", [((x - 32.5, x + 32.5), (y - 4.6, y + 4.6), (z0, z0 + 14.5)),
                          ((x - 41.0, x + 41.0), (y - 4.6, y + 4.6), (z0, z0 + 6.0))], 0.75, bevel=0.3)
    b.boxes("connector_slot", [((x - 30.0, x + 30.0), (y - 1.6, y + 1.6), (z0 + 14.5, z0 + 14.55))],
            0.35, shade=False)
    pitch = 3.96
    b.boxes("contacts", [((x + (i - 7) * pitch - 0.8, x + (i - 7) * pitch + 0.8),
                          (y + s * 1.05 - 0.45, y + s * 1.05 + 0.45), (z0 + 14.55, z0 + 14.6))
                         for i in range(15) for s in (-1, 1)], METAL, shade=False)


def build_cartridge(b, board):
    """A plain SLOT 1 cartridge, 94 x 111 x 20 mm, upright in the connector:
    two shells without any text, the front to -Y."""
    x0, x1 = -19.93 - 47.0, -19.93 + 47.0
    z0 = board + 3.6
    for name, y0, y1 in (("front", -12.04, -2.04), ("back", -2.04, 7.96)):
        b.boxes(f"cartridge_{name}", [((x0, x1), (y0, y1), (z0, z0 + 111.0))], 1.0, bevel=0.8)


def build_plcc_parts(b, zif_top, board):
    """Header pins, PLCC-32 socket and chip. Pin 1 of the PLCC points to the
    lever; the bevelled corner is at the front left, between pins 4 and 5."""
    b.boxes("pins", [((x - 0.3, x + 0.3), (y - 0.3, y + 0.3), (zif_top - 1, board + 2.4))
                     for x in PINS_X for y in PINS_Y], METAL)
    z0 = board + 1.6
    # the footprint: pin 1 at KiCad (34.295, 68.58), middle of the socket at
    # (33.025, 73.66), turned a quarter with the board
    cx, cy = PINS_X[0] + 73.66 - 20.32, PINS_Y[0] + 33.025 - 25.4

    def octagon(name, hx, hy, cut, z, height, grey):
        """A box around (cx, cy) with its front left corner cut off."""
        ring = [(cx - hx + cut, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy),
                (cx - hx, cy + hy), (cx - hx, cy - hy + cut)]
        mesh = bpy.data.meshes.new(name)
        n = len(ring)
        mesh.from_pydata([(x, y, h) for h in (z, z + height) for x, y in ring], [],
                         [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
                         + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
        b._link(name, mesh, grey, True, True, Matrix.Identity(4), 0.0)

    octagon("plcc_socket", 9.8, 8.5, 2.2, z0, 7.0, 0.80)
    octagon("plcc_well", 7.9, 6.7, 1.4, z0 + 7.0, 0.05, 0.93)
    octagon("plcc_chip", 7.0, 5.7, 1.1, z0 + 7.05, 0.3, DARK)
    b.cylinder("plcc_pin1", Vector((cx - 5.0, cy, z0 + 7.35)), (0, 0, 1), 0.7, 0.05, 0.25,
               shade=False)


def build_laptop(b):
    b.boxes("base", [((0, 300), (0, 205), (0, 13))], 1.0, bevel=3)
    b.boxes("keyplate", [((22, 278), (88, 190), (13, 13.5))], 0.82)
    keys = [((24.5 + c * 18, 24.5 + c * 18 + 15), (93 + r * 18.5, 93 + r * 18.5 + 14), (13.5, 15))
            for r in range(5) for c in range(14)]
    b.boxes("keys", keys, 1.0)
    b.boxes("touchpad", [((105, 195), (18, 76), (13, 13.4))], 0.9)

    tilt = Matrix.Translation((0, 200, 13)) @ Matrix.Rotation(math.radians(-16), 4, "X")
    b.boxes("lid", [((0, 300), (0, 7), (0, 200))], 1.0, matrix=tilt, bevel=3)
    b.boxes("screen", [((12, 288), (-0.4, 0), (14, 188))], 0.35, shade=False, matrix=tilt)
    # a file window on the screen: a title bar, icons and names
    b.boxes("window", [((40, 260), (-0.7, -0.4), (40, 170))], 1.0, shade=False, matrix=tilt)
    b.boxes("titlebar", [((40, 260), (-0.9, -0.7), (158, 170))], 0.6, shade=False, matrix=tilt)
    rows = list(range(132, 44, -18))
    b.boxes("icons", [((52, 64), (-0.9, -0.7), (z, z + 10)) for z in rows], 0.55, shade=False,
            matrix=tilt)
    b.boxes("names", [((72, 72 + w), (-0.9, -0.7), (z + 3, z + 7))
                      for z, w in zip(rows, (120, 90, 140, 70, 110))], 0.75, shade=False,
            matrix=tilt)
