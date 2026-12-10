"""
Build original low-poly Christmas props and export christmas.glb.

These meshes are made in Blender from primitives (boxes, cones, icospheres).
Nothing here is downloaded or copied from another model. The island itself
stays in island.glb; this file only adds decorations the page parents onto it.

Run from the project folder:

    blender -b --python blender/build_christmas.py

Coordinates match blender/build_island.py: Z is up, and the same glTF export
turns that into Y-up for Three.js. Keep new props inside the grassy top
(about 2.3 units from the origin) so they sit on the island.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector


# ---------------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------------

COLOR_PINE = (0.15, 0.40, 0.22)
COLOR_PINE_DEEP = (0.11, 0.32, 0.18)
COLOR_TRUNK = (0.36, 0.22, 0.12)
COLOR_SKIRT = (0.70, 0.16, 0.16)
COLOR_RED = (0.74, 0.18, 0.16)
COLOR_GREEN = (0.18, 0.46, 0.30)
COLOR_GOLD = (0.86, 0.66, 0.22)
COLOR_NAVY = (0.18, 0.28, 0.48)
COLOR_CREAM = (0.95, 0.91, 0.80)
COLOR_BLUE = (0.28, 0.45, 0.70)
COLOR_WHITE = (0.96, 0.97, 0.98)
COLOR_SNOW = (0.95, 0.97, 1.00)
COLOR_WOOD = (0.40, 0.26, 0.15)
COLOR_COAL = (0.10, 0.10, 0.11)
COLOR_CARROT = (0.90, 0.46, 0.16)
COLOR_HAT = (0.14, 0.14, 0.15)
COLOR_STAR = (0.98, 0.78, 0.28)
COLOR_BULB_RED = (0.95, 0.18, 0.14)
COLOR_BULB_GOLD = (1.00, 0.78, 0.28)
COLOR_BULB_GREEN = (0.35, 0.85, 0.40)
COLOR_BULB_WARM = (1.00, 0.90, 0.62)
COLOR_LANTERN = (1.00, 0.78, 0.42)


def project_dir() -> Path:
    if "__file__" in globals():
        return Path(__file__).resolve().parent.parent
    cwd = Path.cwd()
    if (cwd / "index.html").exists() or (cwd / "blender").is_dir():
        return cwd
    if (cwd.parent / "index.html").exists():
        return cwd.parent
    return cwd


EXPORT_PATH = project_dir() / "christmas.glb"


# ---------------------------------------------------------------------------
# Helpers (same idea as build_island.py)
# ---------------------------------------------------------------------------

def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def make_material(name: str, color, roughness: float = 0.86, emission: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = 0.0
    if emission > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def shade_flat(obj: bpy.types.Object) -> None:
    mesh = obj.data
    if isinstance(mesh, bpy.types.Mesh):
        for poly in mesh.polygons:
            poly.use_smooth = False


def link(obj: bpy.types.Object) -> bpy.types.Object:
    bpy.context.collection.objects.link(obj)
    return obj


def new_empty(name: str, location=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.location = location
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.25
    return link(empty)


def parent_to(child: bpy.types.Object, parent: bpy.types.Object) -> None:
    """Parent without a parent-inverse, so local coordinates stay put on export."""
    child.parent = parent
    child.matrix_parent_inverse.identity()


def object_from_bmesh(name: str, bm: bmesh.types.BMesh, material, location=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Give every face its own vertices so the glTF normals stay faceted.
    bmesh.ops.split_edges(bm, edges=list(bm.edges))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link(obj)
    if material is not None:
        obj.data.materials.append(material)
    shade_flat(obj)
    return obj


def add_cylinder(name, radius, depth, location, vertices=6, material=None, taper=None):
    bm = bmesh.new()
    radius2 = radius if taper is None else taper
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=vertices,
        radius1=radius,
        radius2=radius2,
        depth=depth,
    )
    return object_from_bmesh(name, bm, material, location)


def add_icosphere(name, radius, location, subdivisions=0, scale=(1, 1, 1), material=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    for v in bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    return object_from_bmesh(name, bm, material, location)


def box_mesh(name, size, location, material):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    return object_from_bmesh(name, bm, material, location)


def add_torus_xz(name, major_r, minor_r, location, material, major_segments=14, minor_segments=6):
    """A chunky torus standing in the XZ plane, so it faces the front of the house."""
    bm = bmesh.new()
    rings = []
    for i in range(major_segments):
        theta = 2 * math.pi * i / major_segments
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_segments):
            phi = 2 * math.pi * j / minor_segments
            cp, sp = math.cos(phi), math.sin(phi)
            ring.append(bm.verts.new((ct * (major_r + minor_r * cp), minor_r * sp, st * (major_r + minor_r * cp))))
        rings.append(ring)
    for i in range(major_segments):
        for j in range(minor_segments):
            v1 = rings[i][j]
            v2 = rings[(i + 1) % major_segments][j]
            v3 = rings[(i + 1) % major_segments][(j + 1) % minor_segments]
            v4 = rings[i][(j + 1) % minor_segments]
            bm.faces.new((v1, v2, v3, v4))
    return object_from_bmesh(name, bm, material, location)


def make_star(name, location, radius, material, parent):
    """Two flat stars crossed so the topper reads from every side."""
    root = new_empty(name, location)
    parent_to(root, parent)

    def one(star_name, spin):
        bm = bmesh.new()
        verts = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            r = radius if i % 2 == 0 else radius * 0.40
            verts.append(bm.verts.new((r * math.cos(angle), 0.0, r * math.sin(angle))))
        bm.faces.new(verts)
        extruded = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        ext_verts = [g for g in extruded["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=ext_verts, vec=Vector((0.0, 0.028, 0.0)))
        obj = object_from_bmesh(star_name, bm, material, (0.0, 0.0, 0.0))
        obj.rotation_euler.z = spin
        parent_to(obj, root)
        return obj

    one(f"{name}A", 0.0)
    one(f"{name}B", math.pi / 2)
    return root


def export_glb(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_apply=True,
        use_selection=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )


# ---------------------------------------------------------------------------
# Pieces
# ---------------------------------------------------------------------------

def make_bow(parent, material, name, z, scale):
    """A blocky bow: two loops, a knot, and two short tails."""
    sc = scale
    left = box_mesh(
        f"{name}BowL",
        (0.10 * sc, 0.032 * sc, 0.055 * sc),
        (-0.055 * sc, 0.0, z + 0.03 * sc),
        material,
    )
    left.rotation_euler.y = 0.7
    parent_to(left, parent)

    right = box_mesh(
        f"{name}BowR",
        (0.10 * sc, 0.032 * sc, 0.055 * sc),
        (0.055 * sc, 0.0, z + 0.03 * sc),
        material,
    )
    right.rotation_euler.y = -0.7
    parent_to(right, parent)

    knot = box_mesh(
        f"{name}Knot",
        (0.04 * sc, 0.04 * sc, 0.04 * sc),
        (0.0, -0.01 * sc, z + 0.02 * sc),
        material,
    )
    parent_to(knot, parent)

    tail_l = box_mesh(
        f"{name}TailL",
        (0.028 * sc, 0.02 * sc, 0.07 * sc),
        (-0.03 * sc, -0.02 * sc, z - 0.02 * sc),
        material,
    )
    tail_l.rotation_euler.x = 0.35
    tail_l.rotation_euler.z = 0.25
    parent_to(tail_l, parent)

    tail_r = box_mesh(
        f"{name}TailR",
        (0.028 * sc, 0.02 * sc, 0.07 * sc),
        (0.03 * sc, -0.02 * sc, z - 0.02 * sc),
        material,
    )
    tail_r.rotation_euler.x = 0.35
    tail_r.rotation_euler.z = -0.25
    parent_to(tail_r, parent)


def make_present(name, location, size, yaw, mat_wrap, mat_ribbon, parent):
    """A wrapped box. `location` is the parent's local origin; the box sits on z = 0."""
    w, d, h = size
    root = new_empty(name, location)
    root.rotation_euler.z = yaw
    parent_to(root, parent)

    box = box_mesh(f"{name}Box", (w, d, h), (0.0, 0.0, h / 2), mat_wrap)
    parent_to(box, root)

    # One band sticks out a hair farther so the crossing faces don't z-fight.
    band_x = box_mesh(
        f"{name}BandX",
        (w + 0.028, 0.05, h + 0.028),
        (0.0, 0.0, h / 2),
        mat_ribbon,
    )
    parent_to(band_x, root)
    band_y = box_mesh(
        f"{name}BandY",
        (0.04, d + 0.02, h + 0.016),
        (0.0, 0.0, h / 2),
        mat_ribbon,
    )
    parent_to(band_y, root)

    make_bow(root, mat_ribbon, name, z=h + 0.012, scale=min(w, d) / 0.22)
    return root


