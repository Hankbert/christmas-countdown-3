"""
Build the Dickens Christmas village on a bigger floating island and export
it as village.glb.

Four shopfronts from christmas-countdown-2 (Toys, Books, Linen and the
Baker) are rebuilt as low-poly buildings in the same flat-shaded style as
the original island. They stand in a ring around a big Christmas tree, each
facing outward, with a stone sidewalk running around the island in front of
them. Lamp posts, decorated trees, presents, a snowman, the chestnut cart
with its vendor and his two children, and a few townsfolk complete the
street. Everyone stands still for now.

The page (main.js) adds the dusk lighting, falling snow and chimney smoke.
It finds the smoke sources and the lights by name:

    Smoke_<Shop>_<n>   an empty at the top of each chimney pot
    Glow_<what>        an empty where the page may put a warm point light
    Cloud1..Cloud4     clouds that bob on their own (not part of the island)

How to run (from the project folder), headless:

    blender -b --python blender/build_village.py

On a Mac, if Blender is in Applications:

    /Applications/Blender.app/Contents/MacOS/Blender -b --python blender/build_village.py

This script reuses the helpers in build_island.py and build_christmas.py,
so keep the three files together. The sign lettering uses the OFL fonts in
blender/fonts/ (Cinzel, IM Fell English and Playfair Display SC), the same
faces countdown-2 used for its signs.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd() / "blender"
sys.path.insert(0, str(HERE))

import build_island as isl  # noqa: E402
import build_christmas as xmas  # noqa: E402

from build_island import (  # noqa: E402
    add_cylinder,
    add_icosphere,
    box_mesh,
    clear_scene,
    new_empty,
    object_from_bmesh,
    parent_to,
)

# ---------------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------------

RANDOM_SEED = 1843  # the year A Christmas Carol came out

ISLAND_SIDES = 18
ISLAND_RADIUS = 5.25
# Six buildings need more room than four: the village ring (shops, sidewalk,
# kerb) moves outward by RING_SHIFT, and the island grows by ISLAND_SCALE so
# the snowy rim outside the kerb keeps its width. The island keeps its
# irregular outline (same random pattern, just bigger).
RING_SHIFT = 0.95
ISLAND_SCALE = 1.12
ISLAND_RADIUS *= ISLAND_SCALE
GROUND_THICKNESS = 0.34
ROCK_TIP_Z = -5.4

SHOP_FRONT_R = 2.75 + RING_SHIFT      # distance from the centre to each shopfront
SHOP_DEPTH = 1.45
SIDEWALK_IN = 2.70 + RING_SHIFT
SIDEWALK_OUT = 3.72 + RING_SHIFT
KERB_OUT = 3.84 + RING_SHIFT

# Join every static piece that shares a material into one mesh before export.
# This keeps the page fast on a phone (a few dozen draw calls instead of
# thousands). Set to False to keep every little object separate for editing.
MERGE_STATIC = True

EXPORT_PATH = HERE.parent / "village.glb"
FONT_DIR = HERE / "fonts"

rng = random.Random(RANDOM_SEED)


# ---------------------------------------------------------------------------
# Colours. hexc() takes the sRGB hex codes countdown-2 used and turns them into
# Blender's linear colours, so a "#c45a3c" brick looks like countdown-2's brick.
# ---------------------------------------------------------------------------

def hexc(code: str):
    code = code.lstrip("#")
    out = []
    for i in range(3):
        c = int(code[i * 2:i * 2 + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


_MATS: dict[str, bpy.types.Material] = {}


def mat(name: str, color, roughness: float = 0.85, emission: float = 0.0):
    """One flat Principled material per name, created on first use."""
    if name in _MATS:
        return _MATS[name]
    if isinstance(color, str):
        color = hexc(color)
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    _MATS[name] = m
    return m


SNOW = "#eef3fb"
SNOW_SHADE = "#d6e0ef"
INK = "#1a120e"
GOLD = "#f2c14b"
SIGN_GOLD = "#e7c56a"
BOARD = "#24180f"
FRAME = "#24180f"
CURTAIN_RED = "#9a3040"
CURTAIN_CREAM = "#f3e6d0"


def M(name):
    """Shared palette, so every piece that is the same colour shares a material."""
    table = {
        "snow": (SNOW, 0.95, 0.0),
        "snow_shade": (SNOW_SHADE, 0.95, 0.0),
        "ink": (INK, 0.8, 0.0),
        "gold": (GOLD, 0.5, 0.0),
        "sign_gold": (SIGN_GOLD, 0.45, 0.35),
        "board": (BOARD, 0.8, 0.0),
        "frame": (FRAME, 0.8, 0.0),
        "curtain_red": (CURTAIN_RED, 0.9, 0.0),
        "curtain_cream": (CURTAIN_CREAM, 0.9, 0.0),
        "pine": ("#1d6a32", 0.9, 0.0),
        "pine_deep": ("#14512a", 0.9, 0.0),
        "trunk": ("#5a3a22", 0.9, 0.0),
        "skirt": ("#a8242c", 0.9, 0.0),
        "red": ("#c4233a", 0.7, 0.0),
        "green": ("#1f8a4c", 0.7, 0.0),
        "navy": ("#24304a", 0.7, 0.0),
        "cream": ("#f3e6d2", 0.8, 0.0),
        "blue": ("#2a6adf", 0.6, 0.0),
        "white": ("#f7f1e6", 0.8, 0.0),
        "plum": ("#6a3048", 0.85, 0.0),
        "wood": ("#6b4a2c", 0.9, 0.0),
        "dark_wood": ("#4a301c", 0.9, 0.0),
        "iron": ("#2a2118", 0.6, 0.0),
        "stone_a": ("#8f8a86", 0.95, 0.0),
        "stone_b": ("#a39d97", 0.95, 0.0),
        "kerb": ("#6e6a66", 0.95, 0.0),
        "rock": (isl.COLOR_ROCK, 0.88, 0.0),
        "rock_dark": ((0.46, 0.33, 0.24), 0.9, 0.0),
        "coal": ("#1a1a1c", 0.9, 0.0),
        "carrot": ("#e8762a", 0.8, 0.0),
        "hat": ("#232326", 0.7, 0.0),
        "skin": ("#f0c2a0", 0.8, 0.0),
        "skin2": ("#e0a888", 0.8, 0.0),
        "skin3": ("#c48a64", 0.8, 0.0),
        "hair_brown": ("#5a3a26", 0.9, 0.0),
        "hair_dark": ("#2a1e18", 0.9, 0.0),
        "hair_ginger": ("#b8642e", 0.9, 0.0),
        "cloud": ("#9aa3c4", 0.95, 0.0),
        # Things that glow. The page twinkles any material that starts with "Bulb".
        "bulb_red": ("#ff4a3a", 0.4, 3.0),
        "bulb_gold": ("#ffc94a", 0.4, 3.0),
        "bulb_green": ("#5cff74", 0.4, 3.0),
        "bulb_warm": ("#fff0c0", 0.4, 3.0),
        "star": ("#ffd25a", 0.4, 2.5),
        "lamp_glass": ("#ffc56a", 0.3, 5.0),
        "coals": ("#ffb347", 0.4, 6.0),
    }
    color, rough, emit = table[name]
    prefix = {
        "bulb_red": "BulbRed", "bulb_gold": "BulbGold", "bulb_green": "BulbGreen",
        "bulb_warm": "BulbWarm", "lamp_glass": "LampGlass", "coals": "Coals",
    }.get(name, name.title().replace("_", ""))
    return mat(prefix, color, rough, emit)


def window_mat(hex_code):
    return mat(f"WindowGlow{hex_code.lstrip('#').upper()}", hex_code, 0.4, 3.2)


def xmas_mats():
    return {
        "trunk": M("trunk"), "pine": M("pine"), "pine_deep": M("pine_deep"),
        "skirt": M("skirt"), "red": M("red"), "gold": M("gold"), "cream": M("cream"),
        "blue": M("blue"), "green": M("green"), "navy": M("navy"), "white": M("white"),
        "snow": M("snow"), "wood": M("wood"), "coal": M("coal"), "carrot": M("carrot"),
        "hat": M("hat"), "star": M("star"),
        "bulb_red": M("bulb_red"), "bulb_gold": M("bulb_gold"),
        "bulb_green": M("bulb_green"), "bulb_warm": M("bulb_warm"),
    }


# ---------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------

def box(parent, name, size, loc, material, rot=None):
    obj = box_mesh(name, size, loc, material)
    if rot:
        obj.rotation_euler = rot
    parent_to(obj, parent)
    return obj


def cyl(parent, name, radius, depth, loc, material, vertices=8, taper=None, rot=None):
    obj = add_cylinder(name, radius, depth, loc, vertices=vertices, material=material, taper=taper)
    if rot:
        obj.rotation_euler = rot
    parent_to(obj, parent)
    return obj


def ico(parent, name, radius, loc, material, sub=0, scale=(1, 1, 1)):
    obj = add_icosphere(name, radius, loc, subdivisions=sub, scale=scale, material=material)
    parent_to(obj, parent)
    return obj


def prism(parent, name, width, depth, height, loc, material, ridge="x", overhang=0.0):
    """A triangular roof prism sitting on z = 0 (local). ridge = 'x' or 'y'."""
    bm = bmesh.new()
    hx, hy = width / 2 + overhang, depth / 2 + overhang
    if ridge == "x":
        a = [bm.verts.new(p) for p in [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0)]]
        r1 = bm.verts.new((-hx, 0, height))
        r2 = bm.verts.new((hx, 0, height))
        bm.faces.new([a[0], a[3], a[2], a[1]])
        bm.faces.new([a[0], a[1], r2, r1])
        bm.faces.new([a[3], r1, r2, a[2]])
        bm.faces.new([a[0], r1, a[3]])
        bm.faces.new([a[1], a[2], r2])
    else:
        a = [bm.verts.new(p) for p in [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0)]]
        r1 = bm.verts.new((0, -hy, height))
        r2 = bm.verts.new((0, hy, height))
        bm.faces.new([a[0], a[3], a[2], a[1]])
        bm.faces.new([a[0], r1, r2, a[3]])
        bm.faces.new([a[1], a[2], r2, r1])
        bm.faces.new([a[0], a[1], r1])
        bm.faces.new([a[3], r2, a[2]])
    obj = object_from_bmesh(name, bm, material, loc)
    parent_to(obj, parent)
    return obj


def slab_roof(parent, name, width, depth, height, loc, mat_roof, mat_snow, ridge="x", overhang=0.1):
    """Two thin sloped slabs (the roof), a thinner snow blanket on top, ends open."""
    t = 0.07
    if ridge == "x":
        half = depth / 2 + overhang
        ang = math.atan2(height, depth / 2)
        length = math.hypot(half, height * half / (depth / 2))
        for side in (-1, 1):
            cy = side * half / 2
            cz = height - height * (half / 2) / (depth / 2)
            box(parent, f"{name}Slope{side}", (width + overhang * 2, length, t),
                (loc[0], loc[1] + cy, loc[2] + cz), mat_roof, rot=(-side * ang, 0, 0))
            box(parent, f"{name}Snow{side}", (width + overhang * 2 - 0.04, length * 0.9, t * 0.8),
                (loc[0], loc[1] + cy * 0.92, loc[2] + cz + t * 0.75), mat_snow, rot=(-side * ang, 0, 0))
    else:
        half = width / 2 + overhang
        ang = math.atan2(height, width / 2)
        length = math.hypot(half, height * half / (width / 2))
        for side in (-1, 1):
            cx = side * half / 2
            cz = height - height * (half / 2) / (width / 2)
            box(parent, f"{name}Slope{side}", (length, depth + overhang * 2, t),
                (loc[0] + cx, loc[1], loc[2] + cz), mat_roof, rot=(0, side * ang, 0))
            box(parent, f"{name}Snow{side}", (length * 0.9, depth + overhang * 2 - 0.04, t * 0.8),
                (loc[0] + cx * 0.92, loc[1], loc[2] + cz + t * 0.75), mat_snow, rot=(0, side * ang, 0))


def torus_xz(parent, name, major, minor, loc, material, seg=12, mseg=5):
    obj = xmas.add_torus_xz(name, major, minor, loc, material, major_segments=seg, minor_segments=mseg)
    parent_to(obj, parent)
    return obj


_FONTS: dict[str, bpy.types.VectorFont] = {}


def font(file_name):
    if file_name not in _FONTS:
        _FONTS[file_name] = bpy.data.fonts.load(str(FONT_DIR / file_name))
    return _FONTS[file_name]


def text(parent, name, body, loc, size, material, font_file, spacing=1.0, depth=0.0):
    """Real lettering: a Blender text object turned into a low-res mesh, facing -Y."""
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.font = font(font_file)
    # Fill the letters at full size, then shrink: Blender's curve fill drops
    # glyphs when the text is tiny.
    curve.size = 1.0
    curve.extrude = depth
    # IM Fell has very busy outlines, so it gets the coarsest curve setting.
    curve.resolution_u = 1 if "imfell" in font_file else 2
    curve.fill_mode = "FRONT"
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.space_character = spacing
    tmp = bpy.data.objects.new(name + "Tmp", curve)
    bpy.context.collection.objects.link(tmp)
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(deps))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(curve)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Weld repeated outline points (some glyphs close their outlines with a
    # duplicate point, which the glTF exporter would throw away with the face).
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.012 if "imfell" in font_file else 0.0005)
    for v in bm.verts:
        v.co *= size
    bmesh.ops.triangulate(bm, faces=bm.faces)
    # Turn every letter toward the reader (fonts wind their outlines both ways).
    bm.normal_update()
    back = [f for f in bm.faces if f.normal.z < 0]
    if back:
        bmesh.ops.reverse_faces(bm, faces=back)
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate()
    mesh.materials.clear()
    mesh.materials.append(material)
    for p in mesh.polygons:
        p.use_smooth = False
    obj.location = loc
    obj.rotation_euler = (math.pi / 2, 0, 0)
    parent_to(obj, parent)
    return obj


def marker(name, parent, loc):
    e = new_empty(name, loc)
    parent_to(e, parent)
    return e


def polar(r, theta, z=0.0):
    return (r * math.cos(theta), r * math.sin(theta), z)


def facing_out(theta):
    """Yaw that turns a local -Y front to look outward along angle theta."""
    return theta + math.pi / 2


# ---------------------------------------------------------------------------
# Island body: snowy top, rocky underside (same recipe as build_island.py,
# bigger, with a flat top so the buildings sit level)
# ---------------------------------------------------------------------------

def build_ground(parent):
    n = ISLAND_SIDES
    top = []
    for i in range(n):
        a = i * math.tau / n + 0.08
        r = ISLAND_RADIUS * rng.uniform(0.95, 1.05)
        top.append(Vector((r * math.cos(a), r * math.sin(a), rng.uniform(-0.05, 0.0))))

    bm = bmesh.new()
    c = bm.verts.new((0, 0, 0))
    # A middle ring keeps the snowy top flat under the village.
    mid = [bm.verts.new((p.x * 0.80, p.y * 0.80, 0.0)) for p in top]
    tv = [bm.verts.new(p) for p in top]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([c, mid[i], mid[j]])
        bm.faces.new([mid[i], tv[i], tv[j], mid[j]])
    bot = [bm.verts.new((p.x * 1.01, p.y * 1.01, -GROUND_THICKNESS)) for p in top]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([tv[i], bot[i], bot[j], tv[j]])
    bc = bm.verts.new((0, 0, -GROUND_THICKNESS))
    for i in range(n):
        bm.faces.new([bc, bot[(i + 1) % n], bot[i]])
    obj = object_from_bmesh("IslandSnow", bm, M("snow"))
    parent_to(obj, parent)

    bm = bmesh.new()

    def ring(scale, z, jitter, off):
        return [bm.verts.new((p.x * scale + off[0] + rng.uniform(-jitter, jitter),
                              p.y * scale + off[1] + rng.uniform(-jitter, jitter), z)) for p in top]

    r0 = ring(0.97, -GROUND_THICKNESS + 0.02, 0.03, (0, 0))
    r1 = ring(0.80, -1.25, 0.18, (0.15, -0.10))
    r2 = ring(0.52, -2.55, 0.15, (-0.10, 0.18))
    r3 = ring(0.24, -3.95, 0.10, (0.08, -0.05))
    tip = bm.verts.new((0.05, 0.04, ROCK_TIP_Z))
    for a, b in ((r0, r1), (r1, r2), (r2, r3)):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([a[i], a[j], b[j], b[i]])
    for i in range(n):
        bm.faces.new([r3[i], r3[(i + 1) % n], tip])
    rock = object_from_bmesh("IslandRock", bm, M("rock"))
    # Darker facets on the lower rock, for a bit of night-time depth.
    rock.data.materials.append(M("rock_dark"))
    for p in rock.data.polygons:
        if p.center.z < -2.0 and (p.index % 3):
            p.material_index = 1
    parent_to(rock, parent)

    # Soft snow drifts around the rim.
    for i in range(14):
        a = i * math.tau / 14 + rng.uniform(-0.1, 0.1)
        r = ISLAND_RADIUS * rng.uniform(0.82, 0.9)
        ico(parent, f"Drift{i}", rng.uniform(0.22, 0.38), polar(r, a, -0.06), M("snow"),
            scale=(1.6, 1.1, 0.42))


def build_sidewalk(parent):
    """Flagstones in two rows all the way round, plus a kerb on the outside."""
    seg = 40
    rows = [(SIDEWALK_IN, (SIDEWALK_IN + SIDEWALK_OUT) / 2), ((SIDEWALK_IN + SIDEWALK_OUT) / 2, SIDEWALK_OUT)]
    bm_a, bm_b = bmesh.new(), bmesh.new()
    h = 0.035
    for row, (r_in, r_out) in enumerate(rows):
        off = 0.5 if row else 0.0
        for i in range(seg):
            a0 = (i + off) * math.tau / seg + 0.004
            a1 = (i + 1 + off) * math.tau / seg - 0.004
            ri, ro = r_in + 0.012, r_out - 0.012
            target = bm_a if (i + row) % 3 else bm_b
            pts = [polar(ri, a0), polar(ro, a0), polar(ro, a1), polar(ri, a1)]
            bottom = [target.verts.new((x, y, -0.02)) for x, y, _ in pts]
            topv = [target.verts.new((x, y, h)) for x, y, _ in pts]
            target.faces.new(topv)
            target.faces.new(list(reversed(bottom)))
            for k in range(4):
                kk = (k + 1) % 4
                target.faces.new([bottom[k], bottom[kk], topv[kk], topv[k]])
    parent_to(object_from_bmesh("SidewalkA", bm_a, M("stone_a")), parent)
    parent_to(object_from_bmesh("SidewalkB", bm_b, M("stone_b")), parent)
    # Grout under the flagstones so no snow shows through the joints.
    bm = bmesh.new()
    inner = [bm.verts.new(polar(SIDEWALK_IN, i * math.tau / seg, 0.012)) for i in range(seg)]
    outer = [bm.verts.new(polar(SIDEWALK_OUT, i * math.tau / seg, 0.012)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new([inner[i], outer[i], outer[j], inner[j]])
    parent_to(object_from_bmesh("SidewalkGrout", bm, M("kerb")), parent)

    bm = bmesh.new()
    for i in range(seg):
        a0, a1 = i * math.tau / seg, (i + 1) * math.tau / seg
        pts = [polar(SIDEWALK_OUT, a0), polar(KERB_OUT, a0), polar(KERB_OUT, a1), polar(SIDEWALK_OUT, a1)]
        b = [bm.verts.new((x, y, -0.02)) for x, y, _ in pts]
        t = [bm.verts.new((x, y, 0.07)) for x, y, _ in pts]
        bm.faces.new(t)
        for k in range(4):
            kk = (k + 1) % 4
            bm.faces.new([b[k], b[kk], t[kk], t[k]])
    parent_to(object_from_bmesh("Kerb", bm, M("kerb")), parent)


# ---------------------------------------------------------------------------
# Shopfront pieces (local frame: x across the front, front face at y = 0,
# the building runs back toward +y, z up)
# ---------------------------------------------------------------------------

def sash(g, name, x, z, w, h, glow, curtains=True):
    """An upstairs window: dark frame, warm pane, curtains, cross bars, snowy sill."""
    box(g, f"{name}Frame", (w, 0.05, h), (x, -0.015, z), M("frame"))
    box(g, f"{name}Pane", (w - 0.06, 0.03, h - 0.06), (x, -0.035, z), window_mat(glow))
    if curtains and w > 0.2:
        cw = w * 0.2
        box(g, f"{name}CurL", (cw, 0.02, h * 0.8), (x - w * 0.3, -0.055, z), M("curtain_red"))
        box(g, f"{name}CurR", (cw, 0.02, h * 0.8), (x + w * 0.3, -0.055, z), M("curtain_cream"))
    box(g, f"{name}BarV", (0.022, 0.02, h - 0.06), (x, -0.06, z), M("frame"))
    box(g, f"{name}BarH", (w - 0.06, 0.02, 0.022), (x, -0.06, z), M("frame"))
    box(g, f"{name}Sill", (w + 0.06, 0.08, 0.035), (x, -0.04, z - h / 2 - 0.02), M("snow"))


def wreath(g, name, x, z, y=-0.075, size=1.0):
    torus_xz(g, f"{name}Ring", 0.085 * size, 0.026 * size, (x, y, z), M("pine_deep"))
    for i in range(5):
        a = -math.pi / 2 + i * math.tau / 5 + 0.3
        ico(g, f"{name}Berry{i}", 0.017 * size,
            (x + 0.085 * size * math.cos(a), y - 0.025, z + 0.085 * size * math.sin(a)), M("red"))
    box(g, f"{name}Bow", (0.07 * size, 0.03, 0.045 * size), (x, y - 0.03, z - 0.085 * size), M("red"))


def door(g, name, spec):
    d = spec["door"]
    x, w, h = d["x"], d["w"], d["h"]
    box(g, f"{name}Surround", (w + 0.1, 0.06, h + 0.08), (x, -0.02, h / 2), M("frame"))
    box(g, f"{name}Leaf", (w, 0.06, h - 0.02), (x, -0.045, (h - 0.02) / 2), mat(f"Door{spec['name']}", spec["door_color"]))
    box(g, f"{name}PanelA", (w * 0.6, 0.02, h * 0.25), (x, -0.08, h * 0.28), M("frame"))
    box(g, f"{name}Fan", (w - 0.06, 0.03, 0.12), (x, -0.05, h + 0.1), window_mat(spec["glow"]))
    box(g, f"{name}FanFrame", (w + 0.1, 0.05, 0.03), (x, -0.06, h + 0.18), M("frame"))
    ico(g, f"{name}Knob", 0.02, (x + w * 0.32, -0.085, h * 0.48), M("gold"))
    box(g, f"{name}Step", (w + 0.16, 0.14, 0.05), (x, -0.08, 0.025), M("stone_b"))
    wreath(g, f"{name}Wreath", x, h * 0.66, y=-0.09)


# ---------------------------------------------------------------------------
# Cinzel lettering. Cinzel's letters are built from overlapping outline
# pieces, and Blender's curve fill drops whole letters (the old BAKER sign
# lost its B). The two lines of the bakery sign were therefore turned into
# meshes ahead of time (glyph outlines read with fontTools, overlapping
# pieces united with shapely, triangulated) and saved in
# blender/sign_cinzel_bakery.json, so rebuilding needs only Blender.
# Coordinates are in font em units, centred on each line.
# ---------------------------------------------------------------------------

_BAKED_SIGNS: dict = {}


def baked_sign(line):
    if not _BAKED_SIGNS:
        with open(HERE / "sign_cinzel_bakery.json", encoding="utf-8") as fh:
            _BAKED_SIGNS.update(json.load(fh))
    return _BAKED_SIGNS[line]


def text_union(parent, name, body, loc, size, material, font_file=None, spacing=1.0):
    data = baked_sign(body)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x * size, y * size, 0.0) for x, y in data["verts"]], [], data["faces"])
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    back = [f for f in bm.faces if f.normal.z < 0]
    if back:
        bmesh.ops.reverse_faces(bm, faces=back)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth = False
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (math.pi / 2, 0, 0)
    parent_to(obj, parent)
    return obj


def sign_lines(spec):
    sign = spec["sign"]
    return list(sign) if isinstance(sign, (list, tuple)) else [sign]


def sign_text(g, name, spec, loc, size):
    """Lettering for a sign, one or two lines, centred on loc."""
    lines = sign_lines(spec)
    if spec.get("union_text"):
        make = text_union
    else:
        make = None
    n = len(lines)
    step = spec.get("line_step", size * 1.25)
    out = []
    for k, line in enumerate(lines):
        z = loc[2] + (n - 1) * step / 2 - k * step
        pos = (loc[0], loc[1], z)
        if make:
            out.append(make(g, f"{name}L{k}" if n > 1 else name, line, pos, size, M("sign_gold"), spec["font"],
                            spacing=spec.get("spacing", 1.0)))
        else:
            out.append(text(g, f"{name}L{k}" if n > 1 else name, line, pos, size, M("sign_gold"), spec["font"],
                            spacing=spec.get("spacing", 1.0)))
    return out


def fascia(g, name, spec, z, width):
    """The shop sign: dark board, gold rule top and bottom, raised gold lettering."""
    lines = len(sign_lines(spec))
    bh = 0.24 if lines == 1 else spec.get("board_h", 0.24 + 0.2 * (lines - 1))
    box(g, f"{name}Board", (width, 0.06, bh), (spec["sign_x"], -0.06, z), M("board"))
    box(g, f"{name}RuleT", (width + 0.04, 0.07, 0.022), (spec["sign_x"], -0.065, z + bh / 2 - 0.01), M("sign_gold"))
    box(g, f"{name}RuleB", (width + 0.04, 0.07, 0.022), (spec["sign_x"], -0.065, z - bh / 2 + 0.01), M("sign_gold"))
    sign_text(g, f"Sign{spec['name']}", spec, (spec["sign_x"], -0.092, z), spec["sign_size"])


def eave_lights(g, name, width, z, y=-0.08, step=0.16):
    colours = ["bulb_red", "bulb_gold", "bulb_green", "bulb_warm"]
    n = int(width / step)
    for i in range(n + 1):
        x = -width / 2 + i * width / n
        sag = 0.04 * math.sin(math.pi * ((i % 4) / 4.0))
        box(g, f"{name}Wire{i}", (width / n, 0.01, 0.01), (x + width / n / 2, y + 0.01, z - 0.02), M("iron")) if i < n else None
        ico(g, f"Bulb{name}{i:02d}", 0.032, (x, y, z - 0.05 - sag), M(colours[i % 4]))


def garland(g, name, x0, x1, z, y=-0.08):
    """A swag of pine with red bows, hung in three loops."""
    span = x1 - x0
    for loop in range(3):
        for k in range(5):
            t = (loop + (k + 0.5) / 5) / 3
            sag = 0.07 * math.sin(math.pi * ((k + 0.5) / 5))
            ico(g, f"{name}Pine{loop}{k}", 0.045, (x0 + span * t, y, z - sag), M("pine"), scale=(1.4, 0.9, 1.0))
        box(g, f"{name}Bow{loop}", (0.06, 0.03, 0.05), (x0 + span * loop / 3, y - 0.04, z), M("red"))
    box(g, f"{name}Bow3", (0.06, 0.03, 0.05), (x1, y - 0.04, z), M("red"))


def chimney(g, name, shop, idx, x, y, z_base, height, brick):
    box(g, f"{name}Stack", (0.24, 0.24, height), (x, y, z_base + height / 2), brick)
    box(g, f"{name}Band", (0.28, 0.28, 0.05), (x, y, z_base + height - 0.04), M("cream"))
    box(g, f"{name}Snow", (0.29, 0.29, 0.04), (x, y, z_base + height), M("snow"))
    cyl(g, f"{name}Pot", 0.05, 0.12, (x, y, z_base + height + 0.07), mat("ChimneyPot", "#8a4a32"), vertices=6)
    marker(f"Smoke_{shop}_{idx}", g, (x, y, z_base + height + 0.15))


def build_shop(spec, theta, island):
    name = spec["name"]
    g = new_empty(f"Shop{name}", polar(SHOP_FRONT_R, theta))
    g.rotation_euler.z = facing_out(theta)
    parent_to(g, island)

    w, h, D = spec["width"], spec["height"], SHOP_DEPTH
    brick = mat(f"Brick{name}", spec["brick"], 0.9)
    quoin = mat(f"Quoin{name}", spec["quoin"], 0.9)
    trim = mat(f"Trim{name}", spec["cornice"], 0.85)

    # Body, plinth and corner quoins (the quoins give each building a clear edge).
    box(g, f"{name}Body", (w, D, h), (0, D / 2, h / 2), brick)
    box(g, f"{name}Plinth", (w + 0.04, 0.06, 0.14), (0, -0.01, 0.07), quoin)
    for side in (-1, 1):
        for k in range(int(h / 0.22)):
            qw = 0.16 if k % 2 else 0.11
            box(g, f"{name}Quoin{side}{k}", (qw, 0.04, 0.17), (side * (w / 2 - qw / 2 + 0.01), -0.012, 0.2 + k * 0.22), quoin)
    # String course between the shop and the floor above.
    box(g, f"{name}Course", (w + 0.06, 0.08, 0.06), (0, -0.02, spec["course"]), trim)

    # Shop window: glowing pane set back, goods silhouetted in front of it.
    win = spec["win"]
    wx, ww, wh, wb = win["x"], win["w"], win["h"], win["bottom"]
    wc = wb + wh / 2
    box(g, f"{name}Riser", (ww + 0.08, 0.06, wb), (wx, -0.02, wb / 2), quoin)
    box(g, f"{name}ShopPane", (ww, 0.03, wh), (wx, 0.02, wc), window_mat(spec["glow"]))
    for side in (-1, 1):
        box(g, f"{name}Jamb{side}", (0.06, 0.08, wh + 0.04), (wx + side * (ww / 2 + 0.01), -0.03, wc), M("frame"))
    box(g, f"{name}Head", (ww + 0.1, 0.08, 0.05), (wx, -0.03, wb + wh + 0.02), M("frame"))
    box(g, f"{name}Sill", (ww + 0.14, 0.12, 0.04), (wx, -0.05, wb), M("snow"))
    for k in range(1, spec.get("mullions", 3)):
        box(g, f"{name}Mullion{k}", (0.025, 0.03, wh), (wx - ww / 2 + k * ww / spec.get("mullions", 3), -0.04, wc), M("frame"))
    box(g, f"{name}Transom", (ww, 0.03, 0.025), (wx, -0.04, wb + wh * 0.78), M("frame"))

    front = spec["front"]
    if front == "bow":
        # A cream bow window that pushes out onto the pavement.
        box(g, f"{name}BowBase", (ww + 0.16, 0.22, 0.1), (wx, -0.1, wb - 0.02), trim)
        box(g, f"{name}BowTop", (ww + 0.2, 0.26, 0.08), (wx, -0.11, wb + wh + 0.06), trim)
        box(g, f"{name}BowSnow", (ww + 0.22, 0.28, 0.04), (wx, -0.11, wb + wh + 0.12), M("snow"))
        for side in (-1, 1):
            box(g, f"{name}BowPost{side}", (0.06, 0.22, wh), (wx + side * (ww / 2 + 0.03), -0.1, wc), trim)
    elif front == "timber":
        for side in (-1, 1):
            box(g, f"{name}Pilaster{side}", (0.1, 0.12, wh + 0.3), (wx + side * (ww / 2 + 0.06), -0.05, wc + 0.05), M("dark_wood"))
        box(g, f"{name}Entab", (ww + 0.34, 0.12, 0.1), (wx, -0.05, wb + wh + 0.14), M("dark_wood"))
        cells = 6
        for k in range(cells):
            cx = wx - ww / 2 + (k + 0.5) * ww / cells
            box(g, f"{name}Cell{k}", (ww / cells - 0.03, 0.02, 0.012), (cx, -0.05, wb + wh * 0.89), M("frame"))
    elif front == "awning":
        y_top = wb + wh + 0.18
        span = ww + 0.3
        stripes = 7
        for k in range(stripes):
            col = mat("AwningRed", "#8e2a3a") if k % 2 else mat("AwningCream", "#f3e6d0")
            sx = wx - span / 2 + (k + 0.5) * span / stripes
            box(g, f"{name}Awn{k}", (span / stripes + 0.005, 0.42, 0.03), (sx, -0.2, y_top - 0.1), col, rot=(-0.45, 0, 0))
            box(g, f"{name}AwnFlap{k}", (span / stripes * 0.8, 0.02, 0.08), (sx, -0.39, y_top - 0.25), col)
        box(g, f"{name}AwnSnow", (span, 0.36, 0.03), (wx, -0.19, y_top - 0.07), M("snow"), rot=(-0.45, 0, 0))
    elif front == "crookedbow":
        # A bowed shop window set a little askew, like an old house that has
        # settled: three glass facets around a bay that juts onto the pavement,
        # packed with oddities.
        tilt = 0.06
        bg = new_empty(f"{name}Bow", (wx, 0.0, 0.0))
        bg.rotation_euler.z = -tilt
        parent_to(bg, g)
        facets = 3
        proj = 0.34
        bw_ = ww + 0.1
        # base and cap of the bay
        box(bg, f"{name}BowBase", (bw_ + 0.1, proj + 0.06, 0.12), (0, -proj / 2 + 0.02, wb - 0.04), trim)
        box(bg, f"{name}BowTop", (bw_ + 0.14, proj + 0.1, 0.08), (0, -proj / 2 + 0.02, wb + wh + 0.06), trim)
        box(bg, f"{name}BowSnow", (bw_ + 0.16, proj + 0.12, 0.035), (0, -proj / 2 + 0.02, wb + wh + 0.12), M("snow"))
        # three facets: left angled, middle flat, right angled
        fw = bw_ * 0.36
        plan = [(-1, 0.5), (0, 0.0), (1, -0.5)]
        for k, (side, ang) in enumerate(plan):
            fx = side * bw_ * 0.34
            fy = -proj if side == 0 else -proj * 0.62
            box(bg, f"{name}Facet{k}", (fw, 0.025, wh - 0.04), (fx, fy, wc), window_mat(spec["glow"]), rot=(0, 0, ang))
            for e in (-1, 1):
                px = fx + e * math.cos(ang) * fw / 2
                py = fy - e * math.sin(ang) * fw / 2
                box(bg, f"{name}FacetPost{k}{e}", (0.045, 0.05, wh), (px, py, wc), M("dark_wood"))
            box(bg, f"{name}FacetRail{k}", (fw, 0.03, 0.022), (fx, fy - 0.012, wb + wh * 0.3), M("dark_wood"))
        # oddities in the bow: a globe, a suit of armour, jars, a clock and
        # stacked books, standing in front of the glowing glass so they read
        # as dark shapes against the light, like the goods in the other shops.
        odd_y = -proj - 0.035
        base = wb + 0.03
        shelf = mat("OddShelf", "#5a3c26")
        box(bg, f"{name}OddShelf", (bw_ * 0.92, 0.12, 0.025), (0, odd_y + 0.04, base), shelf)
        ico(bg, f"{name}Globe", 0.1, (-0.5, odd_y, base + 0.17), mat("OddGlobe", "#3f6f8f"), sub=1)
        cyl(bg, f"{name}GlobeStand", 0.015, 0.07, (-0.5, odd_y, base + 0.04), M("gold"), vertices=6)
        steel = mat("OddSteel", "#7d848e")
        box(bg, f"{name}ArmourLegs", (0.1, 0.06, 0.1), (-0.22, odd_y, base + 0.05), steel)
        box(bg, f"{name}ArmourBody", (0.15, 0.07, 0.18), (-0.22, odd_y, base + 0.19), steel)
        box(bg, f"{name}ArmourHelm", (0.09, 0.07, 0.09), (-0.22, odd_y, base + 0.33), steel)
        for side in (-1, 1):
            box(bg, f"{name}ArmourArm{side}", (0.035, 0.05, 0.14), (-0.22 + side * 0.095, odd_y, base + 0.19), steel)
        for k, (jx, jh, col) in enumerate([(0.0, 0.14, "#4f7a3e"), (0.12, 0.1, "#9a6230"), (0.23, 0.18, "#7a3a5e")]):
            cyl(bg, f"{name}Jar{k}", 0.045, jh, (jx, odd_y, base + jh / 2), mat(f"OddJar{k}", col), vertices=6)
            cyl(bg, f"{name}JarLid{k}", 0.03, 0.02, (jx, odd_y, base + jh + 0.01), M("gold"), vertices=6)
        box(bg, f"{name}ClockCase", (0.17, 0.07, 0.46), (0.5, odd_y + 0.02, base + 0.23), M("dark_wood"))
        cyl(bg, f"{name}Clock", 0.065, 0.02, (0.5, odd_y - 0.025, base + 0.37), mat("OddClock", "#f1e3bd"),
            vertices=8, rot=(math.pi / 2, 0, 0))
        for k, (bw2, col) in enumerate([(0.2, "#8e2a3a"), (0.18, "#24304a"), (0.21, "#1f4a38")]):
            box(bg, f"{name}BookStack{k}", (bw2, 0.08, 0.035), (0.3, odd_y, base + 0.02 + k * 0.037),
                mat(f"OddBook{k}", col))

    elif front == "halftimber":
        # Half-timbering: dark oak beams across the plaster, and a wide arched
        # stable doorway beside the shop window, a hint of the stable.
        beam = M("dark_wood")
        top = spec["course"]
        for z in (top + 0.04, h - 0.08):
            box(g, f"{name}BeamH{int(z * 100)}", (w - 0.1, 0.03, 0.05), (0, -0.012, z), beam)
        for k, bx in enumerate([-w / 2 + 0.12, -0.45, 0.45, w / 2 - 0.12]):
            box(g, f"{name}BeamV{k}", (0.05, 0.03, h - top - 0.1), (bx, -0.012, (top + h) / 2), beam)
        for k, (bx, ang) in enumerate([(-0.95, 0.7), (-0.2, -0.7), (0.75, 0.7), (1.05, -0.7)]):
            box(g, f"{name}Brace{k}", (0.04, 0.03, 0.42), (bx, -0.014, h - 0.28), beam, rot=(0, ang, 0))
        # ground-floor timbers either side of the openings
        for k, bx in enumerate([-w / 2 + 0.08, w / 2 - 0.08]):
            box(g, f"{name}PostG{k}", (0.06, 0.03, top - 0.1), (bx, -0.012, (top - 0.1) / 2 + 0.05), beam)
        # stable doorway on the right: an arched opening of warm light with a
        # pair of half-open timber stable doors
        sx_, sw_, sh_ = 0.92, 0.5, 0.82
        box(g, f"{name}StableFrame", (sw_ + 0.1, 0.05, sh_ + 0.04), (sx_, -0.015, sh_ / 2), beam)
        box(g, f"{name}StableGlow", (sw_, 0.03, sh_ - 0.06), (sx_, -0.03, (sh_ - 0.06) / 2), window_mat("#ffb35c"))
        for k, inset in enumerate([0.16, 0.1, 0.05]):
            for side in (-1, 1):
                box(g, f"{name}StableArch{k}{side}", (inset, 0.05, 0.06),
                    (sx_ + side * (sw_ / 2 - inset / 2), -0.035, sh_ - 0.04 - k * 0.06), beam)
        box(g, f"{name}StableDoorL", (sw_ * 0.42, 0.03, 0.42), (sx_ - sw_ * 0.27, -0.05, 0.21),
            mat("StableDoor", "#6b4a2c"))
        box(g, f"{name}StableDoorR", (sw_ * 0.42, 0.03, 0.42), (sx_ + sw_ * 0.27, -0.05, 0.21),
            mat("StableDoor", "#6b4a2c"))
        box(g, f"{name}StableRail", (sw_, 0.035, 0.03), (sx_, -0.055, 0.42), beam)
        box(g, f"{name}Straw", (sw_ * 0.7, 0.16, 0.03), (sx_, -0.1, 0.015), mat("Straw", "#d8b25a"))
    elif front == "arch":
        # Stepped brick arch over the window, the way countdown-2 drew it.
        for k, inset in enumerate([0.24, 0.16, 0.1, 0.05]):
            z = wb + wh - 0.05 - k * 0.07
            for side in (-1, 1):
                box(g, f"{name}Arch{k}{side}", (inset, 0.05, 0.075), (wx + side * (ww / 2 - inset / 2), -0.01, z), brick)
        box(g, f"{name}Keystone", (0.1, 0.06, 0.12), (wx, -0.03, wb + wh + 0.04), trim)

    # Goods in the window.
    goods = spec["goods"]
    for k, (gx, gw, gh, col) in enumerate(goods):
        box(g, f"{name}Good{k}", (gw, 0.05, gh), (wx + gx, -0.005, wb + 0.03 + gh / 2), mat(f"Good{col.lstrip('#')}", col))
    door(g, f"{name}Door", spec)

    # Upstairs windows.
    for k, sx in enumerate(spec["sashes"]):
        sash(g, f"{name}Sash{k}", sx, spec["sash_z"], spec["sash_w"], spec["sash_h"], spec["glow"])

    # Sign.
    if spec.get("hang"):
        hx, hz = spec["hang"]
        bw = spec.get("hang_w", 0.56)
        bh = spec.get("hang_h", 0.36)
        box(g, f"{name}Bracket", (0.04, 0.42, 0.04), (hx, -0.2, hz + bh / 2 + 0.12), M("iron"))
        box(g, f"{name}BracketBrace", (0.03, 0.3, 0.03), (hx, -0.12, hz + bh / 2), M("iron"), rot=(0.7, 0, 0))
        for side in (-1, 1):
            box(g, f"{name}Chain{side}", (0.012, 0.012, 0.1), (hx + side * bw * 0.38, -0.38, hz + bh / 2 + 0.06), M("iron"))
        box(g, f"{name}HangBoard", (bw, 0.05, bh), (hx, -0.38, hz), M("board"))
        box(g, f"{name}HangRule", (bw + 0.04, 0.06, 0.03), (hx, -0.38, hz + bh / 2 - 0.01), M("sign_gold"))
        box(g, f"{name}HangRuleB", (bw + 0.04, 0.06, 0.03), (hx, -0.38, hz - bh / 2 + 0.01), M("sign_gold"))
        spec = dict(spec, sign_x=hx)
        sign_text(g, f"Sign{name}", spec, (hx, -0.412, hz), spec["sign_size"])
        # The other face of the hanging board, so it reads from behind as well.
        # (Two-line boards are read from the front; the back gets the same lines mirrored.)
        for k, obj in enumerate(sign_text(g, f"Sign{name}Back", spec, (hx, -0.348, hz), spec["sign_size"])):
            obj.rotation_euler = (math.pi / 2, 0, math.pi)
    else:
        fascia(g, f"{name}Fascia", spec, spec["sign_z"], spec["sign_w"])
    # Two-line sign boards hang lower, so the garland over the window is
    # dropped a little to keep every letter clear.
    gz = wb + wh + 0.02 - (0.1 if len(sign_lines(spec)) > 1 and not spec.get("hang") else 0.0)
    garland(g, f"{name}Garland", wx - ww / 2, wx + ww / 2, gz, y=-0.12 if front not in ("bow", "crookedbow") else -0.3)

    # Roof and chimneys.
    roof = spec["roof"]
    roof_mat = mat(f"Roof{name}", spec.get("roof_color", "#5a3a32"), 0.85)
    if roof == "gable":
        # Front-facing gable: the triangle of brick faces the street.
        prism(g, f"{name}Gable", w, D, 0.85, (0, D / 2, h), brick, ridge="y")
        slab_roof(g, f"{name}Roof", w, D, 0.85, (0, D / 2, h), roof_mat, M("snow"), ridge="y", overhang=0.1)
        box(g, f"{name}Cornice", (w + 0.12, 0.1, 0.08), (0, -0.02, h - 0.02), trim)
        box(g, f"{name}GableWin", (0.28, 0.05, 0.3), (0, -0.01, h + 0.3), M("frame"))
        box(g, f"{name}GableWinPane", (0.22, 0.03, 0.24), (0, -0.03, h + 0.3), window_mat(spec["glow"]))
        eave_lights(g, f"{name}Eave", w, h - 0.06)
        roof_top = h + 0.3
        stacks = [(x, D * 0.55) for x in spec["chimneys"]]
    elif roof == "stepped":
        # Flat roof hidden behind a Dutch crow-stepped parapet.
        box(g, f"{name}FlatRoof", (w, D, 0.08), (0, D / 2, h + 0.04), roof_mat)
        box(g, f"{name}FlatSnow", (w - 0.04, D - 0.04, 0.05), (0, D / 2, h + 0.1), M("snow"))
        box(g, f"{name}CorniceBand", (w + 0.08, 0.1, 0.1), (0, -0.02, h - 0.05), trim)
        steps = [(w, 0.22), (w * 0.72, 0.2), (w * 0.46, 0.2), (w * 0.22, 0.2)]
        z = h
        for k, (sw, sh) in enumerate(steps):
            box(g, f"{name}Step{k}", (sw, 0.18, sh), (0, 0.05, z + sh / 2), brick)
            box(g, f"{name}StepSnow{k}", (sw + 0.04, 0.22, 0.04), (0, 0.05, z + sh + 0.01), M("snow"))
            z += sh
        box(g, f"{name}StepWin", (0.2, 0.04, 0.22), (0, -0.05, h + 0.42), M("frame"))
        box(g, f"{name}StepWinPane", (0.15, 0.03, 0.17), (0, -0.065, h + 0.42), window_mat(spec["glow"]))
        eave_lights(g, f"{name}Eave", w, h - 0.12)
        roof_top = h + 0.12
        stacks = [(x, D * 0.6) for x in spec["chimneys"]]
    elif roof == "flat":
        box(g, f"{name}Cornice", (w + 0.16, 0.18, 0.1), (0, 0.0, h - 0.04), trim)
        box(g, f"{name}Parapet", (w + 0.04, D + 0.04, 0.16), (0, D / 2, h + 0.08), brick)
        box(g, f"{name}Coping", (w + 0.12, D + 0.12, 0.05), (0, D / 2, h + 0.18), trim)
        box(g, f"{name}FlatSnow", (w + 0.1, D + 0.1, 0.06), (0, D / 2, h + 0.23), M("snow"))
        for k in range(7):
            box(g, f"{name}Dentil{k}", (0.06, 0.06, 0.06), (-w / 2 + 0.2 + k * (w - 0.4) / 6, -0.07, h - 0.13), trim)
        eave_lights(g, f"{name}Eave", w, h - 0.14)
        roof_top = h + 0.2
        stacks = [(x, D * 0.5) for x in spec["chimneys"]]
    elif roof == "crooked":
        # A sagging, lopsided pitched roof with a crooked chimney.
        rg = new_empty(f"{name}RoofGroup", (0, 0, h))
        rg.rotation_euler.y = -0.06
        parent_to(rg, g)
        prism(rg, f"{name}RoofCore", w, D, 0.8, (0, D / 2, 0), brick, ridge="x")
        slab_roof(rg, f"{name}Roof", w, D, 0.8, (0, D / 2, 0), roof_mat, M("snow"), ridge="x", overhang=0.14)
        box(g, f"{name}Cornice", (w + 0.22, 0.16, 0.09), (0, -0.05, h - 0.03), trim, rot=(0, 0.05, 0))
        eave_lights(g, f"{name}Eave", w + 0.1, h - 0.08, y=-0.14)
        roof_top = h + 0.4
        stacks = [(x, D * 0.5) for x in spec["chimneys"]]
    else:  # "pitch": ridge across the front, with a dormer
        prism(g, f"{name}RoofCore", w, D, 0.8, (0, D / 2, h), brick, ridge="x")
        slab_roof(g, f"{name}Roof", w, D, 0.8, (0, D / 2, h), roof_mat, M("snow"), ridge="x", overhang=0.12)
        box(g, f"{name}Cornice", (w + 0.2, 0.16, 0.1), (0, -0.04, h - 0.03), trim)
        dg = new_empty(f"{name}Dormer", (spec["dormer_x"], 0.35, h))
        parent_to(dg, g)
        box(dg, f"{name}DormerBody", (0.42, 0.5, 0.42), (0, 0.1, 0.21), brick)
        box(dg, f"{name}DormerFrame", (0.26, 0.04, 0.24), (0, -0.16, 0.22), M("frame"))
        box(dg, f"{name}DormerPane", (0.2, 0.03, 0.18), (0, -0.18, 0.22), window_mat(spec["glow"]))
        prism(dg, f"{name}DormerRoof", 0.5, 0.56, 0.24, (0, 0.1, 0.42), roof_mat, ridge="y")
        prism(dg, f"{name}DormerSnow", 0.42, 0.5, 0.2, (0, 0.1, 0.47), M("snow"), ridge="y")
        eave_lights(g, f"{name}Eave", w + 0.1, h - 0.06, y=-0.14)
        roof_top = h + 0.4
        stacks = [(x, D * 0.5) for x in spec["chimneys"]]
    for k, (cx, cy) in enumerate(stacks):
        chimney(g, f"{name}Chimney{k}", name, k, cx, cy, roof_top - 0.2, 0.55 + 0.1 * (k % 2), brick)

    # A warm light spilling out of the shop window onto the pavement.
    marker(f"Glow_{name}", g, (wx, -0.45, 0.7))

    # Candy canes and a present or two by the door.
    dx = spec["door"]["x"]
    side = 1 if dx > wx else -1
    xmas.make_candy_cane(f"{name}Cane", (dx + side * (spec["door"]["w"] / 2 + 0.12), -0.18, 0.0),
                         g, M("red"), M("white"), hook_sign=-side)
    return g


SHOPS = [
    dict(
        name="Toys", sign=["Caleb Plummer,", "Toy Maker"], font="sancreek-400.ttf", sign_size=0.15, spacing=1.0,
        line_step=0.19, board_h=0.42,
        width=2.55, height=2.15, brick="#c45a3c", quoin="#9a4430", cornice="#f3e6d2",
        glow="#ffb067", door_color="#4a3018", door=dict(x=0.88, w=0.36, h=0.86),
        win=dict(x=-0.28, w=1.45, h=0.92, bottom=0.26), mullions=3, front="bow",
        course=1.36, sign_z=1.44, sign_w=1.7, sign_x=0.0,
        sashes=[-0.72, 0.0, 0.72], sash_z=1.82, sash_w=0.3, sash_h=0.34,
        roof="gable", roof_color="#4a2c28", chimneys=[-0.7, 0.75],
        goods=[(-0.55, 0.18, 0.22, "#1f8a4c"), (-0.32, 0.12, 0.34, "#f2c14b"), (-0.1, 0.2, 0.16, "#c4233a"),
               (0.12, 0.1, 0.4, "#2a6adf"), (0.34, 0.16, 0.24, "#f7f1e6"), (0.54, 0.14, 0.18, "#8e1534")],
    ),
    dict(
        name="Books", sign=["Mr. Brownlow's", "Books"], font="playfair-sc-700.ttf", sign_size=0.15, spacing=1.05,
        line_step=0.15, board_h=0.32,
        width=2.55, height=1.95, brick="#e4c8a4", quoin="#c4a888", cornice="#24304a",
        glow="#ffd7a1", door_color="#4a3018", door=dict(x=-0.9, w=0.36, h=0.88),
        win=dict(x=0.25, w=1.4, h=0.86, bottom=0.28), mullions=4, front="timber",
        course=1.38, sign_z=1.47, sign_w=1.55, sign_x=0.1,
        sashes=[-0.88, -0.44, 0.0, 0.44, 0.88], sash_z=1.8, sash_w=0.2, sash_h=0.24,
        roof="stepped", roof_color="#3a3a44", chimneys=[0.6],
        goods=[(-0.5, 0.06, 0.3, "#8e2a3a"), (-0.43, 0.06, 0.26, "#24304a"), (-0.36, 0.06, 0.32, "#1f4a38"),
               (-0.1, 0.32, 0.06, "#e7d3bc"), (-0.1, 0.28, 0.06, "#8e2a3a"), (0.18, 0.14, 0.2, "#2a6adf"),
               (0.4, 0.06, 0.28, "#f2c14b"), (0.47, 0.06, 0.34, "#8e2a3a")],
    ),
    dict(
        name="Bakery", sign=["Fezziwig's", "Bakery"], font="cinzel-700.ttf", sign_size=0.17, spacing=1.0,
        union_text=True, line_step=0.2, board_h=0.44,
        width=2.55, height=2.2, brick="#d48448", quoin="#b0602e", cornice="#e7d3bc",
        glow="#ffb15a", door_color="#4a2818", door=dict(x=0.78, w=0.42, h=0.92),
        win=dict(x=-0.38, w=1.0, h=0.92, bottom=0.26), mullions=2, front="arch",
        course=1.4, sign_z=1.42, sign_w=1.55, sign_x=-0.1,
        sashes=[-0.8, -0.18, 0.44], sash_z=1.78, sash_w=0.3, sash_h=0.38,
        roof="pitch", roof_color="#6a4030", chimneys=[-0.75, 0.8], dormer_x=-0.15,
        goods=[(-0.32, 0.18, 0.08, "#e0b172"), (-0.12, 0.14, 0.06, "#c4864a"), (0.08, 0.14, 0.18, "#fff6df"),
               (0.28, 0.1, 0.07, "#d7a05a"), (0.38, 0.08, 0.06, "#e8c090")],
    ),
    dict(
        name="Linen", sign=["Pumblechook & Co.,", "Linen Drapers"], font="pinyon-400.ttf", sign_size=0.27, spacing=1.0,
        line_step=0.2, board_h=0.44,
        width=2.55, height=1.8, brick="#8a8682", quoin="#6e6a66", cornice="#e7e0d4",
        glow="#ffc98a", door_color="#3a342c", door=dict(x=-0.9, w=0.38, h=0.84),
        win=dict(x=0.26, w=1.3, h=0.78, bottom=0.3), mullions=3, front="awning",
        course=1.36, sign_z=1.38, sign_w=1.75, sign_x=0.0,
        sashes=[-0.85, 0.85], sash_z=1.56, sash_w=0.26, sash_h=0.26,
        roof="flat", chimneys=[-0.4],
        goods=[(-0.45, 0.22, 0.12, "#f7f1e6"), (-0.45, 0.2, 0.2, "#d5e4f4"), (-0.15, 0.22, 0.16, "#f2c14b"),
               (0.12, 0.22, 0.22, "#f4e4ee"), (0.42, 0.14, 0.46, "#f7e6ef")],
    ),
    dict(
        # The Old Curiosity Shop: a crooked old house with a bowed shop window
        # crammed with oddities (a globe, a suit of armour, jars, clocks).
        name="Curiosity", sign=["The Old", "Curiosity Shop"], font="imfell-400.ttf", sign_size=0.19, spacing=1.0,
        line_step=0.21, board_h=0.46,
        width=2.55, height=2.05, brick="#6f5a48", quoin="#55432f", cornice="#cdbfa6",
        glow="#ffc27a", door_color="#2f4a3a", door=dict(x=0.86, w=0.36, h=0.84),
        win=dict(x=-0.3, w=1.4, h=0.86, bottom=0.28), mullions=4, front="crookedbow",
        course=1.34, sign_z=1.52, sign_w=1.7, sign_x=0.0,
        sashes=[-0.78, 0.72], sash_z=1.74, sash_w=0.28, sash_h=0.32,
        roof="crooked", roof_color="#3e3230", chimneys=[-0.85],
        goods=[],
    ),
    dict(
        # The Star & Manger Inn: half-timbered, with a hanging sign and a wide
        # arched stable doorway beside the front door.
        name="Inn", sign=["The Star &", "Manger Inn"], font="unifraktur-400.ttf", sign_size=0.2, spacing=1.0,
        line_step=0.22,
        width=2.55, height=2.1, brick="#e8dcc4", quoin="#5a3e2a", cornice="#5a3e2a",
        glow="#ffbe72", door_color="#5a2c22", door=dict(x=-0.92, w=0.34, h=0.86),
        win=dict(x=-0.15, w=0.72, h=0.8, bottom=0.28), mullions=2, front="halftimber",
        course=1.34, hang=(0.98, 1.5), hang_w=0.86, hang_h=0.56,
        sashes=[-0.8, -0.15, 0.55], sash_z=1.78, sash_w=0.28, sash_h=0.32,
        roof="pitch", roof_color="#4a3028", chimneys=[-0.8, 0.8], dormer_x=0.2,
        goods=[],
    ),
]

# Shops sit at these angles (radians, counter-clockwise from +X). The page's
# starting camera looks from about -45 degrees, so the toy shop greets you.
# Six buildings on the six points of a hexagon, 60 degrees apart, each facing
# outward. The toy shop still greets you from the starting camera (about -45
# degrees), and the bakery keeps the old baker's place at 135 degrees, so the
# chestnut cart outside it stays where it was.
_HEX0 = -math.pi / 4
SHOP_ANGLES = {
    "Toys": _HEX0,
    "Books": _HEX0 + math.pi / 3,
    "Curiosity": _HEX0 + 2 * math.pi / 3,
    "Bakery": _HEX0 + math.pi,
    "Inn": _HEX0 + 4 * math.pi / 3,
    "Linen": _HEX0 + 5 * math.pi / 3,
}


# ---------------------------------------------------------------------------
# Street furniture and decorations
# ---------------------------------------------------------------------------

def lamp_post(name, loc, island):
    g = new_empty(name, loc)
    parent_to(g, island)
    cyl(g, f"{name}Foot", 0.09, 0.12, (0, 0, 0.06), M("iron"), vertices=6)
    cyl(g, f"{name}Post", 0.035, 1.2, (0, 0, 0.66), M("iron"), vertices=6, taper=0.028)
    box(g, f"{name}Arms", (0.2, 0.03, 0.03), (0, 0, 1.18), M("iron"))
    box(g, f"{name}Base", (0.2, 0.2, 0.04), (0, 0, 1.24), M("iron"))
    cyl(g, f"{name}Glass", 0.085, 0.22, (0, 0, 1.37), M("lamp_glass"), vertices=4, taper=0.11)
    cyl(g, f"{name}Cap", 0.14, 0.1, (0, 0, 1.53), M("iron"), vertices=4, taper=0.02)
    cyl(g, f"{name}CapSnow", 0.11, 0.05, (0, 0, 1.57), M("snow"), vertices=4, taper=0.02)
    ico(g, f"{name}Finial", 0.025, (0, 0, 1.6), M("iron"))
    # A wreath on the post.
    for k in range(4):
        a = k * math.pi / 2
        ico(g, f"{name}Holly{k}", 0.04, (0.05 * math.cos(a), 0.05 * math.sin(a), 0.95), M("pine"), scale=(1, 1, 0.7))
    ico(g, f"{name}Berry", 0.025, (0.0, -0.07, 0.95), M("red"))
    marker(f"Glow_{name}", g, (0, 0, 1.37))
    return g


def snowy_pine(name, loc, height, island):
    root = isl.make_pine(name, loc, height, island, M("trunk"), M("pine"))
    s = height / 1.4
    trunk_h = height * 0.42
    lower_h, upper_h = height * 0.48, height * 0.42
    upper_z = trunk_h + lower_h * 0.55 + upper_h * 0.2
    # Snow caps on the cone tips.
    cyl(root, f"{name}Cap", 0.16 * s, upper_h * 0.36, (0, 0, upper_z + upper_h * 0.33), M("snow"), vertices=7, taper=0.0)
    cyl(root, f"{name}Skirt", 0.42 * s, 0.05, (0, 0, trunk_h + lower_h * 0.28 - lower_h * 0.4), M("snow"), vertices=7, taper=0.36 * s)
    return root


def snowy_round_tree(name, loc, height, island):
    root = isl.make_round_tree(name, loc, height, island, M("trunk"), mat("Evergreen", "#2f6b3a", 0.88))
    trunk_h = height * 0.45
    r = 0.38 * (height / 1.1)
    ico(root, f"{name}Snow", r * 0.78, (0, 0, trunk_h + r * 0.85), M("snow"), scale=(1.05, 1.05, 0.55))
    return root


def xmas_tree(name, loc, height, island, lights, topper=True):
    spots = [(0.3 + 0.06 * (i % 5), i * 2.39996) for i in range(int(lights * 0.8))]
    return xmas.make_christmas_tree(name, loc, height, island, xmas_mats(), spots, lights, topper=topper)


def presents(prefix, centre, island, count=4, spread=0.42):
    wraps = [("red", "gold"), ("green", "red"), ("gold", "red"), ("navy", "gold"), ("cream", "green"), ("blue", "cream")]
    for i in range(count):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(spread * 0.6, spread)
        size = (rng.uniform(0.14, 0.24), rng.uniform(0.12, 0.2), rng.uniform(0.1, 0.18))
        wrap, ribbon = wraps[(i + len(prefix)) % len(wraps)]
        xmas.make_present(f"{prefix}{i}", (centre[0] + r * math.cos(a), centre[1] + r * math.sin(a), 0.0),
                          size, rng.uniform(-0.6, 0.6), M(wrap), M(ribbon), island)


def bench(name, loc, yaw, island):
    g = new_empty(name, loc)
    g.rotation_euler.z = yaw
    parent_to(g, island)
    for k in range(3):
        box(g, f"{name}Slat{k}", (0.7, 0.05, 0.025), (0, -0.06 + k * 0.06, 0.24), M("wood"))
    box(g, f"{name}Back", (0.7, 0.025, 0.14), (0, 0.1, 0.36), M("wood"))
    for side in (-1, 1):
        box(g, f"{name}Leg{side}", (0.04, 0.2, 0.24), (side * 0.3, 0.0, 0.12), M("iron"))
    box(g, f"{name}Snow", (0.66, 0.16, 0.025), (0, 0, 0.265), M("snow"))


# ---------------------------------------------------------------------------
# People. Simple, chunky and standing still. The local front is -Y.
# ---------------------------------------------------------------------------

def person(name, loc, yaw, island, coat, legs="#2a2118", skin="skin", hat="top", hat_color=None,
           scarf=None, hair="hair_brown", scale=1.15, skirt=False, apron=False, prop=None, arms_up=False):
    g = new_empty(name, loc)
    g.rotation_euler.z = yaw
    g.scale = (scale, scale, scale)
    parent_to(g, island)
    coat_m = mat(f"Coat{coat.lstrip('#')}", coat, 0.85)
    legs_m = mat(f"Legs{legs.lstrip('#')}", legs, 0.85)
    if skirt:
        cyl(g, f"{name}Skirt", 0.13, 0.26, (0, 0, 0.13), coat_m, vertices=7, taper=0.095)
    else:
        for side in (-1, 1):
            box(g, f"{name}Leg{side}", (0.065, 0.07, 0.2), (side * 0.04, 0, 0.1), legs_m)
            box(g, f"{name}Shoe{side}", (0.07, 0.1, 0.04), (side * 0.04, -0.015, 0.02), M("ink"))
    cyl(g, f"{name}Coat", 0.11, 0.28, (0, 0, 0.33), coat_m, vertices=7, taper=0.085)
    for k in range(3):
        ico(g, f"{name}Button{k}", 0.011, (0, -0.1 + k * 0.004, 0.27 + k * 0.06), M("gold"))
    if apron:
        box(g, f"{name}Apron", (0.15, 0.02, 0.2), (0, -0.095, 0.3), mat("Apron", "#efe2c8"))
    if scarf:
        scarf_m = mat(f"Scarf{scarf.lstrip('#')}", scarf, 0.85)
        cyl(g, f"{name}Scarf", 0.075, 0.045, (0, 0, 0.49), scarf_m, vertices=7)
        box(g, f"{name}ScarfTail", (0.04, 0.02, 0.1), (0.04, -0.075, 0.43), scarf_m)
    # Arms.
    for side in (-1, 1):
        rot = (0.6 if arms_up and side > 0 else 0.05, side * 0.18, 0)
        box(g, f"{name}Arm{side}", (0.055, 0.06, 0.22), (side * 0.12, -0.01, 0.37), coat_m, rot=rot)
        ico(g, f"{name}Hand{side}", 0.026, (side * 0.135, -0.07 if arms_up and side > 0 else -0.02, 0.25 if not (arms_up and side > 0) else 0.32), M(skin))
    # Head.
    ico(g, f"{name}Head", 0.072, (0, 0, 0.58), M(skin), sub=1)
    for side in (-1, 1):
        box(g, f"{name}Eye{side}", (0.014, 0.01, 0.016), (side * 0.025, -0.068, 0.595), M("ink"))
    ico(g, f"{name}Nose", 0.012, (0, -0.072, 0.575), M(skin))
    ico(g, f"{name}Hair", 0.068, (0, 0.012, 0.61), M(hair), scale=(1.05, 1.0, 0.8))
    hat_m = mat(f"Hat{(hat_color or '#232326').lstrip('#')}", hat_color or "#232326", 0.8)
    if hat == "top":
        cyl(g, f"{name}Brim", 0.1, 0.014, (0, 0, 0.64), hat_m, vertices=8)
        cyl(g, f"{name}Crown", 0.06, 0.14, (0, 0, 0.71), hat_m, vertices=8, taper=0.064)
        cyl(g, f"{name}HatBand", 0.062, 0.02, (0, 0, 0.66), M("red") if scarf else M("ink"), vertices=8)
    elif hat == "bowler":
        cyl(g, f"{name}Brim", 0.09, 0.014, (0, 0, 0.635), hat_m, vertices=8)
        ico(g, f"{name}Crown", 0.06, (0, 0, 0.66), hat_m, scale=(1, 1, 0.8))
    elif hat == "bonnet":
        ico(g, f"{name}Bonnet", 0.085, (0, 0.02, 0.6), hat_m, scale=(1.05, 1.0, 1.05))
        box(g, f"{name}Ribbon", (0.04, 0.02, 0.04), (0, -0.065, 0.53), M("red"))
    elif hat == "cap":
        cyl(g, f"{name}Cap", 0.074, 0.05, (0, 0, 0.64), hat_m, vertices=8, taper=0.04)
        ico(g, f"{name}Pompom", 0.022, (0, 0, 0.68), M("white"))
    elif hat == "flat":
        cyl(g, f"{name}Cap", 0.075, 0.035, (0, 0.005, 0.635), hat_m, vertices=8)
        box(g, f"{name}Peak", (0.1, 0.06, 0.012), (0, -0.07, 0.625), hat_m)
    if prop == "present":
        xmas.make_present(f"{name}Gift", (0.0, -0.13, 0.26), (0.14, 0.1, 0.1), 0.0, M("green"), M("gold"), g)
    elif prop == "lamplighter":
        cyl(g, f"{name}Pole", 0.012, 1.1, (0.15, -0.03, 0.62), M("wood"), vertices=5)
        ico(g, f"{name}Wick", 0.02, (0.15, -0.03, 1.18), M("coals"))
    elif prop == "muff":
        cyl(g, f"{name}Muff", 0.05, 0.12, (0, -0.1, 0.3), mat("Fur", "#f2ead8"), vertices=7, rot=(0, math.pi / 2, 0))
    elif prop == "basket":
        box(g, f"{name}Basket", (0.14, 0.1, 0.08), (0.14, -0.04, 0.22), M("wood"))
        box(g, f"{name}Loaf", (0.1, 0.06, 0.04), (0.14, -0.04, 0.27), mat("Good" + "e0b172", "#e0b172"))
    elif prop == "chestnuts":
        cyl(g, f"{name}Cone", 0.035, 0.09, (0.13, -0.08, 0.33), mat("Paper", "#f7f1e4"), vertices=6, taper=0.012)
        ico(g, f"{name}Nuts", 0.03, (0.13, -0.08, 0.38), mat("Chestnut", "#8a5430"))
    elif prop == "scoop":
        box(g, f"{name}Scoop", (0.03, 0.12, 0.03), (0.13, -0.1, 0.33), M("iron"))
    return g


def chestnut_cart(loc, yaw, island):
    """The green chestnut barrow with gold trim, glowing brazier and striped canopy."""
    g = new_empty("ChestnutCart", loc)
    g.rotation_euler.z = yaw
    parent_to(g, island)
    green = mat("CartGreen", "#1f7a4d", 0.6)
    gold = mat("CartGold", "#f2c14b", 0.4)
    ink = M("ink")
    box(g, "CartChassis", (0.86, 0.4, 0.06), (0, 0, 0.22), ink)
    box(g, "CartBody", (0.78, 0.42, 0.28), (0, 0, 0.39), green)
    # Gold trim panel on the front.
    for z in (0.27, 0.51):
        box(g, f"CartTrimH{z}", (0.8, 0.02, 0.025), (0, -0.215, z), gold)
    for x in (-0.38, 0.0, 0.38):
        box(g, f"CartTrimV{x}", (0.025, 0.02, 0.24), (x, -0.215, 0.39), gold)
    for side in (-1, 1):
        w = cyl(g, f"CartWheel{side}", 0.15, 0.04, (side * 0.3, -0.24, 0.15), ink, vertices=10, rot=(math.pi / 2, 0, 0))
        cyl(g, f"CartHub{side}", 0.045, 0.05, (side * 0.3, -0.26, 0.15), gold, vertices=6, rot=(math.pi / 2, 0, 0))
        cyl(g, f"CartWheelB{side}", 0.15, 0.04, (side * 0.3, 0.24, 0.15), ink, vertices=10, rot=(math.pi / 2, 0, 0))
    box(g, "CartHandle", (0.5, 0.03, 0.03), (0.6, 0.0, 0.5), M("wood"), rot=(0, -0.35, 0))
    # Brazier with glowing coals and a little chimney pipe.
    box(g, "BrazierPan", (0.44, 0.26, 0.06), (0, 0.02, 0.56), ink)
    box(g, "BrazierRim", (0.46, 0.28, 0.02), (0, 0.02, 0.6), gold)
    box(g, "Coals", (0.38, 0.2, 0.03), (0, 0.02, 0.6), M("coals"))
    for k, (x, y) in enumerate([(-0.1, 0.0), (0.06, 0.05), (0.12, -0.04), (-0.02, -0.05)]):
        ico(g, f"Chestnut{k}", 0.025, (x, 0.02 + y, 0.625), mat("Chestnut", "#8a5430"))
    cyl(g, "CartPipe", 0.03, 0.42, (-0.3, 0.08, 0.8), ink, vertices=6)
    marker("Smoke_Cart_0", g, (-0.3, 0.08, 1.03))
    # Canopy pole and red/cream striped canopy with a snowy top.
    cyl(g, "CanopyPole", 0.02, 0.95, (0.28, 0.12, 0.98), ink, vertices=6)
    stripes = 7
    span = 1.05
    for k in range(stripes):
        col = mat("CanopyRed", "#c8323c") if k % 2 else mat("CanopyCream", "#f6efe0")
        x = -span / 2 + (k + 0.5) * span / stripes
        box(g, f"Canopy{k}", (span / stripes + 0.004, 0.68, 0.035), (x, 0.0, 1.45), col)
        box(g, f"CanopyValF{k}", (span / stripes * 0.8, 0.02, 0.08), (x, -0.34, 1.4), col)
        box(g, f"CanopyValB{k}", (span / stripes * 0.8, 0.02, 0.08), (x, 0.34, 1.4), col)
    box(g, "CanopySnow", (span * 0.9, 0.58, 0.04), (0, 0, 1.485), M("snow"))
    # Hot Chestnuts sign on the front, below the canopy.
    box(g, "CartSignBoard", (0.76, 0.03, 0.16), (0, -0.23, 0.72), ink)
    box(g, "CartSignFace", (0.7, 0.03, 0.12), (0, -0.245, 0.72), mat("SignCream", "#f3e2c0", 0.8))
    for z in (0.79, 0.65):
        box(g, f"CartSignRule{z}", (0.74, 0.02, 0.012), (0, -0.255, z), gold)
    box(g, "CartSignPostL", (0.025, 0.02, 0.14), (-0.36, -0.23, 0.6), ink)
    box(g, "CartSignPostR", (0.025, 0.02, 0.14), (0.36, -0.23, 0.6), ink)
    text(g, "SignChestnuts", "Hot Chestnuts", (0, -0.264, 0.718), 0.085, mat("SignInk", "#3a2418", 0.7),
         "imfell-400i.ttf")
    marker("Glow_Cart", g, (0, -0.1, 0.75))
    return g


# ---------------------------------------------------------------------------
# Merge static pieces by material (see MERGE_STATIC)
# ---------------------------------------------------------------------------

def in_group(obj, prefix):
    """True if obj or any of its parents has a name starting with prefix."""
    while obj is not None:
        if obj.name.startswith(prefix):
            return True
        obj = obj.parent
    return False


def merge_static(island):
    bpy.context.view_layer.update()
    keep_prefixes = ("Cloud",)
    buckets: dict[str, dict] = {}
    to_remove = []
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            continue
        top = obj
        while top.parent is not None:
            top = top.parent
        if top.name.startswith(keep_prefixes) or in_group(obj, "Walker") or in_group(obj, "BethlehemStar"):
            continue
        mw = obj.matrix_world.copy()
        mesh = obj.data
        flip = mw.determinant() < 0
        for poly in mesh.polygons:
            m = mesh.materials[poly.material_index] if mesh.materials else None
            key = m.name if m else "None"
            b = buckets.setdefault(key, {"mat": m, "verts": [], "faces": []})
            base = len(b["verts"])
            idx = list(poly.vertices)
            if flip:
                idx.reverse()
            for vi in idx:
                b["verts"].append(mw @ mesh.vertices[vi].co)
            b["faces"].append(list(range(base, base + len(idx))))
        to_remove.append(obj)
    for obj in to_remove:
        bpy.data.objects.remove(obj, do_unlink=True)

    # Keep the named markers, flattened under the Island with world positions.
    markers = []
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY" and obj.name.startswith(("Smoke_", "Glow_", "Look_")):
            markers.append((obj.name, obj.matrix_world.translation.copy()))
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY" and obj.name != "Island":
            top = obj
            while top.parent is not None:
                top = top.parent
            if not top.name.startswith(keep_prefixes) and not in_group(obj, "Walker") and not in_group(obj, "BethlehemStar"):
                bpy.data.objects.remove(obj, do_unlink=True)
    for name, pos in markers:
        e = new_empty(name, pos)
        e.empty_display_size = 0.1
        parent_to(e, island)

    for key, b in sorted(buckets.items()):
        # Weld nothing: flat shading wants split vertices anyway.
        mesh = bpy.data.meshes.new(f"V_{key}")
        mesh.from_pydata([tuple(v) for v in b["verts"]], [], b["faces"])
        mesh.update()
        if b["mat"]:
            mesh.materials.append(b["mat"])
        for p in mesh.polygons:
            p.use_smooth = False
        obj = bpy.data.objects.new(f"V_{key}", mesh)
        bpy.context.collection.objects.link(obj)
        parent_to(obj, island)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def snow_pile(name, loc, size, parent, spin=0.0):
    """A lumpy heap of cleared snow: a few squashed low-poly blobs."""
    g = new_empty(name, (loc[0], loc[1], 0.0))
    g.rotation_euler.z = spin
    parent_to(g, parent)
    blobs = [(0.0, 0.0, 0.42, 1.0, "snow"), (0.38, 0.1, 0.3, 0.7, "snow_shade"),
             (-0.34, -0.12, 0.27, 0.62, "snow_shade"), (0.1, -0.3, 0.22, 0.5, "snow")]
    for k, (bx, by, bz, sc, mname) in enumerate(blobs):
        ico(g, f"{name}Blob{k}", 0.5 * size * sc, (bx * size, by * size, bz * size * 0.75), M(mname), sub=1,
            scale=(1.25, 1.0, 0.85))
    return g


# ---------------------------------------------------------------------------
# The Star of Bethlehem, the topper of the town tree. It sits on the
# island's central axis, so it stays in the middle as the view turns. It is
# built facing the starting camera. The page turns it to face the camera,
# makes it twinkle and gives it a soft halo.
# ---------------------------------------------------------------------------

# Placed on the tip of the town tree. The tree is 4.2 tall and its top cone
# comes to a point at 0.92 * 4.2 = 3.864. The star's lowest point reaches down
# by BETHLEHEM_RADIUS, so the centre is set a little above the tip so the
# bottom point just meets the tip (the old topper sat the same way).
TOWN_TREE_TIP = 0.92 * 4.2
BETHLEHEM_RADIUS = 0.37
BETHLEHEM_Z = TOWN_TREE_TIP + BETHLEHEM_RADIUS - 0.10
BETHLEHEM_FACING = math.atan2(-5.1, 4.85)  # toward the starting camera (blender angle)


def bethlehem_star(parent):
    g = new_empty("BethlehemStar", (0, 0, BETHLEHEM_Z))
    g.rotation_euler.z = facing_out(BETHLEHEM_FACING)
    parent_to(g, parent)

    R = BETHLEHEM_RADIUS
    core = mat("BethlehemCore", "#fff4cf", 0.4, emission=3.2)
    bright = mat("BethlehemPoint", "#ffe49a", 0.4, emission=2.2)
    deep = mat("BethlehemShade", "#f2bf5a", 0.5, emission=1.2)

    # An eight-pointed star: four long points (up, down, left, right) and
    # four shorter diagonal ones. Each point is a four-sided pyramid that
    # rises to a ridge in the middle, which gives the faceted low-poly look.
    outline = []
    for k in range(16):
        a = math.pi / 2 + k * math.tau / 16
        if k % 2 == 0:
            r = R * (1.0 if k % 4 == 0 else 0.58)
        else:
            r = R * 0.26
        outline.append((r * math.cos(a), r * math.sin(a)))

    bm = bmesh.new()
    rim_f = [bm.verts.new((x, -0.03, z)) for x, z in outline]
    rim_b = [bm.verts.new((x, 0.03, z)) for x, z in outline]
    apex_f = bm.verts.new((0, -0.13, 0))
    apex_b = bm.verts.new((0, 0.09, 0))
    n = len(outline)
    mats = [bright, deep]
    for k in range(n):
        j = (k + 1) % n
        f = bm.faces.new((apex_f, rim_f[k], rim_f[j]))
        f.material_index = 0 if k % 2 == 0 else 1
        b = bm.faces.new((apex_b, rim_b[j], rim_b[k]))
        b.material_index = 1
        e = bm.faces.new((rim_f[k], rim_b[k], rim_b[j], rim_f[j]))
        e.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    star = object_from_bmesh("BethlehemStarBody", bm, bright)
    star.data.materials.append(deep)
    for poly in star.data.polygons:
        poly.use_smooth = False
    parent_to(star, g)

    # A small bright heart at the centre.
    ico(g, "BethlehemStarHeart", 0.075, (0, -0.1, 0), core, sub=1, scale=(1, 0.6, 1))
    return g


# ---------------------------------------------------------------------------
# The walker. One of the townsfolk (the gentleman) strolls around the circular
# sidewalk. His legs, arms and head hang from pivot empties so the page can
# swing them: a calm stride with a gentle bob and sway, and now and then a
# pause to look at something nearby. The page (main.js) drives it.
# All of his pivots are named Walker*, and merge_static leaves them alone.
# Local front is -Y, as for the other people.
# ---------------------------------------------------------------------------

WALKER_R = SIDEWALK_IN + 0.22


def walker(start_angle, island):
    loc = polar(WALKER_R, start_angle)
    root = new_empty("Walker", (loc[0], loc[1], 0.035))
    # Face along the sidewalk, counter-clockwise (tangent direction +90 deg).
    root.rotation_euler.z = facing_out(start_angle + math.pi / 2)
    root.scale = (1.15, 1.15, 1.15)
    parent_to(root, island)

    body = new_empty("WalkerBody", (0, 0, 0))
    parent_to(body, root)
    coat_m = mat("Coat3a3a44", "#3a3a44", 0.85)
    legs_m = mat("Legs1c1c22", "#1c1c22", 0.85)
    scarf_m = mat("Scarfc4233a", "#c4233a", 0.85)

    for side, tag in ((-1, "L"), (1, "R")):
        hip = new_empty(f"WalkerLeg{tag}", (side * 0.04, 0, 0.2))
        parent_to(hip, body)
        box(hip, f"WalkerLegMesh{tag}", (0.065, 0.07, 0.2), (0, 0, -0.1), legs_m)
        box(hip, f"WalkerShoe{tag}", (0.07, 0.1, 0.04), (0, -0.015, -0.18), M("ink"))
    cyl(body, "WalkerCoat", 0.11, 0.28, (0, 0, 0.33), coat_m, vertices=7, taper=0.085)
    for k in range(3):
        ico(body, f"WalkerButton{k}", 0.011, (0, -0.1 + k * 0.004, 0.27 + k * 0.06), M("gold"))
    cyl(body, "WalkerScarf", 0.075, 0.045, (0, 0, 0.49), scarf_m, vertices=7)
    box(body, "WalkerScarfTail", (0.04, 0.02, 0.1), (0.04, -0.075, 0.43), scarf_m)
    for side, tag in ((-1, "L"), (1, "R")):
        sh = new_empty(f"WalkerArm{tag}", (side * 0.12, -0.01, 0.45))
        parent_to(sh, body)
        box(sh, f"WalkerArmMesh{tag}", (0.055, 0.06, 0.22), (0, 0, -0.08), coat_m, rot=(0.05, side * 0.18, 0))
        ico(sh, f"WalkerHand{tag}", 0.026, (side * 0.015, -0.02, -0.2), M("skin2"))
    head = new_empty("WalkerHead", (0, 0, 0.52))
    parent_to(head, body)
    ico(head, "WalkerHeadMesh", 0.072, (0, 0, 0.06), M("skin2"), sub=1)
    for side in (-1, 1):
        box(head, f"WalkerEye{side}", (0.014, 0.01, 0.016), (side * 0.025, -0.068, 0.075), M("ink"))
    ico(head, "WalkerNose", 0.012, (0, -0.072, 0.055), M("skin2"))
    ico(head, "WalkerHair", 0.068, (0, 0.012, 0.09), M("hair_dark"), scale=(1.05, 1.0, 0.8))
    hat_m = mat("Hat232326", "#232326", 0.8)
    cyl(head, "WalkerBrim", 0.1, 0.014, (0, 0, 0.12), hat_m, vertices=8)
    cyl(head, "WalkerCrown", 0.06, 0.14, (0, 0, 0.19), hat_m, vertices=8, taper=0.064)
    cyl(head, "WalkerHatBand", 0.062, 0.02, (0, 0, 0.14), M("red"), vertices=8)
    return root


def walker_interests(island):
    """Empty markers naming things the walker may stop to look at. They sit
    at the thing itself; the page reads their positions."""
    spots = []
    for name, theta in SHOP_ANGLES.items():
        spots.append((f"Look_Shop_{name}", polar(SHOP_FRONT_R - 0.1, theta)))
    ca = SHOP_ANGLES["Bakery"] - 0.42
    spots.append(("Look_ChestnutCart", polar(3.3 + RING_SHIFT, ca)))
    spots.append(("Look_TownTree", (0.0, 0.0)))
    for k, (r, a) in enumerate([
        (5.3, _HEX0 + math.pi / 6 + 0.35),
        (5.2, _HEX0 + 3 * math.pi / 6 + 2.1),
        (5.35, _HEX0 + 9 * math.pi / 6 - 0.4),
    ]):
        spots.append((f"Look_SnowPile{k}", polar(r, a)))
    for name, loc in spots:
        e = new_empty(name, (loc[0], loc[1], 0.3))
        parent_to(e, island)


# ---------------------------------------------------------------------------
# December 11: Mary and Joseph travelling with a donkey, arriving at The
# Star & Manger Inn. Mary rides the donkey, wrapped in a blue mantle with a
# white veil; Joseph walks beside them on the outside, in a brown cloak,
# carrying a walking staff and leading the donkey by a short rope. Same
# chunky low-poly style as the townsfolk. Static: the group is merged with
# the rest. Local front (the way they travel) is -Y; Joseph stands at +X.
# ---------------------------------------------------------------------------

NATIVITY_SCALE = 1.25


def nativity_group(loc, yaw, island):
    g = new_empty("NativityJourney", loc)
    g.rotation_euler.z = yaw
    g.scale = (NATIVITY_SCALE, NATIVITY_SCALE, NATIVITY_SCALE)
    parent_to(g, island)
    hide = mat("DonkeyHide", "#a3978a", 0.9)
    hide_dark = mat("DonkeyDark", "#6e655c", 0.9)
    muzzle = mat("DonkeyMuzzle", "#d8ccba", 0.9)
    leather = mat("DonkeyLeather", "#4a301c", 0.85)
    blanket = mat("DonkeyBlanket", "#a8453a", 0.9)
    mary_blue = mat("MaryMantle", "#2f4f9a", 0.85)
    mary_robe = mat("MaryRobe", "#b8404a", 0.85)
    veil = mat("MaryVeil", "#f4efe4", 0.9)
    joseph_cloak = mat("JosephCloak", "#7a5230", 0.88)
    joseph_tunic = mat("JosephTunic", "#c9a46a", 0.88)
    beard = mat("JosephBeard", "#6a6258", 0.9)
    cloth = mat("JosephCloth", "#d8c8a8", 0.9)

    # --- The donkey (faces -Y). ---
    dx = -0.06
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(g, f"DonkeyLeg{sx}{sy}", (0.05, 0.055, 0.25), (dx + sx * 0.065, sy * 0.16, 0.125), hide_dark)
            box(g, f"DonkeyHoof{sx}{sy}", (0.055, 0.06, 0.035), (dx + sx * 0.065, sy * 0.16, 0.018), M("ink"))
    box(g, "DonkeyBody", (0.21, 0.46, 0.2), (dx, 0.0, 0.35), hide)
    ico(g, "DonkeyRump", 0.115, (dx, 0.2, 0.36), hide, scale=(0.95, 1.0, 0.95))
    ico(g, "DonkeyChest", 0.11, (dx, -0.19, 0.36), hide, scale=(0.95, 1.0, 1.0))
    box(g, "DonkeyBlanket", (0.25, 0.24, 0.025), (dx, 0.02, 0.462), blanket)
    box(g, "DonkeyNeck", (0.12, 0.12, 0.26), (dx, -0.27, 0.5), hide, rot=(-0.55, 0, 0))
    box(g, "DonkeyMane", (0.035, 0.1, 0.24), (dx, -0.225, 0.53), hide_dark, rot=(-0.55, 0, 0))
    box(g, "DonkeyHead", (0.115, 0.2, 0.12), (dx, -0.39, 0.6), hide, rot=(0.35, 0, 0))
    box(g, "DonkeyMuzzle", (0.095, 0.08, 0.085), (dx, -0.485, 0.565), muzzle, rot=(0.35, 0, 0))
    for sx in (-1, 1):
        box(g, f"DonkeyEar{sx}", (0.032, 0.028, 0.17), (dx + sx * 0.045, -0.335, 0.72), hide, rot=(-0.25, sx * 0.22, 0))
        box(g, f"DonkeyEye{sx}", (0.014, 0.012, 0.016), (dx + sx * 0.058, -0.41, 0.625), M("ink"))
    box(g, "DonkeyTail", (0.03, 0.03, 0.17), (dx, 0.31, 0.31), hide_dark, rot=(0.35, 0, 0))
    box(g, "DonkeyHalter", (0.125, 0.02, 0.025), (dx, -0.43, 0.62), leather, rot=(0.35, 0, 0))

    # --- Mary, seated on the donkey, facing the way they travel. ---
    cyl(g, "MaryRobe", 0.1, 0.2, (dx, 0.02, 0.52), mary_robe, vertices=7, taper=0.085)
    cyl(g, "MaryMantle", 0.1, 0.24, (dx, 0.03, 0.66), mary_blue, vertices=7, taper=0.07)
    ico(g, "MaryHead", 0.066, (dx, 0.0, 0.84), M("skin"), sub=1)
    ico(g, "MaryVeil", 0.08, (dx, 0.02, 0.855), veil, scale=(1.05, 1.05, 1.0))
    box(g, "MaryVeilBack", (0.13, 0.05, 0.16), (dx, 0.075, 0.77), veil)
    for sx in (-1, 1):
        box(g, f"MaryEye{sx}", (0.013, 0.01, 0.015), (dx + sx * 0.024, -0.062, 0.85), M("ink"))
    for sx in (-1, 1):
        box(g, f"MaryArm{sx}", (0.05, 0.06, 0.15), (dx + sx * 0.095, -0.03, 0.66), mary_blue, rot=(0.5, 0, 0))
        ico(g, f"MaryHand{sx}", 0.024, (dx + sx * 0.08, -0.1, 0.6), M("skin"))

    # --- Joseph, walking beside the donkey on the outside, leading it. ---
    jx = 0.31
    legs_m = mat("Legs3a2a1c", "#3a2a1c", 0.85)
    for side in (-1, 1):
        box(g, f"JosephLeg{side}", (0.065, 0.07, 0.2), (jx + side * 0.04, -0.12, 0.1), legs_m)
        box(g, f"JosephShoe{side}", (0.07, 0.1, 0.04), (jx + side * 0.04, -0.135, 0.02), M("ink"))
    cyl(g, "JosephTunic", 0.11, 0.34, (jx, -0.12, 0.36), joseph_tunic, vertices=7, taper=0.09)
    cyl(g, "JosephCloak", 0.125, 0.3, (jx, -0.105, 0.42), joseph_cloak, vertices=7, taper=0.1)
    box(g, "JosephSash", (0.2, 0.2, 0.035), (jx, -0.12, 0.4), leather)
    # Left arm (toward the donkey) reaches to hold the rope.
    box(g, "JosephArmL", (0.055, 0.06, 0.22), (jx - 0.12, -0.17, 0.43), joseph_cloak, rot=(0.55, -0.15, 0))
    ico(g, "JosephHandL", 0.026, (jx - 0.135, -0.26, 0.34), M("skin2"))
    # Right arm holds the staff.
    box(g, "JosephArmR", (0.055, 0.06, 0.22), (jx + 0.12, -0.14, 0.43), joseph_cloak, rot=(0.25, 0.18, 0))
    ico(g, "JosephHandR", 0.026, (jx + 0.14, -0.19, 0.33), M("skin2"))
    cyl(g, "JosephStaff", 0.013, 1.05, (jx + 0.15, -0.2, 0.525), M("wood"), vertices=5, rot=(0.08, 0, 0))
    ico(g, "JosephHead", 0.072, (jx, -0.12, 0.62), M("skin2"), sub=1)
    for side in (-1, 1):
        box(g, f"JosephEye{side}", (0.014, 0.01, 0.016), (jx + side * 0.025, -0.188, 0.635), M("ink"))
    ico(g, "JosephNose", 0.012, (jx, -0.192, 0.615), M("skin2"))
    ico(g, "JosephBeard", 0.055, (jx, -0.155, 0.575), beard, scale=(1.0, 0.8, 1.1))
    ico(g, "JosephHeadCloth", 0.08, (jx, -0.105, 0.665), cloth, scale=(1.05, 1.0, 0.75))
    box(g, "JosephClothBack", (0.12, 0.04, 0.12), (jx, -0.045, 0.6), cloth)

    # Rope from Joseph's left hand to the donkey's halter.
    a = Vector((jx - 0.135, -0.26, 0.34))
    b = Vector((dx + 0.05, -0.44, 0.61))
    d = b - a
    rope = box(g, "DonkeyRope", (0.014, d.length, 0.014), tuple((a + b) / 2), leather)
    rope.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
    return g


# ---------------------------------------------------------------------------
# December 12: the innkeeper of The Star & Manger Inn, standing on his
# doorstep with a lit lantern held up in one hand and a "No Room" board held
# up in the other, turning Mary and Joseph away. Local front is -Y. He stands
# close to the door because the walker's loop passes just outside the doorstep,
# so the lantern and the board are held up high rather than out in front.
# ---------------------------------------------------------------------------

INNKEEPER_SCALE = 1.2
INNKEEPER_LOCAL = (-0.92, -0.13)  # in the inn's frame: centred on its front door, on the step
INNKEEPER_TURN = -0.3  # radians, turned from facing straight out toward Mary and Joseph


def innkeeper(loc, yaw, island):
    g = new_empty("Innkeeper", loc)
    g.rotation_euler.z = yaw
    g.scale = (INNKEEPER_SCALE, INNKEEPER_SCALE, INNKEEPER_SCALE)
    parent_to(g, island)
    coat = mat("InnkeeperCoat", "#6b2a24", 0.85)
    waistcoat = mat("InnkeeperWaistcoat", "#d8b25a", 0.8)
    legs_m = mat("Legs3a2a1c", "#3a2a1c", 0.85)
    cap_m = mat("InnkeeperCap", "#2e4a3a", 0.85)
    iron = M("iron")

    def stick(name, a, b, thick, material):
        a, b = Vector(a), Vector(b)
        d = b - a
        o = box(g, name, (thick, thick, d.length), tuple((a + b) / 2), material)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        return o

    for side in (-1, 1):
        box(g, f"InnkeeperLeg{side}", (0.065, 0.07, 0.2), (side * 0.04, 0, 0.1), legs_m)
        box(g, f"InnkeeperShoe{side}", (0.07, 0.1, 0.04), (side * 0.04, -0.015, 0.02), M("ink"))
    cyl(g, "InnkeeperCoat", 0.115, 0.3, (0, 0, 0.34), coat, vertices=7, taper=0.095)
    box(g, "InnkeeperWaistcoat", (0.1, 0.02, 0.17), (0, -0.098, 0.37), waistcoat)
    for k in range(3):
        ico(g, f"InnkeeperButton{k}", 0.009, (0, -0.11, 0.31 + k * 0.055), M("ink"))
    box(g, "InnkeeperApron", (0.16, 0.02, 0.2), (0, -0.1, 0.22), mat("InnkeeperApronCloth", "#e6dcc4", 0.9))

    # Left arm (-X) raised out to the side, holding the lantern up.
    stick("InnkeeperArmL", (-0.11, -0.01, 0.45), (-0.2, -0.04, 0.6), 0.055, coat)
    ico(g, "InnkeeperHandL", 0.026, (-0.205, -0.045, 0.615), M("skin2"))
    lx, ly = -0.215, -0.05
    box(g, "InnkeeperLanternRing", (0.012, 0.012, 0.045), (lx, ly, 0.6), iron)
    cyl(g, "InnkeeperLanternCap", 0.055, 0.025, (lx, ly, 0.57), iron, vertices=6, taper=0.03)
    cyl(g, "InnkeeperLanternGlass", 0.045, 0.09, (lx, ly, 0.512), M("lamp_glass"), vertices=6)
    for k in range(3):
        a = k * math.tau / 3 + 0.5
        box(g, f"InnkeeperLanternBar{k}", (0.01, 0.01, 0.095), (lx + 0.043 * math.cos(a), ly + 0.043 * math.sin(a), 0.512), iron)
    cyl(g, "InnkeeperLanternBase", 0.052, 0.02, (lx, ly, 0.457), iron, vertices=6)

    # Right arm (+X) raised, holding the "No Room" board up beside his head.
    stick("InnkeeperArmR", (0.11, -0.01, 0.45), (0.19, -0.04, 0.64), 0.055, coat)
    ico(g, "InnkeeperHandR", 0.026, (0.195, -0.045, 0.655), M("skin2"))
    sx, sy, sz = 0.2, -0.055, 0.8
    bw, bh = 0.3, 0.25
    box(g, "InnkeeperSignBoard", (bw, 0.025, bh), (sx, sy, sz), M("board"))
    for zz in (sz + bh / 2 - 0.011, sz - bh / 2 + 0.011):
        box(g, f"InnkeeperSignRule{zz:.2f}", (bw + 0.02, 0.03, 0.013), (sx, sy - 0.002, zz), M("sign_gold"))
    step = 0.095
    for k, line in enumerate(("NO", "ROOM")):
        t = text(g, f"InnkeeperSignText{k}", line, (sx, sy - 0.017, sz + step / 2 - k * step), 0.088,
                 M("sign_gold"), "cinzel-700.ttf")

    # Head, balding, with side whiskers and a green nightcap.
    ico(g, "InnkeeperHead", 0.074, (0, 0, 0.585), M("skin2"), sub=1)
    for side in (-1, 1):
        box(g, f"InnkeeperEye{side}", (0.014, 0.01, 0.016), (side * 0.026, -0.069, 0.6), M("ink"))
        box(g, f"InnkeeperWhisker{side}", (0.025, 0.05, 0.06), (side * 0.066, -0.02, 0.565), M("hair_brown"))
    ico(g, "InnkeeperNose", 0.016, (0, -0.076, 0.578), M("skin2"))
    ico(g, "InnkeeperHair", 0.07, (0, 0.015, 0.6), M("hair_brown"), scale=(1.05, 1.0, 0.7))
    cyl(g, "InnkeeperCapBrim", 0.08, 0.03, (0, 0, 0.645), cap_m, vertices=8)
    cyl(g, "InnkeeperCap", 0.072, 0.13, (0, 0.03, 0.71), cap_m, vertices=8, taper=0.025, rot=(-0.45, 0, 0))
    ico(g, "InnkeeperCapPompom", 0.028, (0, 0.075, 0.765), M("cream"))
    return g

# ---------------------------------------------------------------------------
# December 13: shepherds with their sheep, keeping watch on the outer snow
# behind the bench outside Fezziwig's Bakery, away from the inn. Two
# shepherds in long robes and head cloths, each with a crook, and three
# sheep. Local front is -Y (facing outward).
# ---------------------------------------------------------------------------

SHEPHERDS_SCALE = 1.2
SHEPHERDS_ANGLE = math.radians(146.0)
SHEPHERDS_R = 5.40


def shepherds(loc, yaw, island):
    g = new_empty("Shepherds", loc)
    g.rotation_euler.z = yaw
    g.scale = (SHEPHERDS_SCALE, SHEPHERDS_SCALE, SHEPHERDS_SCALE)
    parent_to(g, island)
    wool = mat("SheepWool", "#f3efe4", 0.95)
    sheep_dark = mat("SheepDark", "#3b3330", 0.9)
    wood = M("wood")
    leather = mat("DonkeyLeather", "#4a301c", 0.85)

    def shepherd(tag, x, y, robe_c, cloak_c, cloth_c, skin, beard_c, staff_side, turn):
        s = new_empty(f"{tag}", (x, y, 0))
        s.rotation_euler.z = turn
        parent_to(s, g)
        robe = mat(f"{tag}Robe", robe_c, 0.88)
        cloak = mat(f"{tag}Cloak", cloak_c, 0.9)
        cloth = mat(f"{tag}Cloth", cloth_c, 0.9)
        beard = mat(f"{tag}Beard", beard_c, 0.9)
        for side in (-1, 1):
            box(s, f"{tag}Shoe{side}", (0.065, 0.1, 0.035), (side * 0.04, -0.015, 0.018), M("ink"))
        cyl(s, f"{tag}Robe", 0.125, 0.42, (0, 0, 0.22), robe, vertices=7, taper=0.09)
        # cloak over the shoulders, hanging down the back
        cyl(s, f"{tag}Cloak", 0.13, 0.3, (0, 0.02, 0.36), cloak, vertices=7, taper=0.105)
        box(s, f"{tag}Belt", (0.19, 0.19, 0.03), (0, 0, 0.33), leather)
        # arms
        box(s, f"{tag}ArmL", (0.05, 0.055, 0.21), (-0.115, -0.02, 0.38), cloak, rot=(0.2, -0.12, 0))
        box(s, f"{tag}ArmR", (0.05, 0.055, 0.21), (0.115, -0.02, 0.38), cloak, rot=(0.2, 0.12, 0))
        hx = staff_side * 0.14
        ico(s, f"{tag}HandStaff", 0.025, (hx, -0.06, 0.33), M(skin))
        ico(s, f"{tag}HandOther", 0.025, (-hx, -0.05, 0.28), M(skin))
        # crook: straight shaft with a hooked top
        cyl(s, f"{tag}Staff", 0.013, 1.08, (hx, -0.065, 0.54), wood, vertices=5)
        box(s, f"{tag}CrookTop", (0.085, 0.024, 0.024), (hx - staff_side * 0.035, -0.065, 1.075), wood)
        box(s, f"{tag}CrookTip", (0.024, 0.024, 0.075), (hx - staff_side * 0.07, -0.065, 1.035), wood)
        # head, beard, head cloth with a band
        ico(s, f"{tag}Head", 0.07, (0, 0, 0.585), M(skin), sub=1)
        for side in (-1, 1):
            box(s, f"{tag}Eye{side}", (0.014, 0.01, 0.016), (side * 0.025, -0.066, 0.6), M("ink"))
        ico(s, f"{tag}Nose", 0.012, (0, -0.071, 0.58), M(skin))
        ico(s, f"{tag}Beard", 0.046, (0, -0.04, 0.525), beard, scale=(1.0, 0.75, 0.95))
        ico(s, f"{tag}HeadCloth", 0.08, (0, 0.012, 0.625), cloth, scale=(1.05, 1.0, 0.8))
        box(s, f"{tag}ClothBack", (0.125, 0.04, 0.13), (0, 0.065, 0.56), cloth)
        for side in (-1, 1):
            box(s, f"{tag}ClothSide{side}", (0.026, 0.06, 0.12), (side * 0.066, 0.05, 0.555), cloth)
        cyl(s, f"{tag}HeadBand", 0.081, 0.018, (0, 0.005, 0.625), leather, vertices=8)
        return s

    def sheep(tag, x, y, turn, scale=1.0, head_down=False):
        s = new_empty(tag, (x, y, 0))
        s.rotation_euler.z = turn
        s.scale = (scale, scale, scale)
        parent_to(s, g)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(s, f"{tag}Leg{sx}{sy}", (0.035, 0.035, 0.13), (sx * 0.055, sy * 0.09, 0.065), sheep_dark)
        ico(s, f"{tag}Body", 0.13, (0, 0.0, 0.21), wool, sub=1, scale=(1.0, 1.45, 0.9))
        ico(s, f"{tag}WoolTop", 0.09, (0, 0.02, 0.29), wool, scale=(1.1, 1.4, 0.7))
        ico(s, f"{tag}Tail", 0.04, (0, 0.19, 0.2), wool)
        if head_down:
            box(s, f"{tag}Neck", (0.06, 0.06, 0.1), (0, -0.19, 0.17), sheep_dark, rot=(0.6, 0, 0))
            box(s, f"{tag}Head", (0.075, 0.12, 0.07), (0, -0.25, 0.1), sheep_dark, rot=(0.5, 0, 0))
        else:
            box(s, f"{tag}Neck", (0.065, 0.07, 0.11), (0, -0.17, 0.26), wool, rot=(-0.5, 0, 0))
            box(s, f"{tag}Head", (0.075, 0.13, 0.075), (0, -0.235, 0.31), sheep_dark, rot=(0.25, 0, 0))
            ico(s, f"{tag}Forelock", 0.045, (0, -0.2, 0.35), wool, scale=(1.1, 1.0, 0.7))
            for sx in (-1, 1):
                box(s, f"{tag}Ear{sx}", (0.055, 0.025, 0.022), (sx * 0.058, -0.215, 0.33), sheep_dark, rot=(0, sx * 0.3, 0))
        return s

    shepherd("ShepherdA", -0.5, 0.08, "#8a5a34", "#5a3a22", "#d8c8a8", "skin2", "#4a3a2c", -1, 0.25)
    shepherd("ShepherdB", 0.52, 0.02, "#5d6b4a", "#7a4a3a", "#e6dcc4", "skin3", "#6a6258", 1, -0.3)
    sheep("Sheep1", -0.12, -0.2, 0.35)
    sheep("Sheep2", 0.22, 0.0, -0.7, 0.9)
    sheep("Sheep3", -0.1, 0.24, 1.15, 0.72, head_down=True)
    return g


# ---------------------------------------------------------------------------
# December 14: an angel choir singing in the sky beside the Star of
# Bethlehem. Three angels in pale robes, with gold halos, feathered wings and
# open songbooks held up in front of them, mouths open in song. The middle
# angel sings a little higher than the two beside it. They hover well above
# the roofs, so nothing of them is near the walker's path. Local front is -Y,
# turned toward the starting camera like the star.
# ---------------------------------------------------------------------------

CHOIR_SCALE = 1.3
CHOIR_U = (-1.2, 0.0, 1.2)  # offsets along the screen-horizontal axis, left to right
CHOIR_V = (0.55, 1.3, 0.55)  # offsets toward the starting camera (in front of the star)
CHOIR_Z = (3.62, 2.95, 3.62)  # height of each angel's feet


def choir_cloud(parent, name, loc, size):
    """A small low-poly cloud for an angel to stand on (same look as the sky clouds)."""
    m = mat("Cloud", "#9aa3c4", 0.95, 0.35)
    c = new_empty(name, loc)
    parent_to(c, parent)
    for k, (dx, dy, dz, s) in enumerate([(0, 0, 0, 1.0), (-0.55, 0.05, -0.08, 0.7), (0.55, -0.05, -0.06, 0.72),
                                        (-0.25, -0.2, 0.12, 0.62), (0.28, 0.18, 0.1, 0.6)]):
        ico(c, f"{name}Puff{k}", 0.32 * size * s, (dx * size, dy * size, dz * size), m, sub=1, scale=(1.25, 0.9, 0.62))
    return c


def angel_choir(island):
    g = new_empty("AngelChoir", (0, 0, 0))
    parent_to(g, island)
    robe_m = mat("AngelRobe", "#f6f1e6", 0.85, emission=0.22)
    robe_shade = mat("AngelRobeShade", "#d9d3ea", 0.85, emission=0.18)
    wing_m = mat("AngelWing", "#fbf8f0", 0.8, emission=0.3)
    wing_shade = mat("AngelWingShade", "#d6dcf0", 0.8, emission=0.22)
    halo_m = mat("AngelHalo", "#ffd76a", 0.4, emission=1.8)
    sash_m = mat("AngelSash", "#e2b94f", 0.6, emission=0.25)
    book_m = mat("AngelBook", "#7a2a2e", 0.8)
    page_m = mat("AngelPage", "#fffaf0", 0.8, emission=0.3)
    mouth_m = mat("AngelMouth", "#5a1e22", 0.8)
    skins = [mat("AngelSkinA", "#f1c9a5", 0.8, emission=0.45),
             mat("AngelSkinB", "#c98f66", 0.8, emission=0.45),
             mat("AngelSkinC", "#e8b48e", 0.8, emission=0.45)]
    hairs = [M("hair_brown"), mat("AngelHairDark", "#2a1c14", 0.85), mat("AngelHairGold", "#d9a441", 0.8)]

    cam_a = BETHLEHEM_FACING
    ux, uy = -math.sin(cam_a), math.cos(cam_a)  # screen-horizontal, to the right
    vx, vy = math.cos(cam_a), math.sin(cam_a)  # toward the starting camera

    def stick(p, name, a, b, thick, material):
        a, b = Vector(a), Vector(b)
        d = b - a
        o = box(p, name, (thick, thick, d.length), tuple((a + b) / 2), material)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        return o

    def wing(p, tag, side):
        # three feather slabs fanned up and out behind the shoulder
        for k, (ln, ang, dy) in enumerate([(0.34, 62, 0.0), (0.30, 34, 0.012), (0.24, 8, 0.024)]):
            a = math.radians(ang)
            cx = side * (0.1 + 0.5 * ln * math.cos(a) * 0.9)
            cz = 0.43 + 0.5 * ln * math.sin(a)
            box(p, f"{tag}Wing{side}{k}", (ln, 0.022, 0.085 - 0.012 * k), (cx, 0.1 + dy, cz),
                wing_m if k != 1 else wing_shade, rot=(0, -side * a, 0))

    def angel(tag, u, v, z, skin, hair, turn):
        a = new_empty(tag, (u * ux + v * vx, u * uy + v * vy, z))
        a.rotation_euler.z = facing_out(cam_a) + turn
        a.scale = (CHOIR_SCALE, CHOIR_SCALE, CHOIR_SCALE)
        parent_to(a, g)
        # robe, widening to the hem, with a gold sash
        cyl(a, f"{tag}Robe", 0.135, 0.46, (0, 0, 0.23), robe_m, vertices=8, taper=0.085)
        cyl(a, f"{tag}Hem", 0.14, 0.035, (0, 0, 0.018), robe_shade, vertices=8, taper=0.135)
        cyl(a, f"{tag}Sash", 0.1, 0.035, (0, 0, 0.35), sash_m, vertices=8)
        box(a, f"{tag}SashEnd", (0.03, 0.015, 0.12), (0.035, -0.098, 0.29), sash_m)
        # shoulders
        ico(a, f"{tag}Shoulders", 0.1, (0, 0, 0.43), robe_m, sub=1, scale=(1.15, 0.9, 0.7))
        wing(a, tag, -1)
        wing(a, tag, 1)
        # arms bent forward, holding the songbook up in front of the chest
        for side in (-1, 1):
            stick(a, f"{tag}UpperArm{side}", (side * 0.105, -0.01, 0.42), (side * 0.115, -0.1, 0.33), 0.05, robe_m)
            stick(a, f"{tag}ForeArm{side}", (side * 0.115, -0.1, 0.33), (side * 0.06, -0.17, 0.36), 0.045, robe_m)
            ico(a, f"{tag}Hand{side}", 0.024, (side * 0.065, -0.185, 0.365), skin)
        # open songbook, tilted up toward the face
        for side in (-1, 1):
            box(a, f"{tag}BookCover{side}", (0.105, 0.012, 0.13), (side * 0.052, -0.2, 0.385), book_m,
                rot=(0.35, side * 0.18, 0))
            box(a, f"{tag}BookPage{side}", (0.095, 0.008, 0.12), (side * 0.049, -0.209, 0.388), page_m,
                rot=(0.35, side * 0.18, 0))
        # head, hair, face: eyes and an open singing mouth
        ico(a, f"{tag}Head", 0.074, (0, 0, 0.555), skin, sub=1)
        ico(a, f"{tag}Hair", 0.08, (0, 0.014, 0.575), hair, scale=(1.04, 1.0, 0.82))
        box(a, f"{tag}HairBack", (0.13, 0.05, 0.12), (0, 0.055, 0.525), hair)
        for side in (-1, 1):
            box(a, f"{tag}HairSide{side}", (0.025, 0.055, 0.1), (side * 0.066, 0.03, 0.53), hair)
            box(a, f"{tag}Eye{side}", (0.015, 0.01, 0.018), (side * 0.027, -0.068, 0.568), M("ink"))
        ico(a, f"{tag}Nose", 0.012, (0, -0.074, 0.55), skin)
        ico(a, f"{tag}Mouth", 0.017, (0, -0.069, 0.526), mouth_m, scale=(0.8, 0.5, 1.15))
        # gold halo, floating flat above the head
        halo = torus_xz(a, f"{tag}Halo", 0.078, 0.013, (0, 0.01, 0.69), halo_m, seg=14, mseg=5)
        halo.rotation_euler.x = math.pi / 2
        return a

    angel("AngelLeft", CHOIR_U[0], CHOIR_V[0], CHOIR_Z[0], skins[0], hairs[0], 0.18)
    angel("AngelMiddle", CHOIR_U[1], CHOIR_V[1], CHOIR_Z[1], skins[1], hairs[1], 0.0)
    angel("AngelRight", CHOIR_U[2], CHOIR_V[2], CHOIR_Z[2], skins[2], hairs[2], -0.18)
    return g


# ---------------------------------------------------------------------------
# December 15: the three wise men with their camels and gifts, on the outer
# snow. Three robed kings, each with a crown and a gift held out in front
# (gold, frankincense and myrrh), and camels with saddle blankets standing
# behind them. Local front is -Y, turned to face outward like the shepherds.
# ---------------------------------------------------------------------------

WISE_SCALE = 1.0
WISE_ANGLE = math.radians(25.0)
WISE_R = 5.53


def wise_men(loc, yaw, island):
    g = new_empty("WiseMen", loc)
    g.rotation_euler.z = yaw
    g.scale = (WISE_SCALE, WISE_SCALE, WISE_SCALE)
    parent_to(g, island)
    gold = M("gold")
    leather = mat("DonkeyLeather", "#4a301c", 0.85)
    camel_c = mat("CamelHide", "#c49a62", 0.9)
    camel_dark = mat("CamelDark", "#9a7444", 0.9)
    camel_muzzle = mat("CamelMuzzle", "#dcc39a", 0.9)
    incense = mat("IncenseBox", "#8a5a2a", 0.7)
    myrrh = mat("MyrrhJar", "#4f7a6a", 0.6)

    def king(tag, x, y, robe_c, cloak_c, skin, beard_c, crown_kind, gift, turn):
        s = new_empty(tag, (x, y, 0))
        s.rotation_euler.z = turn
        parent_to(s, g)
        robe = mat(f"{tag}Robe", robe_c, 0.88)
        cloak = mat(f"{tag}Cloak", cloak_c, 0.9)
        beard = mat(f"{tag}Beard", beard_c, 0.9)
        for side in (-1, 1):
            box(s, f"{tag}Shoe{side}", (0.065, 0.1, 0.035), (side * 0.04, -0.03, 0.018), M("ink"))
        cyl(s, f"{tag}Robe", 0.13, 0.44, (0, 0, 0.23), robe, vertices=7, taper=0.09)
        box(s, f"{tag}RobeTrim", (0.2, 0.2, 0.025), (0, 0, 0.035), gold)
        # cloak over the shoulders, falling down the back
        cyl(s, f"{tag}Cloak", 0.135, 0.32, (0, 0.025, 0.36), cloak, vertices=7, taper=0.105)
        cyl(s, f"{tag}Collar", 0.085, 0.035, (0, 0, 0.47), gold, vertices=8)
        # arms reaching forward to hold the gift out
        for side in (-1, 1):
            box(s, f"{tag}Arm{side}", (0.05, 0.055, 0.21), (side * 0.115, -0.035, 0.38), cloak, rot=(0.75, side * 0.1, 0))
            ico(s, f"{tag}Hand{side}", 0.025, (side * 0.06, -0.14, 0.31), M(skin))
        # head and beard
        ico(s, f"{tag}Head", 0.07, (0, 0, 0.585), M(skin), sub=1)
        for side in (-1, 1):
            box(s, f"{tag}Eye{side}", (0.014, 0.01, 0.016), (side * 0.025, -0.066, 0.6), M("ink"))
        ico(s, f"{tag}Nose", 0.012, (0, -0.071, 0.58), M(skin))
        ico(s, f"{tag}Beard", 0.05, (0, -0.038, 0.52), beard, scale=(1.0, 0.75, 1.1))
        # gold crown: a band with points
        cyl(s, f"{tag}Crown", 0.072, 0.05, (0, 0, 0.665), gold, vertices=8)
        if crown_kind == "points":
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                cyl(s, f"{tag}CrownPoint{k}", 0.018, 0.05, (0.06 * math.cos(a), 0.06 * math.sin(a), 0.71), gold, vertices=4, taper=0.0)
        elif crown_kind == "tall":
            cyl(s, f"{tag}CrownTop", 0.06, 0.07, (0, 0, 0.72), gold, vertices=8, taper=0.03)
            ico(s, f"{tag}CrownJewel", 0.018, (0, -0.058, 0.67), M("red"))
        else:
            ico(s, f"{tag}Turban", 0.078, (0, 0.005, 0.65), cloak, scale=(1.05, 1.0, 0.7))
            cyl(s, f"{tag}Crown", 0.074, 0.035, (0, 0, 0.69), gold, vertices=8)
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                cyl(s, f"{tag}CrownPoint{k}", 0.016, 0.04, (0.062 * math.cos(a), 0.062 * math.sin(a), 0.725), gold, vertices=4, taper=0.0)
        # gifts held out in front
        if gift == "gold":
            box(s, f"{tag}GoldChest", (0.12, 0.08, 0.06), (0, -0.19, 0.3), gold)
            box(s, f"{tag}GoldLid", (0.125, 0.085, 0.018), (0, -0.19, 0.338), mat("GoldLid", "#f2cf5b", 0.5))
        elif gift == "frankincense":
            box(s, f"{tag}IncenseBox", (0.1, 0.075, 0.07), (0, -0.19, 0.305), incense)
            box(s, f"{tag}IncenseBand", (0.105, 0.08, 0.015), (0, -0.19, 0.31), gold)
            cyl(s, f"{tag}IncenseLid", 0.035, 0.03, (0, -0.19, 0.355), gold, vertices=6, taper=0.012)
        else:
            cyl(s, f"{tag}MyrrhJar", 0.042, 0.08, (0, -0.19, 0.31), myrrh, vertices=7, taper=0.03)
            cyl(s, f"{tag}MyrrhNeck", 0.02, 0.03, (0, -0.19, 0.362), gold, vertices=6)
            ico(s, f"{tag}MyrrhStopper", 0.018, (0, -0.19, 0.385), gold)
        return s

    def camel(tag, x, y, turn, blanket_c, scale=1.0):
        s = new_empty(tag, (x, y, 0))
        s.rotation_euler.z = turn
        s.scale = (scale, scale, scale)
        parent_to(s, g)
        blanket = mat(f"{tag}Blanket", blanket_c, 0.9)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(s, f"{tag}Leg{sx}{sy}", (0.045, 0.045, 0.36), (sx * 0.07, sy * 0.14, 0.18), camel_dark)
                box(s, f"{tag}Foot{sx}{sy}", (0.055, 0.065, 0.03), (sx * 0.07, sy * 0.14 - 0.005, 0.015), camel_muzzle)
        box(s, f"{tag}Body", (0.2, 0.4, 0.22), (0, 0.0, 0.46), camel_c)
        ico(s, f"{tag}Chest", 0.115, (0, -0.16, 0.46), camel_c, scale=(0.95, 1.0, 1.0))
        ico(s, f"{tag}Rump", 0.115, (0, 0.16, 0.46), camel_c, scale=(0.95, 1.0, 0.95))
        box(s, f"{tag}Blanket", (0.26, 0.26, 0.025), (0, 0.0, 0.578), blanket)
        ico(s, f"{tag}Hump", 0.12, (0, 0.0, 0.62), camel_c, scale=(0.9, 1.05, 0.95))
        box(s, f"{tag}BlanketSide1", (0.012, 0.2, 0.1), (0.125, 0.0, 0.52), blanket)
        box(s, f"{tag}BlanketSide-1", (0.012, 0.2, 0.1), (-0.125, 0.0, 0.52), blanket)
        # long neck rising forward, head held high
        box(s, f"{tag}Neck", (0.1, 0.11, 0.36), (0, -0.24, 0.66), camel_c, rot=(-0.35, 0, 0))
        box(s, f"{tag}Head", (0.1, 0.2, 0.1), (0, -0.32, 0.86), camel_c, rot=(0.2, 0, 0))
        box(s, f"{tag}Muzzle", (0.085, 0.07, 0.075), (0, -0.40, 0.835), camel_muzzle, rot=(0.2, 0, 0))
        for sx in (-1, 1):
            box(s, f"{tag}Ear{sx}", (0.025, 0.03, 0.06), (sx * 0.04, -0.27, 0.93), camel_dark)
            box(s, f"{tag}Eye{sx}", (0.014, 0.012, 0.016), (sx * 0.052, -0.34, 0.885), M("ink"))
        box(s, f"{tag}Bridle", (0.105, 0.018, 0.022), (0, -0.37, 0.855), leather, rot=(0.2, 0, 0))
        box(s, f"{tag}Tail", (0.025, 0.025, 0.16), (0, 0.23, 0.4), camel_dark, rot=(0.3, 0, 0))
        return s

    king("KingGold", -0.46, -0.2, "#7a2a8a", "#b8902e", "skin2", "#3a2a1c", "points", "gold", 0.12)
    king("KingFrankincense", 0.0, -0.24, "#b0303a", "#2f4f7a", "skin", "#d8d0c0", "tall", "frankincense", 0.0)
    king("KingMyrrh", 0.46, -0.2, "#1f6a5a", "#8a3a2a", "skin3", "#4a3a2c", "turban", "myrrh", -0.12)
    camel("Camel1", -0.44, 0.42, 0.1, "#a8323a", 0.9)
    camel("Camel2", 0.0, 0.44, 0.0, "#2f5a8a", 0.95)
    camel("Camel3", 0.44, 0.42, -0.1, "#c8a13a", 0.9)
    return g


# ---------------------------------------------------------------------------
# December 16: the stable with an ox and a donkey, and an empty manger, on
# the outer snow. An open-front timber shed with a snowy pitched roof; the
# ox stands on the left and the donkey on the right, either side of a
# wooden manger filled with straw (left empty until December 17). Local
# front is -Y, turned to face outward like the shepherds and wise men.
# ---------------------------------------------------------------------------

STABLE_SCALE = 1.0
STABLE_ANGLE = math.radians(271.5)
STABLE_R = 5.18


def stable(loc, yaw, island):
    g = new_empty("Stable", loc)
    g.rotation_euler.z = yaw
    g.scale = (STABLE_SCALE, STABLE_SCALE, STABLE_SCALE)
    parent_to(g, island)
    timber = M("wood")
    dark = M("dark_wood")
    roof_c = mat("StableRoof", "#5a3b26", 0.9)
    straw = mat("StableStraw", "#d9b45a", 0.95)
    straw_dark = mat("StableStrawDark", "#b8933f", 0.95)
    ox_c = mat("OxHide", "#7a4a2c", 0.9)
    ox_dark = mat("OxDark", "#4e2e1a", 0.9)
    ox_light = mat("OxMuzzle", "#c9a98a", 0.9)
    horn = mat("OxHorn", "#e8dcc0", 0.7)
    hide = mat("DonkeyHide", "#a3978a", 0.9)
    hide_dark = mat("DonkeyDark", "#6e655c", 0.9)
    muzzle = mat("DonkeyMuzzle", "#d8ccba", 0.9)

    # --- The shed: floor, back wall, side walls, front posts. ---
    W, D, H = 1.10, 0.72, 0.60
    box(g, "StableFloor", (W, D, 0.03), (0, 0, 0.015), straw_dark)
    box(g, "StableBackWall", (W, 0.05, H), (0, D / 2 - 0.025, H / 2), timber)
    for sx in (-1, 1):
        box(g, f"StableSideWall{sx}", (0.05, D, H), (sx * (W / 2 - 0.025), 0, H / 2), timber)
        box(g, f"StableFrontPost{sx}", (0.06, 0.06, H), (sx * (W / 2 - 0.03), -D / 2 + 0.03, H / 2), dark)
        # plank lines on the side walls
        for k in range(3):
            box(g, f"StablePlank{sx}{k}", (0.012, D - 0.04, 0.012), (sx * (W / 2 + 0.002), 0, 0.15 + k * 0.15), dark)
    box(g, "StableBackBeam", (W, 0.06, 0.05), (0, D / 2 - 0.02, H), dark)
    box(g, "StableFrontBeam", (W, 0.06, 0.05), (0, -D / 2 + 0.03, H), dark)
    # gable ends (front and back), ridge running front to back
    prism(g, "StableGableBack", W, 0.04, 0.30, (0, D / 2 - 0.02, H), timber, ridge="y")
    prism(g, "StableGableFront", W, 0.04, 0.30, (0, -D / 2 + 0.02, H), timber, ridge="y")
    slab_roof(g, "StableRoof", W, D, 0.30, (0, 0, H), roof_c, M("snow"), ridge="y", overhang=0.06)

    # --- The empty manger in the middle, in front. ---
    mx, my = 0.0, -0.12
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(g, f"MangerLeg{sx}{sy}", (0.03, 0.03, 0.12), (mx + sx * 0.11, my + sy * 0.06, 0.06), dark, rot=(sy * 0.25, 0, 0))
    box(g, "MangerTrough", (0.32, 0.18, 0.09), (mx, my, 0.15), timber)
    box(g, "MangerStraw", (0.28, 0.14, 0.03), (mx, my, 0.20), straw)
    for sx in (-1, 1):
        box(g, f"MangerSide{sx}", (0.025, 0.19, 0.12), (mx + sx * 0.16, my, 0.16), dark)

    # --- The ox, on the left, facing out. ---
    def ox(x, y):
        s = new_empty("StableOx", (x, y, 0))
        parent_to(s, g)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(s, f"OxLeg{sx}{sy}", (0.05, 0.05, 0.2), (sx * 0.065, sy * 0.13, 0.1), ox_dark)
        box(s, "OxBody", (0.21, 0.38, 0.2), (0, 0.0, 0.30), ox_c)
        ico(s, "OxShoulder", 0.115, (0, -0.13, 0.32), ox_c, scale=(0.95, 1.0, 1.0))
        box(s, "OxNeck", (0.12, 0.1, 0.12), (0, -0.22, 0.31), ox_c, rot=(0.3, 0, 0))
        box(s, "OxHead", (0.12, 0.16, 0.11), (0, -0.28, 0.27), ox_c, rot=(0.35, 0, 0))
        box(s, "OxMuzzle", (0.1, 0.05, 0.07), (0, -0.36, 0.225), ox_light, rot=(0.35, 0, 0))
        for sx in (-1, 1):
            box(s, f"OxEye{sx}", (0.014, 0.012, 0.016), (sx * 0.06, -0.29, 0.3), M("ink"))
            box(s, f"OxEar{sx}", (0.06, 0.025, 0.025), (sx * 0.085, -0.24, 0.32), ox_dark)
            cyl(s, f"OxHorn{sx}", 0.016, 0.11, (sx * 0.085, -0.24, 0.37), horn, vertices=5, taper=0.004, rot=(0, sx * 0.9, 0))
        box(s, "OxTail", (0.02, 0.02, 0.16), (0, 0.2, 0.24), ox_dark, rot=(0.2, 0, 0))

    # --- The donkey, on the right, facing out (same build as the Dec 11 donkey, no blanket). ---
    def donkey(x, y):
        s = new_empty("StableDonkey", (x, y, 0))
        s.scale = (0.85, 0.85, 0.85)
        parent_to(s, g)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(s, f"StableDonkeyLeg{sx}{sy}", (0.05, 0.055, 0.25), (sx * 0.065, sy * 0.16, 0.125), hide_dark)
                box(s, f"StableDonkeyHoof{sx}{sy}", (0.055, 0.06, 0.035), (sx * 0.065, sy * 0.16, 0.018), M("ink"))
        box(s, "StableDonkeyBody", (0.21, 0.46, 0.2), (0, 0.0, 0.35), hide)
        ico(s, "StableDonkeyRump", 0.115, (0, 0.2, 0.36), hide, scale=(0.95, 1.0, 0.95))
        ico(s, "StableDonkeyChest", 0.11, (0, -0.19, 0.36), hide, scale=(0.95, 1.0, 1.0))
        box(s, "StableDonkeyNeck", (0.12, 0.12, 0.26), (0, -0.27, 0.5), hide, rot=(-0.55, 0, 0))
        box(s, "StableDonkeyMane", (0.035, 0.1, 0.24), (0, -0.225, 0.53), hide_dark, rot=(-0.55, 0, 0))
        box(s, "StableDonkeyHead", (0.115, 0.2, 0.12), (0, -0.39, 0.6), hide, rot=(0.35, 0, 0))
        box(s, "StableDonkeyMuzzle", (0.095, 0.08, 0.085), (0, -0.485, 0.565), muzzle, rot=(0.35, 0, 0))
        for sx in (-1, 1):
            box(s, f"StableDonkeyEar{sx}", (0.032, 0.028, 0.17), (sx * 0.045, -0.335, 0.72), hide, rot=(-0.25, sx * 0.22, 0))
            box(s, f"StableDonkeyEye{sx}", (0.014, 0.012, 0.016), (sx * 0.058, -0.41, 0.625), M("ink"))
        box(s, "StableDonkeyTail", (0.03, 0.03, 0.17), (0, 0.31, 0.31), hide_dark, rot=(0.35, 0, 0))

    ox(-0.31, 0.06)
    donkey(0.31, 0.07)
    # December 17: baby Jesus in the manger, and the star's warm glow inside.
    baby_jesus(g)
    marker("Glow_Stable", g, (0.0, -0.12, 0.46))
    pool = mat("StableStarPool", "#ffd98a", 0.9, emission=0.7)
    cyl(g, "StableStarPool", 0.2, 0.006, (0.0, -0.1, 0.033), pool, vertices=10, taper=0.27)
    return g


# ---------------------------------------------------------------------------
# December 17 (final piece): baby Jesus lying in the manger of the stable,
# with the Star of Bethlehem's light falling on the stable. The baby is a
# small cream-swaddled bundle with a skin-tone head and a faint gold halo,
# lying along the manger's straw. A warm glow marker over the manger lets
# the page put a soft point light inside the stable, and a warm pool of
# light lies on the stable floor around the manger. Nothing else moves.
# ---------------------------------------------------------------------------


def baby_jesus(g):
    mx, my = 0.0, -0.12  # the manger, as placed on December 16
    wrap = mat("BabyWrap", "#f7f1e2", 0.85, emission=0.18)
    wrap_band = mat("BabyWrapBand", "#e3d3b4", 0.85, emission=0.12)
    skin = mat("BabySkin", "#f1c9a5", 0.8, emission=0.35)
    halo_m = mat("BabyHalo", "#ffd76a", 0.4, emission=1.6)
    top = 0.215  # top of the manger straw
    # swaddled body lying along X, head toward the ox (left)
    ico(g, "BabyBody", 0.05, (mx + 0.02, my, top + 0.032), wrap, sub=1, scale=(1.55, 0.72, 0.62))
    for k, bx in enumerate((-0.005, 0.045)):
        cyl(g, f"BabyBand{k}", 0.037, 0.012, (mx + bx, my, top + 0.032), wrap_band, vertices=8, rot=(0, math.pi / 2, 0))
    ico(g, "BabyHead", 0.034, (mx - 0.075, my, top + 0.04), skin, sub=1)
    # faint halo, a thin flat ring lying just above and behind the head
    bpy.ops.mesh.primitive_torus_add(major_radius=0.04, minor_radius=0.006, major_segments=12, minor_segments=4,
                                     location=(mx - 0.075, my + 0.012, top + 0.082))
    h = bpy.context.active_object
    h.name = "BabyHalo"
    h.data.materials.append(halo_m)
    for poly in h.data.polygons:
        poly.use_smooth = False
    parent_to(h, g)


def main() -> None:

    clear_scene()
    island = new_empty("Island", (0, 0, 0))

    build_ground(island)
    build_sidewalk(island)

    for spec in SHOPS:
        build_shop(spec, SHOP_ANGLES[spec["name"]], island)

    # The big tree in the courtyard between the shops, tall enough to show
    # over the roofs from every side.
    # The town tree has no star of its own: the Star of Bethlehem sits on its
    # tip instead (see bethlehem_star).
    xmas_tree("TownTree", (0, 0, 0), 4.2, island, 34, topper=False)
    presents("TownGift", (0, 0), island, count=6, spread=0.9)

    # In each gap between shops: a lamp at the kerb, a decorated tree and presents.
    # With six buildings the back corners nearly meet, so the gap trees stand in
    # the wedge that opens toward the pavement, and everything is nudged a
    # little off the exact middle of its gap so the gaps do not look stamped out.
    gap_jitter = [0.05, -0.07, 0.03, -0.04, 0.08, -0.02]
    for k in range(6):
        a = _HEX0 + math.pi / 6 + k * math.pi / 3
        lamp_post(f"Lamp{k}", polar(3.95 + RING_SHIFT, a + 0.06 * (1 if k % 2 else -1)), island)
        ta = a + gap_jitter[k]
        tr = 3.35 + 0.12 * ((k * 7) % 3)
        xmas_tree(f"GapTree{k}", polar(tr, ta), 1.15 + 0.15 * (k % 2), island, 12)
        presents(f"Gift{k}_", polar(tr + 0.05, ta + 0.04 * (1 if k % 3 else -1)), island, count=3, spread=0.42)
    # Lamp2 (behind the chestnut cart) moves out onto the snow so the walker
    # can pass outside the cart.
    lamp2 = bpy.data.objects.get("Lamp2")
    if lamp2 is not None:
        lamp2.location = polar(5.3, math.atan2(lamp2.location.y, lamp2.location.x) + 0.12)

    # Two more lamps on the sidewalk's outer edge, in front of the shop rows.
    for k, a in enumerate([-math.pi / 4 + 0.52, 3 * math.pi / 4 + 0.55]):
        lamp_post(f"Lamp{k + 6}", polar(3.95 + RING_SHIFT, a), island)

    # The outer ring of snow: pines, round evergreens, a snowman, a sled, benches.
    for i in range(16):
        a = i * math.tau / 16 + 0.2 + rng.uniform(-0.08, 0.08)
        r = rng.uniform(4.45, 4.8) * ISLAND_SCALE
        h = rng.uniform(0.95, 1.45)
        if i in (1, 6, 11):  # leave room for the snowman, cart and benches
            continue
        if i == 7:  # nudged outward to make room for Mary and Joseph (Dec 11)
            r += 0.22
        if i == 8:  # nudged outward and aside to make room for Mary and Joseph (Dec 11)
            r += 0.3
            a += 0.035
        if i == 4:  # nudged outward so the walker can pass outside the chestnut cart
            r += 0.62
        if i == 5:  # nudged outward so the walker can pass outside the chestnut cart
            r += 0.42
        if i == 4:  # Dec 15: pulled back onto the island (it hung past the edge), turned toward the round evergreen
            r -= 0.5
            a -= math.radians(13.0)
        if i == 14:  # Dec 15: pulled back onto the island, turned toward the lamps
            r -= 0.15
            a += math.radians(4.0)
        if i == 5:  # Dec 15: pulled in a little and made slightly smaller so it sits on the island
            r -= 0.10
            h *= 0.85
        if i == 7:  # Dec 15: pulled in so its branches stay on the island
            r -= 0.125
        if i % 3 == 0:
            snowy_round_tree(f"Round{i}", polar(r, a), h * 0.85, island)
        else:
            snowy_pine(f"Pine{i}", polar(r, a), h, island)
    xmas.make_snowman(polar(4.35 * ISLAND_SCALE, 1 * math.tau / 16 + 0.25), island, xmas_mats())
    xmas.make_sled(polar(4.55 * ISLAND_SCALE, 1 * math.tau / 16 + 0.45), 0.6, island, xmas_mats())
    bench("Bench0", polar(4.25 * ISLAND_SCALE + 0.16, 11 * math.tau / 16 + 0.2), facing_out(11 * math.tau / 16 + 0.2) + math.pi, island)
    bench("Bench1", polar(4.25 * ISLAND_SCALE, 6 * math.tau / 16 + 0.2), facing_out(6 * math.tau / 16 + 0.2) + math.pi, island)

    # Two or three low-poly snow piles on the outer snow, loosely placed.
    snow_pile("SnowPile0", polar(5.3, _HEX0 + math.pi / 6 + 0.35), 0.95, island, 0.3)
    snow_pile("SnowPile1", polar(5.2, _HEX0 + 3 * math.pi / 6 + 2.1), 0.75, island, 1.9)
    snow_pile("SnowPile2", polar(5.35, _HEX0 + 9 * math.pi / 6 - 0.4), 0.85, island, 4.1)

    # The chestnut cart on the sidewalk outside Fezziwig's Bakery, its vendor behind it
    # and his two children beside it.
    ca = SHOP_ANGLES["Bakery"] - 0.42
    chestnut_cart(polar(3.3 + RING_SHIFT, ca), facing_out(ca), island)
    person("Vendor", polar(3.18 + RING_SHIFT, ca - 0.2), facing_out(ca - 0.2) + 0.6, island, coat="#1f2f55", legs="#3a2a1c",
           skin="skin2", hat="bowler", hat_color="#3a2a1c", scarf="#8e2a3a", apron=True, prop="scoop")
    person("VendorSon", polar(3.62 + RING_SHIFT, ca + 0.2), facing_out(ca + 0.2) - 0.9, island, coat="#c8323c",
           legs="#24180f", hat="cap", hat_color="#6a3030", scarf="#f2c14b", scale=0.78, prop="chestnuts",
           hair="hair_ginger")
    person("VendorDaughter", polar(3.58 + RING_SHIFT, ca - 0.21), facing_out(ca - 0.17) + 0.8, island, coat="#6a3048",
           skirt=True, hat="bonnet", hat_color="#f2e6c8", scarf="#2a4a6a", scale=0.72, hair="hair_ginger")
    # A customer with a present under his arm, waiting his turn beside the cart.
    person("Customer", polar(3.3 + RING_SHIFT, ca + 0.38), facing_out(ca + 0.38) - 1.4, island, coat="#1f4a38",
           legs="#2a3148", hat="top", scarf="#8e2a3a", skin="skin", hair="hair_dark", prop="present")

    # Townsfolk along the sidewalk.
    t = SHOP_ANGLES["Toys"]
    person("ToyBoy", polar(3.08 + RING_SHIFT, t + 0.08), facing_out(t) + math.pi, island, coat="#d3203c", legs="#1c2744",
           hat="cap", hat_color="#8e1534", scarf="#1f8a4c", scale=0.76)  # nose to the toy-shop window
    person("Mother", polar(3.3 + RING_SHIFT, t - 0.22), facing_out(t) - 1.2, island, coat="#2a4a6a", skirt=True,
           hat="bonnet", hat_color="#f2e6c8", scarf="#c4233a", hair="hair_brown", prop="muff")
    b = SHOP_ANGLES["Books"]
    person("Lamplighter", polar(3.6 + RING_SHIFT, b - 0.48), facing_out(b - 0.48) - 0.4, island, coat="#1c2a4a",
           legs="#24180f", hat="top", scarf="#8e2a3a", skin="skin2", prop="lamplighter", arms_up=True)
    person("Reader", polar(3.15 + RING_SHIFT, b + 0.25), facing_out(b + 0.25) + 1.3, island, coat="#5a4a3a",
           legs="#2a2118", hat="flat", hat_color="#4a3a2c", scarf="#f2c14b", skin="skin3", hair="hair_dark")
    li = SHOP_ANGLES["Linen"]
    person("Lady", polar(3.13 + RING_SHIFT, li + 0.2), facing_out(li + 0.2) + 1.4, island, coat="#6a3048", skirt=True,
           hat="bonnet", hat_color="#f2e6c8", scarf="#2a4a6a", prop="basket")
    person("Girl", polar(3.84 + RING_SHIFT, li - 0.11), facing_out(li) - 0.2, island, coat="#1f8a4c", skirt=True,
           hat="cap", hat_color="#c4233a", scarf="#f7f1e6", scale=0.7, hair="hair_ginger")

    bethlehem_star(island)

    # December 11: Mary and Joseph with the donkey, on the outer edge of the
    # sidewalk in front of The Star & Manger Inn, walking toward its door.
    nat_a = SHOP_ANGLES["Inn"] - math.radians(10.5)
    nativity_group(polar(4.92, nat_a), nat_a, island)

    # December 12: the innkeeper on the inn's doorstep, turned toward Mary
    # and Joseph.
    inn = bpy.data.objects["ShopInn"]
    inn_mw = inn.matrix_world.copy()
    keep_loc = inn_mw @ Vector((INNKEEPER_LOCAL[0], INNKEEPER_LOCAL[1], 0.0))
    keep_yaw = inn.rotation_euler.z + INNKEEPER_TURN
    innkeeper((keep_loc.x, keep_loc.y, 0.0), keep_yaw, island)

    # December 13: the shepherds with their sheep, on the outer snow behind
    # the bench outside Fezziwig's Bakery.
    shepherds(polar(SHEPHERDS_R, SHEPHERDS_ANGLE), facing_out(SHEPHERDS_ANGLE), island)

    # December 14: the angel choir in the sky beside the Star of Bethlehem.
    angel_choir(island)

    # December 15: the three wise men with their camels and gifts, on the
    # outer snow between the round evergreen and the snowman,
    # on the bookshop side.
    wise_men(polar(WISE_R, WISE_ANGLE), facing_out(WISE_ANGLE), island)

    # December 16: the stable with an ox and a donkey, and an empty manger,
    # on the outer snow between the bench and the round evergreen, on the
    # linen shop side.
    stable(polar(STABLE_R, STABLE_ANGLE), facing_out(STABLE_ANGLE), island)

    # The gentleman now strolls the sidewalk (see walker()).
    walker(_HEX0 + math.pi / 6 + math.pi / 3, island)
    walker_interests(island)

    if MERGE_STATIC:
        merge_static(island)

    # Big low-poly clouds, separate from the island so they drift on their own.
    # Their heights are set so the bottoms just peek in along the top edge of
    # the default desktop view (1600x900), well above the star and the roofs.
    # On a phone they sit in the sky above the village. The page slowly
    # orbits them around the island.
    cloud_mat = mat("Cloud", "#9aa3c4", 0.95, 0.35)
    for i, (r, ang, z, size) in enumerate([
        (5.2, 0.5, 6.05, 2.5), (6.4, 1.9, 7.25, 2.2), (4.6, 3.2, 6.55, 2.7),
        (6.0, 4.3, 7.55, 2.3), (5.4, 5.5, 6.25, 2.1),
    ]):
        c = isl.make_cloud(f"Cloud{i + 1}", polar(r, ang, z), size, cloud_mat)
        c.rotation_euler.z = rng.uniform(0, math.tau)

    EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(EXPORT_PATH),
        export_format="GLB",
        export_apply=True,
        use_selection=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )
    print(f"Exported {EXPORT_PATH} ({EXPORT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(1)
