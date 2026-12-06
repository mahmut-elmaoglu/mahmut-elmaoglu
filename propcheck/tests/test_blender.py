# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender with the packaged extension installed and enabled."""
import csv
import json
import os
from pathlib import Path
import tempfile

import bpy


def scan(selected=True, budget=15000):
    wm = bpy.context.window_manager
    wm.propcheck_selected, wm.propcheck_budget = selected, budget
    assert bpy.ops.propcheck.scan() == {"FINISHED"}
    return json.loads(wm.propcheck_report)


def codes(row):
    return {i["code"] for i in row["issues"]}


def fixtures():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    assert scan()["totals"]["meshes"] == 0
    bpy.ops.mesh.primitive_cube_add(size=2)
    cube = bpy.context.object
    cube.name = "=CSV Safe"
    mat = bpy.data.materials.new("TestMaterial")
    cube.data.materials.append(mat)
    result = scan()
    assert result["totals"]["triangles"] == 12
    assert codes(result["objects"][0]) == {"ORIGIN_NOT_AT_BASE"}
    assert result["objects"][0]["dimensions_m_xyz"] == [2.0, 2.0, 2.0]
    unit_settings = bpy.context.scene.unit_settings
    unit_settings.system = "METRIC"
    unit_settings.scale_length = 0.01
    assert scan()["objects"][0]["dimensions_m_xyz"] == [0.02] * 3
    unit_settings.system = "NONE"
    unit_settings.scale_length = 1
    cube.scale.x = 2
    cube.rotation_euler.z = 0.3
    for uv in tuple(cube.data.uv_layers):
        cube.data.uv_layers.remove(uv)
    cube.data.update()
    cube.update_tag(refresh={"DATA"})
    bpy.context.view_layer.update()
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("Missing fixture", width=1, height=1)
    node.image.source = "FILE"
    node.image.filepath = str(Path(tempfile.gettempdir()) / "propcheck-guaranteed-nonexistent-33c92.png")
    result = scan(budget=5)
    assert {"TRIANGLE_BUDGET", "NO_UV", "MISSING_TEXTURE", "ORIGIN_NOT_AT_BASE",
            "UNAPPLIED_SCALE", "UNAPPLIED_ROTATION"} <= codes(result["objects"][0]), result
    assert cube.scale.x == 2
    cube.scale.x = -2
    assert "NEGATIVE_SCALE" in codes(scan()["objects"][0])
    empty_mesh = bpy.data.objects.new("EmptyMesh", bpy.data.meshes.new("EmptyMesh"))
    bpy.context.collection.objects.link(empty_mesh)
    assert scan(selected=False)["totals"]["meshes"] == 2
    assert "EMPTY_MESH" in codes(next(o for o in scan(False)["objects"] if o["name"] == empty_mesh.name))
    with tempfile.TemporaryDirectory() as tmp:
        for form in ("JSON", "CSV"):
            path = Path(tmp) / f"audit.{form.lower()}"
            assert bpy.ops.propcheck.export(filepath=str(path), report_format=form) == {"FINISHED"}
            if form == "JSON":
                assert json.loads(path.read_text())["totals"]["meshes"] == 2
            else:
                with path.open(encoding="utf-8-sig", newline="") as fh:
                    assert next(csv.DictReader(fh))["name"] == "'=CSV Safe"


def abyss(directory):
    expected = {"Crate": 11506, "Cart": 12400, "Pallet": 7464, "Rack": 12915, "Terminal": 10932}
    for name, expected_tris in expected.items():
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete()
        bpy.ops.import_scene.gltf(filepath=str(directory / f"ABYSS_{name}.glb"))
        item = scan(selected=False, budget=15000)
        assert item["totals"]["triangles"] == expected_tris, (name, item)
        assert item["totals"]["error"] == 0, (name, item)
        print(f"PASS ABYSS {name}: {expected_tris} triangles, no audit errors")


if __name__ == "__main__":
    fixtures()
    if root := os.getenv("PROPCHECK_TEST_GLB"):
        abyss(Path(root))
    print(f"PASS installed PropCheck fixture checks and JSON/CSV export on Blender {bpy.app.version_string}")
