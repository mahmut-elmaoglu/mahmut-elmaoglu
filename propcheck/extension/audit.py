# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only asset audit against evaluated geometry and source transforms."""
from pathlib import Path
import bpy


def _images(tree, seen):
    if tree is None or tree.as_pointer() in seen:
        return
    seen.add(tree.as_pointer())
    for node in tree.nodes:
        image = getattr(node, "image", None)
        if image is not None:
            yield image
        if node.type == "GROUP":
            yield from _images(node.node_tree, seen)


def _missing_image(image):
    if image.source != "TILED" and image.packed_files:
        return False
    if not image.filepath or image.source not in {"FILE", "TILED"}:
        return image.source == "FILE" and not image.filepath
    if image.filepath.startswith("//") and image.library is None and not bpy.data.filepath:
        # A relative path in an unsaved project has no stable root.
        return not bool(image.packed_files)
    path = bpy.path.abspath(image.filepath, library=image.library)
    if image.source == "TILED" and ("<UDIM>" in path or "<UVTILE>" in path):
        if len(image.packed_files) >= len(image.tiles) > 0:
            return False
        packed_paths = {bpy.path.abspath(p.filepath, library=image.library) for p in image.packed_files}
        tile_paths = (path.replace("<UDIM>", str(tile.number)).replace(
            "<UVTILE>", "u%d_v%d" % ((tile.number - 1001) % 10 + 1, (tile.number - 1001) // 10 + 1)
        ) for tile in image.tiles)
        return any(p not in packed_paths and not Path(p).is_file() for p in tile_paths)
    return not bool(image.packed_files) and not Path(path).is_file()


def inspect_object(obj, depsgraph, budget=15000, metres_per_unit=1.0):
    def add(level, code, detail):
        issues.append({"level": level, "code": code, "detail": detail})

    issues = []
    ev = obj.evaluated_get(depsgraph)
    mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
    try:
        mesh.calc_loop_triangles()
        tri = len(mesh.loop_triangles)
        points = [ev.matrix_world @ v.co for v in mesh.vertices]
        sizes = [round((max(p[i] for p in points) - min(p[i] for p in points)) * metres_per_unit, 5)
                 if points else 0.0 for i in range(3)]
        if not tri:
            add("error", "EMPTY_MESH", "No renderable faces in evaluated mesh.")
        elif tri > budget:
            add("warning", "TRIANGLE_BUDGET", f"{tri:,} triangles; budget {budget:,}.")
        if tri and not mesh.uv_layers:
            add("warning", "NO_UV", "No UV map on evaluated mesh.")
        slots = list(mesh.materials)
        used = {p.material_index for p in mesh.polygons}
        if tri and any(i >= len(slots) or slots[i] is None for i in used):
            add("warning", "MISSING_MATERIAL", "A face uses an empty material slot.")
        for i in sorted(used):
            if i >= len(slots) or slots[i] is None:
                continue
            seen, images = set(), {}
            for image in _images(slots[i].node_tree, seen):
                images[image.as_pointer()] = image
            for image in images.values():
                if _missing_image(image):
                    add("error", "MISSING_TEXTURE", f"{slots[i].name}: {image.name}")
        scale = tuple(obj.scale)
        if ev.matrix_world.to_3x3().determinant() < 0 or any(s < 0 for s in scale):
            add("warning", "NEGATIVE_SCALE", "Local or inherited mirror transform; check facing on export.")
        elif any(abs(s - 1.0) > 0.0001 for s in scale):
            add("warning", "UNAPPLIED_SCALE", "Local scale differs from (1, 1, 1).")
        if obj.matrix_basis.to_quaternion().angle > 0.0001:
            add("info", "UNAPPLIED_ROTATION", "Local rotation is not identity; check export intent.")
        if points:
            low = min(p.z for p in points)
            gap = (ev.matrix_world.translation.z - low) * metres_per_unit
            if abs(gap) > max(0.002, sizes[2] * 0.03):
                add("info", "ORIGIN_NOT_AT_BASE", f"Origin Z is {gap:+.3f} m from the lowest vertex.")
        deduped = list({(i["code"], i["detail"]): i for i in issues}.values())
        return {"name": obj.name, "triangles": tri, "vertices": len(mesh.vertices),
                "uv_maps": len(mesh.uv_layers), "dimensions_m_xyz": sizes,
                "issues": deduped}
    finally:
        ev.to_mesh_clear()


def run(context, selected, budget):
    source = context.selected_objects if selected else context.view_layer.objects
    meshes = sorted((o for o in source if o.type == "MESH"), key=lambda o: o.name.casefold())
    graph = context.evaluated_depsgraph_get()
    factor = context.scene.unit_settings.scale_length if context.scene.unit_settings.system != "NONE" else 1.0
    rows = [inspect_object(obj, graph, budget, factor) for obj in meshes]
    counts = {level: sum(i["level"] == level for obj in rows for i in obj["issues"])
              for level in ("error", "warning", "info")}
    return {"schema": 1, "scope": "selection" if selected else "view_layer",
            "triangle_budget_per_object": budget, "metres_per_blender_unit": factor,
            "totals": {"meshes": len(rows), "triangles": sum(o["triangles"] for o in rows), **counts},
            "objects": rows}
