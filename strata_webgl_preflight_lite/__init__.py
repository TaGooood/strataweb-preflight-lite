bl_info = {
    "name": "StrataWeb Preflight Lite — Free WebGL/Three.js Auditor",
    "author": "Ethan Tang (Strata3D)",
    "version": (0, 2, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > StrataWeb Lite",
    "description": "Free WebGL/Three.js preflight audit for triangles, draw calls, scales, Principled BSDF, oversized textures & mobile LCP budget",
    "category": "Import-Export",
}

import json
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup


def _audit_meshes(context, selected_only: bool, max_tex_px: int):
    pool = context.selected_objects if selected_only else context.visible_objects
    meshes = [obj for obj in pool if obj.type == "MESH" and obj.data is not None]
    depsgraph = context.evaluated_depsgraph_get()
    total_tris = 0
    draw_calls = 0
    unapplied_scale = 0
    non_principled = set()
    oversized_textures = set()
    missing_ao = 0

    for obj in meshes:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mesh.calc_loop_triangles()
            total_tris += len(mesh.loop_triangles)
            draw_calls += max(1, len(obj.material_slots))
        finally:
            eval_obj.to_mesh_clear()

        if any(abs(s - 1.0) > 1e-3 for s in obj.scale):
            unapplied_scale += 1
        if not any(a.name.lower() in ("ao", "color_ao", "vertex_ao") for a in obj.data.color_attributes):
            missing_ao += 1

        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            if not any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes):
                non_principled.add(mat.name)
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image and max(node.image.size[0], node.image.size[1]) > max_tex_px:
                    oversized_textures.add(node.image.name)

    est_raw_mb = round((total_tris * 52) / (1024 * 1024), 2)
    est_draco_mb = round(est_raw_mb * 0.22, 2)
    issues = []
    if total_tris > 150000:
        issues.append(f"High tris ({total_tris:,} > 150k mobile budget)")
    if draw_calls > 80:
        issues.append(f"High draw calls ({draw_calls} > 80 target)")
    if unapplied_scale:
        issues.append(f"{unapplied_scale} meshes have unapplied scale")
    if non_principled:
        issues.append(f"{len(non_principled)} non-Principled materials")
    if oversized_textures:
        issues.append(f"{len(oversized_textures)} textures > {max_tex_px}px")

    grade = "FAIL" if (total_tris > 250000 or draw_calls > 150 or len(oversized_textures) > 2) else ("WARN" if issues else "PASS")
    return {
        "mesh_count": len(meshes),
        "total_tris": total_tris,
        "draw_calls": draw_calls,
        "missing_ao_count": missing_ao,
        "est_raw_mb": est_raw_mb,
        "est_draco_mb": est_draco_mb,
        "grade": grade,
        "issues": issues,
    }


class StrataLiteProps(PropertyGroup):
    selected_only: BoolProperty(name="Selected Meshes Only", default=False)
    max_texture_size: EnumProperty(
        name="Max Texture Px",
        items=[("1024", "1024 px", "Mobile budget"), ("2048", "2048 px", "HD budget")],
        default="2048",
    )
    last_audit_json: StringProperty(default="")


class STRATALITE_OT_audit(Operator):
    bl_idname = "stratalite.preflight_audit"
    bl_label = "Run WebGL Preflight Audit"

    def execute(self, context):
        props = context.scene.stratalite_props
        r = _audit_meshes(context, props.selected_only, int(props.max_texture_size))
        if r["mesh_count"] == 0:
            self.report({"WARNING"}, "No mesh objects found.")
            return {"CANCELLED"}
        props.last_audit_json = json.dumps(r)
        self.report({"INFO"}, f"Preflight [{r['grade']}]: {r['total_tris']:,} tris, {r['draw_calls']} draw calls (~{r['est_draco_mb']} MB Draco)")
        return {"FINISHED"}


class STRATALITE_PT_panel(Panel):
    bl_label = "StrataWeb Preflight Lite"
    bl_idname = "STRATALITE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "StrataWeb Lite"

    def draw(self, context):
        layout = self.layout
        props = context.scene.stratalite_props
        layout.prop(props, "selected_only")
        layout.prop(props, "max_texture_size")
        layout.operator("stratalite.preflight_audit", icon="VIEWZOOM")
        if props.last_audit_json:
            r = json.loads(props.last_audit_json)
            box = layout.box()
            box.label(text=f"Grade: {r['grade']} | Meshes: {r['mesh_count']}")
            box.label(text=f"Tris: {r['total_tris']:,} | Draw Calls: {r['draw_calls']}")
            box.label(text=f"Est. GLB: ~{r['est_raw_mb']} MB (~{r['est_draco_mb']} MB Draco)")
            box.label(text=f"Missing AO Attr: {r['missing_ao_count']}")
            for issue in r["issues"][:4]:
                box.label(text=f"! {issue}", icon="ERROR")


CLASSES = (StrataLiteProps, STRATALITE_OT_audit, STRATALITE_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.stratalite_props = bpy.props.PointerProperty(type=StrataLiteProps)


def unregister():
    del bpy.types.Scene.stratalite_props
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
