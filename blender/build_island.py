"""
Build a cute floating low-poly island and export it as island.glb.

This script is meant to be readable and tweaked. Change numbers in the
SETTINGS section, then run it again to rebuild the model.

How to run (from the lowpoly-island folder), headless:

    blender -b --python blender/build_island.py

On a Mac, if Blender is in Applications:

    /Applications/Blender.app/Contents/MacOS/Blender -b --python blender/build_island.py

Or open this file in Blender's Scripting workspace and click Run Script.
The .glb is written next to index.html (the project folder).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector


# ---------------------------------------------------------------------------
# SETTINGS — tweak these, then rerun the script
# ---------------------------------------------------------------------------

# A fixed seed makes the "random" wobble of the island the same every run.
RANDOM_SEED = 42

# Island size (Blender units; 1 unit will be 1 meter in the web viewer)
ISLAND_SIDES = 10
ISLAND_RADIUS = 2.55
GRASS_THICKNESS = 0.30
ROCK_TIP_Z = -3.10

# Pleasant, slightly soft colours (red, green, blue — each from 0 to 1)
COLOR_GRASS = (0.32, 0.62, 0.24)
COLOR_ROCK = (0.70, 0.50, 0.34)
COLOR_TRUNK = (0.38, 0.24, 0.14)
COLOR_PINE = (0.22, 0.48, 0.28)
COLOR_LEAF_A = (0.35, 0.62, 0.28)
COLOR_LEAF_B = (0.50, 0.68, 0.28)
COLOR_WALLS = (0.96, 0.90, 0.78)
COLOR_ROOF = (0.75, 0.28, 0.22)
COLOR_DOOR = (0.40, 0.24, 0.16)
COLOR_WINDOW = (0.55, 0.75, 0.85)
COLOR_CHIMNEY = (0.50, 0.32, 0.28)
COLOR_CLOUD = (0.97, 0.98, 1.00)


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def project_dir() -> Path:
    """Folder that contains index.html and should receive island.glb."""
    if "__file__" in globals():
        return Path(__file__).resolve().parent.parent

    # Running from Blender's Scripting tab: use the saved text path if we can.
    text = bpy.data.texts.get("build_island.py")
    if text and text.filepath:
        return Path(bpy.path.abspath(text.filepath)).resolve().parent.parent

    cwd = Path.cwd()
    if (cwd / "index.html").exists() or (cwd / "blender").is_dir():
        return cwd
    if (cwd.parent / "index.html").exists():
        return cwd.parent
    return cwd


EXPORT_PATH = project_dir() / "island.glb"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def clear_scene() -> None:
    """Delete every object, mesh, and material so the script can be rerun cleanly."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def make_material(name: str, color, roughness: float = 0.85) -> bpy.types.Material:
    """A simple matte Principled BSDF — the usual starting material in Blender."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    # Keep it non-metallic so the colours stay friendly and flat.
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def make_cloud_material(name: str, color) -> bpy.types.Material:
    """Same as make_material, plus a little glow so cloud undersides stay bright."""
    mat = make_material(name, color, roughness=0.95)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.25
    return mat


def shade_flat(obj: bpy.types.Object) -> None:
    """Turn off smooth shading so each face reads as a crisp low-poly facet."""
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
    empty.empty_display_size = 0.3
    return link(empty)


def object_from_bmesh(name: str, bm: bmesh.types.BMesh, material, location=(0, 0, 0)):
    """Turn a bmesh into a real object, assign a material, and shade it flat."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
    """A vertical cylinder (or cone, if taper is set) centred on `location`."""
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


def parent_to(child: bpy.types.Object, parent: bpy.types.Object) -> None:
    """Parent `child` to `parent`.

    The child's location is treated as local (relative to the parent).
    We keep the parent-inverse matrix at identity so the glTF export
    writes a simple, predictable transform — a non-identity inverse
    can be ignored on export and send objects flying out of place.
    """
    child.parent = parent
    child.matrix_parent_inverse.identity()


# ---------------------------------------------------------------------------
# Island body: faceted green top + rocky tapering underside
# ---------------------------------------------------------------------------

