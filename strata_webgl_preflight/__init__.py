# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Haishan Tang

import json
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup


def _target_meshes(context, selected_only: bool):
    if selected_only:
        pool = list(context.selected_objects)
    else:
        pool = [obj for obj in context.view_layer.objects if obj.visible_get()]
    return [obj for obj in pool if obj.type == "MESH" and obj.data is not None]


def _audit_meshes(context, selected_only: bool, max_tex_px: int, tri_budget: int, draw_call_budget: int):
    meshes = _target_meshes(context, selected_only)
    depsgraph = context.evaluated_depsgraph_get()

    total_tris = 0
    draw_calls = 0
    unapplied_scale_objs = []
    non_principled_mats = set()
    non_principled_objs = set()
    oversized_textures = set()
    oversized_tex_objs = set()
    missing_uv_objs = []
    missing_ao_count = 0
    mesh_stats = []

    for obj in meshes:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mesh.calc_loop_triangles()
            obj_tris = len(mesh.loop_triangles)
        finally:
            eval_obj.to_mesh_clear()

        obj_dc = max(1, len(obj.material_slots))
        total_tris += obj_tris
        draw_calls += obj_dc
        mesh_stats.append({"name": obj.name, "tris": obj_tris, "draw_calls": obj_dc})

        if any(abs(s - 1.0) > 1e-3 for s in obj.scale):
            unapplied_scale_objs.append(obj.name)

        if len(obj.data.uv_layers) == 0:
            missing_uv_objs.append(obj.name)

        if not any(a.name.lower() in ("ao", "color_ao", "vertex_ao") for a in obj.data.color_attributes):
            missing_ao_count += 1

        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            nodes = mat.node_tree.nodes
            if not any(n.type == "BSDF_PRINCIPLED" for n in nodes):
                non_principled_mats.add(mat.name)
                non_principled_objs.add(obj.name)
            for node in nodes:
                if node.type == "TEX_IMAGE" and node.image:
                    w, h = node.image.size[0], node.image.size[1]
                    if max(w, h) > max_tex_px:
                        oversized_textures.add(f"{node.image.name} ({w}x{h})")
                        oversized_tex_objs.add(obj.name)

    mesh_stats.sort(key=lambda item: item["tris"], reverse=True)
    est_raw_mb = round((total_tris * 52) / (1024 * 1024), 2)
    est_draco_mb = round(est_raw_mb * 0.25, 2)

    issues = []
    if total_tris > tri_budget:
        issues.append(f"Triangles {total_tris:,} > {tri_budget:,} budget")
    if draw_calls > draw_call_budget:
        issues.append(f"Draw calls {draw_calls} > {draw_call_budget} budget")
    if unapplied_scale_objs:
        issues.append(f"{len(unapplied_scale_objs)} meshes have unapplied scale")
    if non_principled_mats:
        issues.append(f"{len(non_principled_mats)} non-Principled BSDF materials")
    if oversized_textures:
        issues.append(f"{len(oversized_textures)} textures exceed {max_tex_px}px")
    if missing_uv_objs:
        issues.append(f"{len(missing_uv_objs)} meshes have no UV map")

    severe = (
        total_tris > int(tri_budget * 1.75)
        or draw_calls > int(draw_call_budget * 2)
        or len(oversized_textures) > 2
    )
    grade = "FAIL" if severe else ("WARN" if issues else "PASS")

    return {
        "mesh_count": len(meshes),
        "total_tris": total_tris,
        "draw_calls": draw_calls,
        "missing_ao_count": missing_ao_count,
        "est_raw_mb": est_raw_mb,
        "est_draco_mb": est_draco_mb,
        "grade": grade,
        "issues": issues,
        "unapplied_scale_objs": unapplied_scale_objs,
        "non_principled_objs": sorted(non_principled_objs),
        "oversized_tex_objs": sorted(oversized_tex_objs),
        "missing_uv_objs": missing_uv_objs,
        "top_meshes": mesh_stats[:5],
    }


def _select_objects_by_names(context, names):
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in context.view_layer.objects:
        obj.select_set(False)
    selected = []
    for name in names:
        obj = context.scene.objects.get(name)
        if obj and obj.name in context.view_layer.objects and obj.visible_get():
            obj.select_set(True)
            selected.append(obj)
    if selected:
        context.view_layer.objects.active = selected[0]
    return len(selected)