def make_christmas_tree(name, location, height, parent, mats, spots, light_count, topper=True):
    root = new_empty(name, location)
    parent_to(root, parent)

    trunk_h = height * 0.22
    trunk_r = height * 0.045
    trunk = add_cylinder(
        f"{name}Trunk",
        trunk_r,
        trunk_h,
        (0.0, 0.0, trunk_h / 2),
        vertices=6,
        material=mats["trunk"],
        taper=trunk_r * 0.65,
    )
    parent_to(trunk, root)

    cones = [
        (height * 0.34, height * 0.42, height * 0.36),
        (height * 0.25, height * 0.34, height * 0.58),
        (height * 0.16, height * 0.28, height * 0.78),
    ]
    foliage = [mats["pine"], mats["pine_deep"], mats["pine"]]
    for i, (radius, depth, center_z) in enumerate(cones):
        cone = add_cylinder(
            f"{name}Cone{i}",
            radius,
            depth,
            (0.0, 0.0, center_z),
            vertices=8,
            material=foliage[i],
            taper=0.0,
        )
        parent_to(cone, root)

    def radius_at(z):
        outer = trunk_r
        for radius, depth, center_z in cones:
            base = center_z - depth / 2
            tip = center_z + depth / 2
            if base <= z <= tip and depth > 0:
                t = (z - base) / depth
                outer = max(outer, radius * (1.0 - t))
        return outer

    skirt_r = cones[0][0] * 0.95
    skirt = add_cylinder(
        f"{name}Skirt",
        skirt_r,
        0.028,
        (0.0, 0.0, 0.02),
        vertices=10,
        material=mats["skirt"],
        taper=skirt_r * 0.7,
    )
    parent_to(skirt, root)

    bauble_mats = [mats["red"], mats["gold"], mats["cream"], mats["blue"]]
    bauble_r = height * 0.045
    for i, (z_frac, angle) in enumerate(spots):
        z = height * z_frac
        radius = radius_at(z) + bauble_r * 0.55
        pos = (radius * math.cos(angle), radius * math.sin(angle), z)
        bauble = add_icosphere(
            f"{name}Bauble{i}",
            bauble_r,
            pos,
            subdivisions=0,
            material=bauble_mats[i % len(bauble_mats)],
        )
        parent_to(bauble, root)

    light_mats = [mats["bulb_red"], mats["bulb_gold"], mats["bulb_green"], mats["bulb_warm"]]
    for i in range(light_count):
        t = i / max(1, light_count)
        z = height * (0.26 + 0.58 * t)
        angle = t * math.tau * 2.15 - math.pi / 2
        radius = radius_at(z) + 0.04
        pos = (radius * math.cos(angle), radius * math.sin(angle), z)
        bulb = add_icosphere(
            f"Bulb{name}{i:02d}",
            0.042,
            pos,
            subdivisions=0,
            material=light_mats[i % len(light_mats)],
        )
        parent_to(bulb, root)

    tip = max(center_z + depth / 2 for _, depth, center_z in cones)
    if topper:
        make_star(f"{name}Star", (0.0, 0.0, tip + height * 0.02), height * 0.10, mats["star"], root)
    return root