def build_island_body(mat_grass, mat_rock, parent):
    rng = random.Random(RANDOM_SEED)
    n = ISLAND_SIDES
    radius = ISLAND_RADIUS

    # Irregular ring of points around the island edge (top of the grass).
    top_pts = []
    for i in range(n):
        angle = i * 2 * math.pi / n
        r = radius * rng.uniform(0.90, 1.08)
        z = rng.uniform(0.00, 0.11)
        top_pts.append(Vector((r * math.cos(angle), r * math.sin(angle), z)))

    # --- Grass slab ---
    bm = bmesh.new()
    center = bm.verts.new((0.0, 0.0, 0.07))
    top_verts = [bm.verts.new(p) for p in top_pts]
    for i in range(n):
        bm.faces.new([center, top_verts[i], top_verts[(i + 1) % n]])

    bottom_pts = []
    bottom_verts = []
    for p in top_pts:
        q = Vector((p.x, p.y, -GRASS_THICKNESS))
        bottom_pts.append(q)
        bottom_verts.append(bm.verts.new(q))

    for i in range(n):
        bm.faces.new(
            [
                top_verts[i],
                bottom_verts[i],
                bottom_verts[(i + 1) % n],
                top_verts[(i + 1) % n],
            ]
        )

    # Cap the underside so there is no hole if the rock doesn't line up perfectly.
    bottom_center = bm.verts.new((0.0, 0.0, -GRASS_THICKNESS))
    for i in range(n):
        bm.faces.new([bottom_center, bottom_verts[(i + 1) % n], bottom_verts[i]])

    grass = object_from_bmesh("IslandGrass", bm, mat_grass)
    parent_to(grass, parent)

    # --- Rocky underside: a few irregular rings tapering to a tip ---
    bm = bmesh.new()

    def ring(scale, z, jitter, offset):
        verts = []
        for p in bottom_pts:
            jx = rng.uniform(-jitter, jitter)
            jy = rng.uniform(-jitter, jitter)
            verts.append(
                bm.verts.new(
                    (
                        p.x * scale + offset[0] + jx,
                        p.y * scale + offset[1] + jy,
                        z,
                    )
                )
            )
        return verts

    # Start just inside the grass so the green lip slightly overhangs the rock.
    r0 = ring(0.94, -GRASS_THICKNESS + 0.02, 0.02, (0.0, 0.0))
    r1 = ring(0.70, -1.05, 0.10, (0.10, -0.06))
    r2 = ring(0.38, -2.15, 0.07, (-0.06, 0.10))
    tip = bm.verts.new((0.04, 0.03, ROCK_TIP_Z))

    def bridge(a, b):
        for i in range(n):
            bm.faces.new([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]])

    bridge(r0, r1)
    bridge(r1, r2)
    for i in range(n):
        bm.faces.new([r2[i], r2[(i + 1) % n], tip])

    rock = object_from_bmesh("IslandRock", bm, mat_rock)
    parent_to(rock, parent)
    return grass, rock


# ---------------------------------------------------------------------------
# Trees
# ---------------------------------------------------------------------------

def make_pine(name, location, height, parent, mat_trunk, mat_foliage):
    """A simple pine: tapered trunk + two stacked cones."""
    root = new_empty(name, location)
    parent_to(root, parent)

    trunk_h = height * 0.42
    trunk = add_cylinder(
        f"{name}_Trunk",
        radius=0.07 * (height / 1.4),
        depth=trunk_h,
        location=(0.0, 0.0, trunk_h / 2 - 0.02),
        vertices=6,
        material=mat_trunk,
        taper=0.05 * (height / 1.4),
    )
    parent_to(trunk, root)

    # Lower cone (wider) and upper cone (taller, sitting a bit higher).
    lower_h = height * 0.48
    upper_h = height * 0.42
    lower_z = trunk_h + lower_h * 0.28
    upper_z = trunk_h + lower_h * 0.55 + upper_h * 0.20

    scale = height / 1.4
    lower = add_cylinder(
        f"{name}_CanopyLower",
        radius=0.48 * scale,
        depth=lower_h,
        location=(0.0, 0.0, lower_z),
        vertices=7,
        material=mat_foliage,
        taper=0.0,
    )
    parent_to(lower, root)

    upper = add_cylinder(
        f"{name}_CanopyUpper",
        radius=0.34 * scale,
        depth=upper_h,
        location=(0.0, 0.0, upper_z),
        vertices=7,
        material=mat_foliage,
        taper=0.0,
    )
    parent_to(upper, root)
    return root