class StrataPreflightProps(PropertyGroup):
    selected_only: BoolProperty(
        name="Selected Meshes Only",
        description="Audit only currently selected mesh objects instead of all visible meshes",
        default=False,
    )
    tri_budget: IntProperty(
        name="Triangle Budget",
        description="Target maximum evaluated triangle count for real-time WebGL delivery",
        default=150000,
        min=1000,
        max=5000000,
        step=5000,
    )
    draw_call_budget: IntProperty(
        name="Draw-Call Budget",
        description="Target maximum material-slot draw calls for mobile WebGL",
        default=80,
        min=1,
        max=2000,
    )
    max_texture_size: EnumProperty(
        name="Max Texture Size",
        description="Flag image textures larger than this pixel dimension",
        items=[
            ("1024", "1024 px (Mobile)", "Flag textures larger than 1024 px"),
            ("2048", "2048 px (Standard)", "Flag textures larger than 2048 px"),
            ("4096", "4096 px (Desktop)", "Flag textures larger than 4096 px"),
        ],
        default="2048",
    )
    last_audit_json: StringProperty(default="")


class STRATA_PREFLIGHT_OT_audit(Operator):
    bl_idname = "strata_preflight.audit"
    bl_label = "Run WebGL Preflight Audit"
    bl_description = "Inspect evaluated triangles, draw calls, scales, UVs, Principled BSDF materials, and textures"

    def execute(self, context):
        props = context.scene.strata_preflight_props
        report = _audit_meshes(
            context,
            props.selected_only,
            int(props.max_texture_size),
            props.tri_budget,
            props.draw_call_budget,
        )
        if report["mesh_count"] == 0:
            self.report({"WARNING"}, "No visible mesh objects found to audit.")
            return {"CANCELLED"}
        props.last_audit_json = json.dumps(report)
        self.report(
            {"INFO"},
            f"WebGL Preflight [{report['grade']}]: {report['total_tris']:,} tris, "
            f"{report['draw_calls']} draw calls (~{report['est_draco_mb']} MB Draco)",
        )
        return {"FINISHED"}


class STRATA_PREFLIGHT_OT_select_issue(Operator):
    bl_idname = "strata_preflight.select_issue"
    bl_label = "Select Flagged Meshes"
    bl_description = "Select meshes flagged by the last WebGL Preflight Audit"
    bl_options = {"REGISTER", "UNDO"}

    issue_kind: EnumProperty(
        name="Issue Category",
        items=[
            ("SCALE", "Unapplied Scale", "Select meshes with non-1.0 scale"),
            ("MATERIAL", "Non-Principled Material", "Select meshes using non-Principled BSDF materials"),
            ("TEXTURE", "Oversized Texture", "Select meshes using textures above the pixel budget"),
            ("NO_UV", "Missing UV Map", "Select meshes without UV layers"),
        ],
        default="SCALE",
    )

    def execute(self, context):
        props = context.scene.strata_preflight_props
        if not props.last_audit_json:
            self.report({"WARNING"}, "Run the WebGL Preflight Audit first.")
            return {"CANCELLED"}
        report = json.loads(props.last_audit_json)
        mapping = {
            "SCALE": report.get("unapplied_scale_objs", []),
            "MATERIAL": report.get("non_principled_objs", []),
            "TEXTURE": report.get("oversized_tex_objs", []),
            "NO_UV": report.get("missing_uv_objs", []),
        }
        names = mapping.get(self.issue_kind, [])
        count = _select_objects_by_names(context, names)
        if count == 0:
            self.report({"INFO"}, "No visible objects matched that issue category.")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Selected {count} flagged mesh(es).")
        return {"FINISHED"}


class STRATA_PREFLIGHT_OT_select_mesh(Operator):
    bl_idname = "strata_preflight.select_mesh"
    bl_label = "Select Mesh"
    bl_description = "Select this mesh in the 3D Viewport"
    bl_options = {"REGISTER", "UNDO"}

    object_name: StringProperty(name="Object Name", default="")

    def execute(self, context):
        count = _select_objects_by_names(context, [self.object_name])
        if count == 0:
            self.report({"WARNING"}, f"Object '{self.object_name}' is not visible in this view layer.")
            return {"CANCELLED"}
        return {"FINISHED"}