def make_candy_cane(name, location, parent, mat_red, mat_white, hook_sign):
    root = new_empty(name, location)
    # Tip the hook toward the camera (negative Y).
    root.rotation_euler.x = 0.12
    parent_to(root, parent)

    height = 0.50
    hook_r = 0.09
    shaft_top = height - hook_r
    points = []
    for i in range(7):
        points.append(Vector((0.0, 0.0, shaft_top * i / 6)))
    for i in range(1, 6):
        theta = math.pi - (math.pi / 2) * (i / 5)
        x = hook_sign * (hook_r + hook_r * math.cos(theta))
        z = shaft_top + hook_r * math.sin(theta)
        points.append(Vector((x, 0.0, z)))

    for i in range(len(points) - 1):
        a = points[i]
        b = points[i + 1]
        mid = (a + b) / 2
        direction = b - a
        length = direction.length
        material = mat_red if i % 2 == 0 else mat_white
        seg = add_cylinder(
            f"{name}Seg{i}",
            0.030,
            length * 1.18,
            mid,
            vertices=6,
            material=material,
        )
        seg.rotation_mode = "QUATERNION"
        seg.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(direction)
        parent_to(seg, root)
    return root


def make_wreath(parent, mats):
    """A small wreath just in front of the cottage door. No lettering."""
    root = new_empty("Wreath", (0.03, -0.82, 0.18))
    parent_to(root, parent)

    ring = add_torus_xz("WreathRing", 0.078, 0.022, (0.0, 0.0, 0.0), mats["pine_deep"])
    parent_to(ring, root)

    for i in range(6):
        angle = -math.pi / 2 + i * math.tau / 6
        radius = 0.078
        pos = (radius * math.cos(angle), -0.02, radius * math.sin(angle))
        berry = add_icosphere(f"WreathBerry{i}", 0.016, pos, subdivisions=0, material=mats["red"])
        parent_to(berry, root)

    make_bow(root, mats["red"], "Wreath", z=-0.07, scale=0.85)
    return root


