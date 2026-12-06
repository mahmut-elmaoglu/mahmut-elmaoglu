# SPDX-License-Identifier: GPL-3.0-or-later
import csv
import json
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ExportHelper

from . import audit


class PROPCHECK_OT_scan(bpy.types.Operator):
    bl_idname = "propcheck.scan"
    bl_label = "Audit Meshes"
    bl_description = "Read mesh geometry and dependencies without modifying your assets"

    def execute(self, context):
        if context.mode != "OBJECT":
            self.report({"WARNING"}, "Switch to Object Mode before auditing.")
            return {"CANCELLED"}
        wm = context.window_manager
        data = audit.run(context, wm.propcheck_selected, wm.propcheck_budget)
        wm.propcheck_report = json.dumps(data, ensure_ascii=False)
        self.report({"INFO"}, f"Audited {data['totals']['meshes']} meshes.")
        return {"FINISHED"}


class PROPCHECK_OT_export(bpy.types.Operator, ExportHelper):
    bl_idname = "propcheck.export"
    bl_label = "Save PropCheck Report"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json;*.csv", options={"HIDDEN"})
    report_format: EnumProperty(items=[
        ("JSON", "JSON", "Detailed, machine-readable report"),
        ("CSV", "CSV", "One line per mesh for spreadsheets")], default="JSON")

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.window_manager, "propcheck_report", ""))

    def check(self, context):
        ext = "." + self.report_format.lower()
        if self.filepath and Path(self.filepath).suffix.lower() != ext:
            self.filepath = str(Path(self.filepath).with_suffix(ext))
            return True
        return False

    def execute(self, context):
        data = json.loads(context.window_manager.propcheck_report)
        path = Path(self.filepath).with_suffix("." + self.report_format.lower())
        try:
            if self.report_format == "JSON":
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                with path.open("w", encoding="utf-8-sig", newline="") as file:
                    writer = csv.writer(file)
                    writer.writerow(["name", "triangles", "vertices", "uv_maps",
                                     "width_x_m", "depth_y_m", "height_z_m", "issue_codes"])
                    for obj in data["objects"]:
                        name = obj["name"]
                        if name.lstrip().startswith(("=", "+", "-", "@")):
                            name = "'" + name
                        writer.writerow([name, obj["triangles"], obj["vertices"], obj["uv_maps"],
                                         *obj["dimensions_m_xyz"], ";".join(i["code"] for i in obj["issues"])])
        except OSError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Saved {path.name}")
        return {"FINISHED"}


class PROPCHECK_PT_panel(bpy.types.Panel):
    bl_label = "PropCheck"
    bl_idname = "PROPCHECK_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "PropCheck"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        layout.prop(wm, "propcheck_selected")
        layout.prop(wm, "propcheck_budget")
        layout.operator("propcheck.scan", icon="VIEWZOOM")
        if not wm.propcheck_report:
            return
        data = json.loads(wm.propcheck_report)
        totals = data["totals"]
        layout.label(text=f"{totals['meshes']} meshes · {totals['triangles']:,} tris")
        layout.label(text=f"{totals['error']} errors · {totals['warning']} warnings · {totals['info']} notes")
        layout.operator("propcheck.export", icon="EXPORT")
        rows = sorted(data["objects"], key=lambda obj: (not bool(obj["issues"]), obj["name"].casefold()))
        for obj in rows[:12]:
            box = layout.box()
            box.label(text=f"{obj['name']} · {obj['triangles']:,} tris")
            for issue in obj["issues"][:4]:
                icon = {"error": "ERROR", "warning": "INFO", "info": "DOT"}[issue["level"]]
                box.label(text=issue["code"].replace("_", " ").capitalize(), icon=icon)
        if len(rows) > 12 or any(len(o["issues"]) > 4 for o in rows):
            layout.label(text="Export the report for all results.")


classes = (PROPCHECK_OT_scan, PROPCHECK_OT_export, PROPCHECK_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    wm = bpy.types.WindowManager
    wm.propcheck_selected = BoolProperty(name="Selected Only", default=True)
    wm.propcheck_budget = IntProperty(name="Triangle Budget", default=15000, min=1)
    wm.propcheck_report = StringProperty(options={"SKIP_SAVE"})


def unregister():
    for prop in ("propcheck_report", "propcheck_budget", "propcheck_selected"):
        delattr(bpy.types.WindowManager, prop)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
