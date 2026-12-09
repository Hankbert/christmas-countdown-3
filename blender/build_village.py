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
GROUND_THICKNESS = 0.34
ROCK_TIP_Z = -5.4

SHOP_FRONT_R = 2.75      # distance from the centre to each shopfront
SHOP_DEPTH = 1.45
SIDEWALK_IN = 2.70
SIDEWALK_OUT = 3.72
KERB_OUT = 3.84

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


def fascia(g, name, spec, z, width):
    """The shop sign: dark board, gold rule top and bottom, raised gold lettering."""
    box(g, f"{name}Board", (width, 0.06, 0.24), (spec["sign_x"], -0.06, z), M("board"))
    box(g, f"{name}RuleT", (width + 0.04, 0.07, 0.022), (spec["sign_x"], -0.065, z + 0.11), M("sign_gold"))
    box(g, f"{name}RuleB", (width + 0.04, 0.07, 0.022), (spec["sign_x"], -0.065, z - 0.11), M("sign_gold"))
    text(g, f"Sign{spec['name']}", spec["sign"], (spec["sign_x"], -0.092, z),
         spec["sign_size"], M("sign_gold"), spec["font"], spacing=spec.get("spacing", 1.0))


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
        box(g, f"{name}Bracket", (0.04, 0.42, 0.04), (hx, -0.2, hz + 0.3), M("iron"))
        box(g, f"{name}BracketBrace", (0.03, 0.3, 0.03), (hx, -0.12, hz + 0.18), M("iron"), rot=(0.7, 0, 0))
        for side in (-1, 1):
            box(g, f"{name}Chain{side}", (0.012, 0.012, 0.1), (hx + side * 0.22, -0.38, hz + 0.24), M("iron"))
        box(g, f"{name}HangBoard", (0.56, 0.05, 0.36), (hx, -0.38, hz), M("board"))
        box(g, f"{name}HangRule", (0.6, 0.06, 0.03), (hx, -0.38, hz + 0.17), M("sign_gold"))
        box(g, f"{name}HangRuleB", (0.6, 0.06, 0.03), (hx, -0.38, hz - 0.17), M("sign_gold"))
        spec = dict(spec, sign_x=hx)
        text(g, f"Sign{name}", spec["sign"], (hx, -0.412, hz), spec["sign_size"], M("sign_gold"), spec["font"],
             spacing=spec.get("spacing", 1.0))
        # The other face of the hanging board, so it reads from behind as well.
        back = text(g, f"Sign{name}Back", spec["sign"], (hx, -0.348, hz), spec["sign_size"], M("sign_gold"), spec["font"],
                    spacing=spec.get("spacing", 1.0))
        back.rotation_euler = (math.pi / 2, 0, math.pi)
    else:
        fascia(g, f"{name}Fascia", spec, spec["sign_z"], spec["sign_w"])
    garland(g, f"{name}Garland", wx - ww / 2, wx + ww / 2, wb + wh + 0.02, y=-0.12 if front != "bow" else -0.25)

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
        name="Toys", sign="TOYS", font="cinzel-700.ttf", sign_size=0.2, spacing=1.15,
        width=2.55, height=2.15, brick="#c45a3c", quoin="#9a4430", cornice="#f3e6d2",
        glow="#ffb067", door_color="#4a3018", door=dict(x=0.88, w=0.36, h=0.86),
        win=dict(x=-0.28, w=1.45, h=0.92, bottom=0.26), mullions=3, front="bow",
        course=1.36, sign_z=1.5, sign_w=1.1, sign_x=-0.28,
        sashes=[-0.72, 0.0, 0.72], sash_z=1.82, sash_w=0.3, sash_h=0.34,
        roof="gable", roof_color="#4a2c28", chimneys=[-0.7, 0.75],
        goods=[(-0.55, 0.18, 0.22, "#1f8a4c"), (-0.32, 0.12, 0.34, "#f2c14b"), (-0.1, 0.2, 0.16, "#c4233a"),
               (0.12, 0.1, 0.4, "#2a6adf"), (0.34, 0.16, 0.24, "#f7f1e6"), (0.54, 0.14, 0.18, "#8e1534")],
    ),
    dict(
        name="Books", sign="BOOKS", font="playfair-sc-700.ttf", sign_size=0.19, spacing=1.08,
        width=2.55, height=1.95, brick="#e4c8a4", quoin="#c4a888", cornice="#24304a",
        glow="#ffd7a1", door_color="#4a3018", door=dict(x=-0.9, w=0.36, h=0.88),
        win=dict(x=0.25, w=1.4, h=0.86, bottom=0.28), mullions=4, front="timber",
        course=1.38, sign_z=1.36, sign_w=1.12, sign_x=0.25,
        sashes=[-0.88, -0.44, 0.0, 0.44, 0.88], sash_z=1.68, sash_w=0.2, sash_h=0.24,
        roof="stepped", roof_color="#3a3a44", chimneys=[0.6],
        goods=[(-0.5, 0.06, 0.3, "#8e2a3a"), (-0.43, 0.06, 0.26, "#24304a"), (-0.36, 0.06, 0.32, "#1f4a38"),
               (-0.1, 0.32, 0.06, "#e7d3bc"), (-0.1, 0.28, 0.06, "#8e2a3a"), (0.18, 0.14, 0.2, "#2a6adf"),
               (0.4, 0.06, 0.28, "#f2c14b"), (0.47, 0.06, 0.34, "#8e2a3a")],
    ),
    dict(
        name="Baker", sign="BAKER", font="playfair-sc-700.ttf", sign_size=0.13, spacing=1.05,
        width=2.55, height=2.2, brick="#d48448", quoin="#b0602e", cornice="#e7d3bc",
        glow="#ffb15a", door_color="#4a2818", door=dict(x=0.78, w=0.42, h=0.92),
        win=dict(x=-0.38, w=1.0, h=0.92, bottom=0.26), mullions=2, front="arch",
        course=1.4, hang=(0.8, 1.62),
        sashes=[-0.8, -0.18, 0.44], sash_z=1.78, sash_w=0.3, sash_h=0.38,
        roof="pitch", roof_color="#6a4030", chimneys=[-0.75, 0.8], dormer_x=-0.15,
        goods=[(-0.32, 0.18, 0.08, "#e0b172"), (-0.12, 0.14, 0.06, "#c4864a"), (0.08, 0.14, 0.18, "#fff6df"),
               (0.28, 0.1, 0.07, "#d7a05a"), (0.38, 0.08, 0.06, "#e8c090")],
    ),
    dict(
        name="Linen", sign="Linen", font="imfell-400.ttf", sign_size=0.24, spacing=1.0,
        width=2.55, height=1.8, brick="#8a8682", quoin="#6e6a66", cornice="#e7e0d4",
        glow="#ffc98a", door_color="#3a342c", door=dict(x=-0.9, w=0.38, h=0.84),
        win=dict(x=0.26, w=1.3, h=0.78, bottom=0.3), mullions=3, front="awning",
        course=1.36, sign_z=1.5, sign_w=1.0, sign_x=0.26,
        sashes=[-0.7, 0.05, 0.8], sash_z=1.5, sash_w=0.28, sash_h=0.3,
        roof="flat", chimneys=[-0.4],
        goods=[(-0.45, 0.22, 0.12, "#f7f1e6"), (-0.45, 0.2, 0.2, "#d5e4f4"), (-0.15, 0.22, 0.16, "#f2c14b"),
               (0.12, 0.22, 0.22, "#f4e4ee"), (0.42, 0.14, 0.46, "#f7e6ef")],
    ),
]