def make_stocking(name, location, parent, mat_body, mat_cuff):
    root = new_empty(name, location)
    parent_to(root, parent)
    cuff = box_mesh(f"{name}Cuff", (0.09, 0.035, 0.045), (0.0, 0.0, 0.0), mat_cuff)
    parent_to(cuff, root)
    leg = box_mesh(f"{name}Leg", (0.075, 0.032, 0.11), (0.0, 0.0, -0.07), mat_body)
    parent_to(leg, root)
    foot = box_mesh(f"{name}Foot", (0.075, 0.07, 0.04), (0.0, -0.02, -0.12), mat_body)
    parent_to(foot, root)
    return root


def make_snowman(location, parent, mats):
    root = new_empty("Snowman", location)
    parent_to(root, parent)

    body = add_icosphere("SnowmanBody", 0.15, (0.0, 0.0, 0.15), scale=(1.05, 1.0, 0.92), material=mats["snow"])
    parent_to(body, root)
    head = add_icosphere("SnowmanHead", 0.090, (0.0, 0.0, 0.355), material=mats["snow"])
    parent_to(head, root)

    brim = add_cylinder("SnowmanBrim", 0.105, 0.02, (0.0, 0.0, 0.44), vertices=8, material=mats["hat"])
    parent_to(brim, root)
    crown = add_cylinder(
        "SnowmanCrown",
        0.068,
        0.11,
        (0.0, 0.0, 0.50),
        vertices=8,
        material=mats["hat"],
        taper=0.055,
    )
    parent_to(crown, root)

    nose = add_cylinder("SnowmanNose", 0.018, 0.09, (0.0, -0.10, 0.35), vertices=5, material=mats["carrot"], taper=0.0)
    nose.rotation_mode = "QUATERNION"
    nose.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector((0.0, -1.0, 0.0)))
    parent_to(nose, root)

    for i, x in enumerate((-0.032, 0.032)):
        eye = add_icosphere(f"SnowmanEye{i}", 0.014, (x, -0.078, 0.375), material=mats["coal"])
        parent_to(eye, root)
    for i, z in enumerate((0.18, 0.11)):
        button = add_icosphere(f"SnowmanButton{i}", 0.016, (0.0, -0.135, z), material=mats["coal"])
        parent_to(button, root)

    scarf = box_mesh("SnowmanScarf", (0.16, 0.15, 0.035), (0.0, 0.0, 0.30), mats["red"])
    parent_to(scarf, root)
    tail = box_mesh("SnowmanScarfTail", (0.04, 0.03, 0.09), (0.06, -0.07, 0.25), mats["red"])
    tail.rotation_euler.z = -0.3
    parent_to(tail, root)

    for i, side in enumerate((-1.0, 1.0)):
        arm = add_cylinder(
            f"SnowmanArm{i}",
            0.012,
            0.20,
            (side * 0.18, 0.0, 0.20),
            vertices=5,
            material=mats["trunk"],
        )
        arm.rotation_euler.y = side * math.radians(68)
        arm.rotation_euler.x = 0.25
        parent_to(arm, root)
    return root