def make_round_tree(name, location, height, parent, mat_trunk, mat_foliage):
    """A lollipop tree: short trunk + a faceted icosphere canopy."""
    root = new_empty(name, location)
    parent_to(root, parent)

    trunk_h = height * 0.45
    trunk = add_cylinder(
        f"{name}_Trunk",
        radius=0.06 * (height / 1.1),
        depth=trunk_h,
        location=(0.0, 0.0, trunk_h / 2 - 0.02),
        vertices=6,
        material=mat_trunk,
        taper=0.045 * (height / 1.1),
    )
    parent_to(trunk, root)

    canopy_r = 0.38 * (height / 1.1)
    canopy = add_icosphere(
        f"{name}_Canopy",
        radius=canopy_r,
        location=(0.0, 0.0, trunk_h + canopy_r * 0.55),
        subdivisions=0,  # 20 faces — nice and chunky
        scale=(1.05, 1.05, 0.90),
        material=mat_foliage,
    )
    parent_to(canopy, root)
    return root


# ---------------------------------------------------------------------------
# House: walls, pitched roof, door, window, little chimney
# ---------------------------------------------------------------------------

def box_mesh(name, size, location, material):
    """A box centred at `location`. size is (width X, depth Y, height Z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    return object_from_bmesh(name, bm, material, location)


def build_house(parent, mat_walls, mat_roof, mat_door, mat_window, mat_chimney):
    # Sit the house slightly toward the front of the island (negative Y),
    # so the door is easy to see in the web viewer.
    house_loc = (0.15, -0.40, 0.0)
    house = new_empty("House", house_loc)
    parent_to(house, parent)

    wall_w, wall_d, wall_h = 0.95, 0.72, 0.52
    # Locations below are local to the House empty (House is already at house_loc).
    walls = box_mesh(
        "HouseWalls",
        (wall_w, wall_d, wall_h),
        (0.0, 0.0, wall_h / 2),
        mat_walls,
    )
    parent_to(walls, house)

    # Pitched roof: a triangular prism sitting on top of the walls, with a
    # small overhang. The ridge runs along X so the gable faces the camera.
    roof = _pitched_roof(
        "HouseRoof",
        width=wall_w + 0.16,
        depth=wall_d + 0.14,
        height=0.38,
        location=(0.0, 0.0, wall_h),
        material=mat_roof,
    )
    parent_to(roof, house)

    # Door on the -Y face (the front, from the starting camera angle).
    door = box_mesh(
        "HouseDoor",
        (0.22, 0.04, 0.34),
        (-0.12, -wall_d / 2 - 0.005, 0.17),
        mat_door,
    )
    parent_to(door, house)

    # Window on the +X side wall.
    window = box_mesh(
        "HouseWindow",
        (0.04, 0.20, 0.18),
        (wall_w / 2 + 0.005, 0.04, 0.30),
        mat_window,
    )
    parent_to(window, house)

    # A tiny chimney on the right side of the roof.
    chimney = box_mesh(
        "HouseChimney",
        (0.12, 0.12, 0.28),
        (0.28, 0.08, wall_h + 0.28),
        mat_chimney,
    )
    parent_to(chimney, house)
    return house


def _pitched_roof(name, width, depth, height, location, material):
    """A six-sided roof: rectangular base, ridge down the middle (along X)."""
    bm = bmesh.new()
    hx, hy, hz = width / 2, depth / 2, height
    # Bottom rectangle (sits on the walls).
    v1 = bm.verts.new((-hx, -hy, 0.0))
    v2 = bm.verts.new((hx, -hy, 0.0))
    v3 = bm.verts.new((hx, hy, 0.0))
    v4 = bm.verts.new((-hx, hy, 0.0))
    # Ridge.
    r1 = bm.verts.new((-hx, 0.0, hz))
    r2 = bm.verts.new((hx, 0.0, hz))

    bm.faces.new([v1, v2, v3, v4])          # underside
    bm.faces.new([v1, r1, r2, v2])          # front slope
    bm.faces.new([v4, v3, r2, r1])          # back slope
    bm.faces.new([v1, v4, r1])              # left gable
    bm.faces.new([v2, r2, v3])              # right gable

    return object_from_bmesh(name, bm, material, location)


# ---------------------------------------------------------------------------
# Clouds: a few flattened icosahedrons bunched together
# ---------------------------------------------------------------------------

def make_cloud(name, location, size, material):
    """One mesh made of several overlapping, squashed icospheres."""
    bm = bmesh.new()
    # (offset_x, offset_y, offset_z, radius)
    puffs = [
        (0.00, 0.00, 0.00, 0.55),
        (-0.50, 0.08, 0.04, 0.40),
        (0.48, -0.06, 0.02, 0.38),
        (0.10, 0.12, 0.22, 0.30),
        (-0.22, -0.10, 0.10, 0.28),
    ]
    for ox, oy, oz, radius in puffs:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=0, radius=radius * size)
        for v in ret["verts"]:
            v.co.x *= 1.15
            v.co.y *= 0.95
            v.co.z *= 0.72
            v.co += Vector((ox * size, oy * size, oz * size))

    # The overlapping puffs leave interior faces; that's fine for a solid cloud.
    return object_from_bmesh(name, bm, material, location)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_glb(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # The official glTF add-on ships with Blender.
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_apply=True,       # apply modifiers / scales before writing
        use_selection=False,     # export the whole scene
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    clear_scene()

    mat_grass = make_material("Grass", COLOR_GRASS, 0.90)
    mat_rock = make_material("Rock", COLOR_ROCK, 0.88)
    mat_trunk = make_material("Trunk", COLOR_TRUNK, 0.90)
    mat_pine = make_material("PineNeedles", COLOR_PINE, 0.88)
    mat_leaf_a = make_material("LeavesA", COLOR_LEAF_A, 0.88)
    mat_leaf_b = make_material("LeavesB", COLOR_LEAF_B, 0.88)
    mat_walls = make_material("HouseWalls", COLOR_WALLS, 0.80)
    mat_roof = make_material("HouseRoof", COLOR_ROOF, 0.78)
    mat_door = make_material("HouseDoor", COLOR_DOOR, 0.85)
    mat_window = make_material("HouseWindow", COLOR_WINDOW, 0.35)
    mat_chimney = make_material("HouseChimney", COLOR_CHIMNEY, 0.88)
    mat_cloud = make_cloud_material("Cloud", COLOR_CLOUD)

    # Everything on the island is parented to this empty so the web page can
    # bob the whole island as one piece (clouds stay separate).
    island = new_empty("Island", (0.0, 0.0, 0.0))

    build_island_body(mat_grass, mat_rock, island)
    build_house(island, mat_walls, mat_roof, mat_door, mat_window, mat_chimney)

    # Five trees, placed so they don't hide the house from the starting view.
    make_pine("Tree1", (-1.35, 1.05, 0.0), 1.70, island, mat_trunk, mat_pine)
    make_pine("Tree2", (1.55, 0.85, 0.0), 1.45, island, mat_trunk, mat_pine)
    make_round_tree("Tree3", (-1.55, -0.55, 0.0), 1.20, island, mat_trunk, mat_leaf_a)
    make_round_tree("Tree4", (1.82, -0.55, 0.0), 1.00, island, mat_trunk, mat_leaf_b)
    make_pine("Tree5", (0.15, 1.45, 0.0), 1.15, island, mat_trunk, mat_pine)

    # Two clouds, not parented to the island — they bob on their own in the page.
    make_cloud("Cloud1", (-2.35, 1.15, 2.45), 1.00, mat_cloud)
    make_cloud("Cloud2", (2.10, -1.40, 2.05), 0.70, mat_cloud)

    export_glb(EXPORT_PATH)
    print(f"Exported {EXPORT_PATH} ({EXPORT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(1)