# Shops sit at these angles (radians, counter-clockwise from +X). The page's
# starting camera looks from about -45 degrees, so the toy shop greets you.
SHOP_ANGLES = {"Toys": -math.pi / 4, "Books": math.pi / 4, "Baker": 3 * math.pi / 4, "Linen": -3 * math.pi / 4}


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


def xmas_tree(name, loc, height, island, lights):
    spots = [(0.3 + 0.06 * (i % 5), i * 2.39996) for i in range(int(lights * 0.8))]
    return xmas.make_christmas_tree(name, loc, height, island, xmas_mats(), spots, lights)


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
        if top.name.startswith(keep_prefixes):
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
        if obj.type == "EMPTY" and obj.name.startswith(("Smoke_", "Glow_")):
            markers.append((obj.name, obj.matrix_world.translation.copy()))
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY" and obj.name != "Island":
            top = obj
            while top.parent is not None:
                top = top.parent
            if not top.name.startswith(keep_prefixes):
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

def main() -> None:
    clear_scene()
    island = new_empty("Island", (0, 0, 0))

    build_ground(island)
    build_sidewalk(island)

    for spec in SHOPS:
        build_shop(spec, SHOP_ANGLES[spec["name"]], island)

    # The big tree in the courtyard between the shops, tall enough to show
    # over the roofs from every side.
    xmas_tree("TownTree", (0, 0, 0), 4.2, island, 34)
    presents("TownGift", (0, 0), island, count=6, spread=0.9)

    # In each gap between shops: a lamp at the kerb, a decorated tree and presents.
    for k in range(4):
        a = k * math.pi / 2
        lamp_post(f"Lamp{k}", polar(3.95, a), island)
        xmas_tree(f"GapTree{k}", polar(2.55, a), 1.25 + 0.15 * (k % 2), island, 12)
        presents(f"Gift{k}_", polar(2.55, a), island, count=3, spread=0.48)
    # Two more lamps on the sidewalk's outer edge, in front of the shop rows.
    for k, a in enumerate([-math.pi / 4 + 0.52, 3 * math.pi / 4 + 0.55]):
        lamp_post(f"Lamp{k + 4}", polar(3.95, a), island)

    # The outer ring of snow: pines, round evergreens, a snowman, a sled, benches.
    for i in range(16):
        a = i * math.tau / 16 + 0.2 + rng.uniform(-0.08, 0.08)
        r = rng.uniform(4.45, 4.8)
        h = rng.uniform(0.95, 1.45)
        if i in (1, 6, 11):  # leave room for the snowman, cart and benches
            continue
        if i % 3 == 0:
            snowy_round_tree(f"Round{i}", polar(r, a), h * 0.85, island)
        else:
            snowy_pine(f"Pine{i}", polar(r, a), h, island)
    xmas.make_snowman(polar(4.35, 1 * math.tau / 16 + 0.25), island, xmas_mats())
    xmas.make_sled(polar(4.55, 1 * math.tau / 16 + 0.45), 0.6, island, xmas_mats())
    bench("Bench0", polar(4.25, 11 * math.tau / 16 + 0.2), facing_out(11 * math.tau / 16 + 0.2) + math.pi, island)
    bench("Bench1", polar(4.25, 6 * math.tau / 16 + 0.2), facing_out(6 * math.tau / 16 + 0.2) + math.pi, island)

    # The chestnut cart on the sidewalk outside the Baker, its vendor behind it
    # and his two children beside it.
    ca = SHOP_ANGLES["Baker"] - 0.42
    chestnut_cart(polar(3.3, ca), facing_out(ca), island)
    person("Vendor", polar(3.18, ca - 0.2), facing_out(ca - 0.2) + 0.6, island, coat="#1f2f55", legs="#3a2a1c",
           skin="skin2", hat="bowler", hat_color="#3a2a1c", scarf="#8e2a3a", apron=True, prop="scoop")
    person("VendorSon", polar(3.62, ca + 0.2), facing_out(ca + 0.2) - 0.9, island, coat="#c8323c",
           legs="#24180f", hat="cap", hat_color="#6a3030", scarf="#f2c14b", scale=0.78, prop="chestnuts",
           hair="hair_ginger")
    person("VendorDaughter", polar(3.7, ca - 0.17), facing_out(ca - 0.17) + 0.8, island, coat="#6a3048",
           skirt=True, hat="bonnet", hat_color="#f2e6c8", scarf="#2a4a6a", scale=0.72, hair="hair_ginger")
    # A customer with a present under his arm, waiting his turn beside the cart.
    person("Customer", polar(3.3, ca + 0.38), facing_out(ca + 0.38) - 1.4, island, coat="#1f4a38",
           legs="#2a3148", hat="top", scarf="#8e2a3a", skin="skin", hair="hair_dark", prop="present")

    # Townsfolk along the sidewalk.
    t = SHOP_ANGLES["Toys"]
    person("ToyBoy", polar(3.08, t + 0.08), facing_out(t) + math.pi, island, coat="#d3203c", legs="#1c2744",
           hat="cap", hat_color="#8e1534", scarf="#1f8a4c", scale=0.76)  # nose to the toy-shop window
    person("Mother", polar(3.3, t - 0.22), facing_out(t) - 1.2, island, coat="#2a4a6a", skirt=True,
           hat="bonnet", hat_color="#f2e6c8", scarf="#c4233a", hair="hair_brown", prop="muff")
    b = SHOP_ANGLES["Books"]
    person("Lamplighter", polar(3.6, b - 0.48), facing_out(b - 0.48) - 0.4, island, coat="#1c2a4a",
           legs="#24180f", hat="top", scarf="#8e2a3a", skin="skin2", prop="lamplighter", arms_up=True)
    person("Reader", polar(3.15, b + 0.25), facing_out(b + 0.25) + 1.3, island, coat="#5a4a3a",
           legs="#2a2118", hat="flat", hat_color="#4a3a2c", scarf="#f2c14b", skin="skin3", hair="hair_dark")
    li = SHOP_ANGLES["Linen"]
    person("Lady", polar(3.25, li + 0.2), facing_out(li + 0.2) + 1.4, island, coat="#6a3048", skirt=True,
           hat="bonnet", hat_color="#f2e6c8", scarf="#2a4a6a", prop="basket")
    person("Gentleman", polar(3.45, li - 0.3), facing_out(li - 0.3) - 1.5, island, coat="#3a3a44",
           legs="#1c1c22", hat="top", scarf="#c4233a", skin="skin2", hair="hair_dark")
    person("Girl", polar(3.6, li - 0.05), facing_out(li) - 0.2, island, coat="#1f8a4c", skirt=True,
           hat="cap", hat_color="#c4233a", scarf="#f7f1e6", scale=0.7, hair="hair_ginger")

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