def make_sled(location, yaw, parent, mats):
    root = new_empty("Sled", location)
    root.rotation_euler.z = yaw
    parent_to(root, parent)

    for i, x in enumerate((-0.09, 0.09)):
        runner = box_mesh(f"SledRunner{i}", (0.028, 0.50, 0.035), (x, 0.0, 0.04), mats["red"])
        parent_to(runner, root)
        curl = box_mesh(f"SledCurl{i}", (0.028, 0.08, 0.03), (x, -0.23, 0.07), mats["red"])
        curl.rotation_euler.x = -0.7
        parent_to(curl, root)

    for i, y in enumerate((-0.14, 0.0, 0.14)):
        slat = box_mesh(f"SledSlat{i}", (0.24, 0.055, 0.02), (0.0, y, 0.075), mats["wood"])
        parent_to(slat, root)
    return root


def make_lamp(name, location, parent, mat_wood, mat_glow):
    root = new_empty(name, location)
    parent_to(root, parent)
    post = add_cylinder(f"{name}Post", 0.032, 0.58, (0.0, 0.0, 0.29), vertices=6, material=mat_wood)
    parent_to(post, root)
    head = box_mesh(f"{name}Head", (0.11, 0.11, 0.13), (0.0, 0.0, 0.66), mat_glow)
    parent_to(head, root)
    cap = add_cylinder(f"{name}Cap", 0.085, 0.035, (0.0, 0.0, 0.745), vertices=6, material=mat_wood, taper=0.02)
    parent_to(cap, root)
    glow = new_empty(f"Glow{name}", (0.0, 0.0, 0.66))
    parent_to(glow, root)
    return root


def make_eave_lights(parent, mats):
    """A short string along the front eave of the cottage roof."""
    colors = [mats["bulb_red"], mats["bulb_gold"], mats["bulb_green"], mats["bulb_warm"]]
    count = 8
    x0, x1 = -0.36, 0.66
    for i in range(count):
        x = x0 + (x1 - x0) * i / (count - 1)
        bulb = add_icosphere(
            f"BulbEave{i:02d}",
            0.048,
            (x, -0.90, 0.57),
            subdivisions=0,
            material=colors[i % len(colors)],
        )
        parent_to(bulb, parent)