class STRATA_PREFLIGHT_OT_fix_scales(Operator):
    bl_idname = "strata_preflight.fix_scales"
    bl_label = "Apply Unapplied Scales (Multi-User Safe)"
    bl_description = "Make shared mesh data single-user where needed and apply non-1.0 object scales"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.strata_preflight_props
        meshes = _target_meshes(context, props.selected_only)
        to_fix = [obj for obj in meshes if any(abs(s - 1.0) > 1e-3 for s in obj.scale)]
        if not to_fix:
            self.report({"INFO"}, "All target meshes already have 1.0 scale.")
            return {"FINISHED"}

        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        prev_selected = list(context.selected_objects)
        prev_active = context.view_layer.objects.active
        unlinked = 0
        fixed = 0

        try:
            for obj in to_fix:
                if obj.data.users > 1:
                    obj.data = obj.data.copy()
                    unlinked += 1
                with context.temp_override(
                    active_object=obj,
                    object=obj,
                    selected_objects=[obj],
                    selected_editable_objects=[obj],
                ):
                    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
                fixed += 1
        finally:
            for obj in context.view_layer.objects:
                obj.select_set(False)
            for obj in prev_selected:
                if obj.name in context.view_layer.objects:
                    obj.select_set(True)
            if prev_active and prev_active.name in context.view_layer.objects:
                context.view_layer.objects.active = prev_active

        report = _audit_meshes(
            context,
            props.selected_only,
            int(props.max_texture_size),
            props.tri_budget,
            props.draw_call_budget,
        )
        props.last_audit_json = json.dumps(report)
        self.report(
            {"INFO"},
            f"Applied scale on {fixed} mesh(es) ({unlinked} multi-user datablock(s) unlinked). Grade: {report['grade']}",
        )
        return {"FINISHED"}


class STRATA_PREFLIGHT_PT_panel(Panel):
    bl_label = "StrataWeb WebGL Preflight"
    bl_idname = "STRATA_PREFLIGHT_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "WebGL Preflight"

    def draw(self, context):
        layout = self.layout
        props = context.scene.strata_preflight_props

        col = layout.column(align=True)
        col.prop(props, "selected_only")
        col.prop(props, "tri_budget")
        col.prop(props, "draw_call_budget")
        col.prop(props, "max_texture_size")

        layout.separator()
        row = layout.row(align=True)
        row.scale_y = 1.25
        row.operator("strata_preflight.audit", icon="VIEWZOOM")

        if not props.last_audit_json:
            return

        report = json.loads(props.last_audit_json)
        grade = report["grade"]
        grade_icon = "CHECKMARK" if grade == "PASS" else ("ERROR" if grade == "WARN" else "CANCEL")

        box = layout.box()
        box.label(text=f"Grade: {grade}  |  Meshes: {report['mesh_count']}", icon=grade_icon)
        box.label(text=f"Triangles: {report['total_tris']:,}  |  Draw Calls: {report['draw_calls']}")
        box.label(text=f"Est. GLB: ~{report['est_raw_mb']} MB (~{report['est_draco_mb']} MB Draco)")
        box.label(text=f"Missing Vertex AO Attr: {report['missing_ao_count']}")

        if report["issues"]:
            issue_box = layout.box()
            issue_box.label(text="Detected Issues", icon="INFO")
            for issue in report["issues"]:
                issue_box.label(text=issue, icon="DOT")

            if report.get("unapplied_scale_objs"):
                row = issue_box.row(align=True)
                op = row.operator("strata_preflight.select_issue", text="Select Unapplied Scales", icon="RESTRICT_SELECT_OFF")
                op.issue_kind = "SCALE"
                issue_box.operator("strata_preflight.fix_scales", icon="CHECKMARK")
            if report.get("non_principled_objs"):
                op = issue_box.operator("strata_preflight.select_issue", text="Select Non-Principled", icon="MATERIAL")
                op.issue_kind = "MATERIAL"
            if report.get("oversized_tex_objs"):
                op = issue_box.operator("strata_preflight.select_issue", text="Select Oversized Textures", icon="IMAGE_DATA")
                op.issue_kind = "TEXTURE"
            if report.get("missing_uv_objs"):
                op = issue_box.operator("strata_preflight.select_issue", text="Select Missing UVs", icon="UV")
                op.issue_kind = "NO_UV"

        top_meshes = report.get("top_meshes", [])
        if top_meshes:
            top_box = layout.box()
            top_box.label(text="Top Heaviest Meshes", icon="MESH_DATA")
            for item in top_meshes:
                op = top_box.operator(
                    "strata_preflight.select_mesh",
                    text=f"{item['name']} ({item['tris']:,} tris, {item['draw_calls']} DC)",
                    icon="OBJECT_DATAMODE",
                )
                op.object_name = item["name"]


CLASSES = (
    StrataPreflightProps,
    STRATA_PREFLIGHT_OT_audit,
    STRATA_PREFLIGHT_OT_select_issue,
    STRATA_PREFLIGHT_OT_select_mesh,
    STRATA_PREFLIGHT_OT_fix_scales,
    STRATA_PREFLIGHT_PT_panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.strata_preflight_props = bpy.props.PointerProperty(type=StrataPreflightProps)


def unregister():
    if hasattr(bpy.types.Scene, "strata_preflight_props"):
        del bpy.types.Scene.strata_preflight_props
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