def make_snow(parent, mat_snow):
    mounds = [
        ("SnowMound1", (-1.65, 0.25, 0.03), 0.22),
        ("SnowMound2", (-0.35, 0.95, 0.03), 0.18),
        ("SnowMound3", (0.85, 1.15, 0.03), 0.16),
        ("SnowMound4", (1.65, 0.35, 0.03), 0.20),
        ("SnowMound5", (-1.70, -0.85, 0.03), 0.14),
        ("SnowMound6", (1.70, -0.35, 0.03), 0.15),
    ]
    for name, loc, radius in mounds:
        mound = add_icosphere(name, radius, loc, scale=(1.15, 1.0, 0.32), material=mat_snow)
        parent_to(mound, parent)

    # A few caps along the cottage roof ridge (the ridge sits near z = 0.9).
    for i, x in enumerate((-0.20, 0.08, 0.28, 0.62)):
        cap = add_icosphere(
            f"SnowRidge{i}",
            0.10,
            (x, -0.40, 0.96),
            scale=(1.3, 0.85, 0.45),
            material=mat_snow,
        )
        parent_to(cap, parent)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    clear_scene()

    mats = {
        "pine": make_material("XmasPine", COLOR_PINE),
        "pine_deep": make_material("XmasPineDeep", COLOR_PINE_DEEP),
        "trunk": make_material("XmasTrunk", COLOR_TRUNK, 0.9),
        "skirt": make_material("XmasSkirt", COLOR_SKIRT, 0.8),
        "red": make_material("WrapRed", COLOR_RED, 0.78),
        "green": make_material("WrapGreen", COLOR_GREEN, 0.78),
        "gold": make_material("WrapGold", COLOR_GOLD, 0.62),
        "navy": make_material("WrapNavy", COLOR_NAVY, 0.78),
        "cream": make_material("WrapCream", COLOR_CREAM, 0.8),
        "blue": make_material("OrnamentBlue", COLOR_BLUE, 0.55),
        "white": make_material("CaneWhite", COLOR_WHITE, 0.7),
        "snow": make_material("Snow", COLOR_SNOW, 0.92, emission=0.18),
        "wood": make_material("SledWood", COLOR_WOOD, 0.88),
        "coal": make_material("Coal", COLOR_COAL, 0.7),
        "carrot": make_material("Carrot", COLOR_CARROT, 0.7),
        "hat": make_material("SnowmanHat", COLOR_HAT, 0.75),
        "star": make_material("StarGlow", COLOR_STAR, 0.4, emission=1.6),
        "bulb_red": make_material("BulbRed", COLOR_BULB_RED, 0.35, emission=4.5),
        "bulb_gold": make_material("BulbGold", COLOR_BULB_GOLD, 0.35, emission=4.5),
        "bulb_green": make_material("BulbGreen", COLOR_BULB_GREEN, 0.35, emission=4.0),
        "bulb_warm": make_material("BulbWarm", COLOR_BULB_WARM, 0.35, emission=4.5),
        "lantern": make_material("LanternGlow", COLOR_LANTERN, 0.4, emission=3.2),
    }

    # One empty so the page can parent every decoration to the Island empty.
    root = new_empty("Christmas", (0.0, 0.0, 0.0))

    big_spots = [
        (0.34, -2.55),
        (0.36, -1.15),
        (0.42, -0.45),
        (0.50, 0.35),
        (0.48, -2.15),
        (0.58, -1.55),
        (0.66, -0.70),
        (0.74, -1.95),
    ]
    small_spots = [
        (0.38, -2.3),
        (0.46, -0.9),
        (0.58, -1.7),
        (0.68, -0.4),
    ]

    make_christmas_tree("TreeBig", (-0.85, -1.35, 0.0), 1.35, root, mats, big_spots, 10)
    make_christmas_tree("TreeSmall", (1.05, -0.95, 0.0), 0.78, root, mats, small_spots, 6)

    make_present("PresentRed", (-1.38, -1.08, 0.0), (0.30, 0.26, 0.20), 0.18, mats["red"], mats["gold"], root)
    make_present("PresentGreen", (-0.32, -1.08, 0.0), (0.24, 0.22, 0.18), -0.22, mats["green"], mats["red"], root)
    make_present("PresentGold", (-1.22, -1.78, 0.0), (0.18, 0.16, 0.14), 0.45, mats["gold"], mats["red"], root)
    make_present("PresentNavy", (0.48, -1.22, 0.0), (0.26, 0.22, 0.18), 0.12, mats["navy"], mats["gold"], root)

    sled = make_sled((0.10, -1.68, 0.0), -0.18, root, mats)
    make_present("PresentCream", (0.0, 0.02, 0.09), (0.16, 0.14, 0.12), 0.3, mats["cream"], mats["green"], sled)

    make_snowman((1.28, -1.52, 0.0), root, mats)
    make_candy_cane("CaneLeft", (-0.30, -1.02, 0.0), root, mats["red"], mats["white"], hook_sign=-1.0)
    make_candy_cane("CaneRight", (0.34, -1.00, 0.0), root, mats["red"], mats["white"], hook_sign=1.0)
    make_wreath(root, mats)
    make_stocking("StockingRed", (-0.22, -0.98, 0.50), root, mats["red"], mats["white"])
    make_stocking("StockingGreen", (0.50, -0.98, 0.50), root, mats["green"], mats["white"])
    make_lamp("LampLeft", (-1.28, 0.35, 0.0), root, mats["wood"], mats["lantern"])
    make_lamp("LampRight", (1.48, 0.18, 0.0), root, mats["wood"], mats["lantern"])
    make_eave_lights(root, mats)
    make_snow(root, mats["snow"])

    # Anchors for a little warm light in the page. They are empty, not meshes.
    for name, loc in (
        ("GlowTreeBig", (-0.85, -1.35, 0.55)),
        ("GlowTreeSmall", (1.05, -0.95, 0.35)),
    ):
        glow = new_empty(name, loc)
        parent_to(glow, root)

    bpy.context.view_layer.update()
    print("Christmas props (ground distance from the island center):")
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.parent is not root or obj.type != "EMPTY":
            continue
        world = obj.matrix_world.translation
        print(f"  {obj.name:16} xy={math.hypot(world.x, world.y):.2f}  z={world.z:.2f}")

    export_glb(EXPORT_PATH)
    print(f"Exported {EXPORT_PATH} ({EXPORT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(1)
