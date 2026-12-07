bl_info = {
    "name": "Quick Mesh Playblast (Anim & Focus Preview)",
    "author": "Pablo Tamariz",
    "version": (1, 2, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar (N) > 'Playblast' Tab",
    "description": "Fast animation and camera-focus playblasts via Viewport OpenGL, Workbench, EEVEE Next, or Cycles GPU with non-destructive scene restoration.",
    "warning": "",
    "doc_url": "https://github.com/PabloTamarizCajas/Blender_Quick_Playblast",
    "tracker_url": "https://github.com/PabloTamarizCajas/Blender_Quick_Playblast/issues",
    "category": "Render",
}

import bpy
from bpy.props import (
    StringProperty,
    IntProperty,
    FloatProperty,
    BoolProperty,
    EnumProperty,
    PointerProperty,
)
from bpy.types import Operator, Panel, PropertyGroup
import os
import sys
import time
import subprocess
from datetime import datetime


# ------------------------------------------------------------------------
# Property Group (Scene Settings)
# ------------------------------------------------------------------------
class QuickPlayblastSettings(PropertyGroup):
    engine_preset: EnumProperty(
        name="Render Engine",
        description="Choose which engine to use for the playblast preview",
        items=[
            (
                "VIEWPORT",
                "Viewport OpenGL (Mesh)",
                "Direct viewport OpenGL capture in camera view. Matches Workbench look without re-syncing the scene every frame (~1s/frame on heavy scenes)",
            ),
            (
                "VIEWPORT_EEVEE",
                "Viewport EEVEE (Shaders)",
                "Viewport capture in EEVEE Rendered mode: shows materials and transparency without final render overhead",
            ),
            (
                "WORKBENCH",
                "Workbench (Fast GPU - Mesh/Clay Only)",
                "Fastest full render mode for animation. Solid mesh, MatCap, and Cavity (~0.05s/frame)",
            ),
            (
                "EEVEE",
                "EEVEE Next (Pure GPU - Shaders & Lights)",
                "GPU-accelerated real-time shaders, shadows, and Depth of Field",
            ),
            (
                "CYCLES_FAST",
                "Cycles OptiX Fast (GPU RT - 8 samples)",
                "Uses GPU ray tracing with OptiX denoiser at 8 samples (~0.5s/frame)",
            ),
        ],
        default="VIEWPORT",
    )

    fast_crop_heavy: BoolProperty(
        name="Crop Heavy Meshes",
        description="Viewport modes only: temporarily crops very heavy animated meshes (e.g., simulated ground) to a radius around the camera. Non-destructive: removed automatically when finished",
        default=True,
    )

    fast_crop_radius: FloatProperty(
        name="Crop Radius (m)",
        description="Distance from the camera within which heavy meshes are kept",
        default=10.0,
        min=1.0,
        soft_max=100.0,
    )

    fast_heavy_threshold: IntProperty(
        name="Heavy Mesh Threshold (verts)",
        description="Animated meshes with more vertices than this threshold are cropped in Viewport modes",
        default=300000,
        min=10000,
    )

    resolution_preset: EnumProperty(
        name="Resolution",
        description="Output resolution for the preview playblast",
        items=[
            ("1080P", "1080p (1920px long edge)", "Sets the long edge to 1920 px while preserving scene aspect ratio (landscape or portrait)"),
            ("720P", "720p (1280px long edge)", "Sets the long edge to 1280 px while preserving scene aspect ratio"),
            ("SCENE", "Scene Resolution", "Keeps the resolution configured in your scene"),
        ],
        default="1080P",
    )

    shading_style: EnumProperty(
        name="Mesh Style",
        description="Visual shading style to evaluate silhouette and anatomy (applies to Workbench / Viewport Mesh)",
        items=[
            ("CLAY", "Clay Sculpt", "Sculpting MatCap with Cavity (highlights volume, edges, and creases)"),
            ("STUDIO", "Neutral Studio Grey", "Soft studio lighting with Cavity"),
            ("MATERIAL", "Material Colors", "Displays base material colors of characters and props"),
            ("SILHOUETTE", "Black Silhouette", "White background with black silhouette to verify pose readability"),
        ],
        default="CLAY",
    )

    render_scope: EnumProperty(
        name="Render Scope",
        description="Filter which objects appear in the playblast",
        items=[
            ("ALL", "All Meshes", "Renders all visible meshes in the scene (bones and rig controls are hidden)"),
            ("SELECTED", "Selected Character / Meshes Only", "Renders only the meshes belonging to the selected character or armature"),
        ],
        default="ALL",
    )

    use_dof: BoolProperty(
        name="Preview Focus (DOF)",
        description="Enables camera Depth of Field to check focus throughout the animation",
        default=True,
    )

    dof_fstop: FloatProperty(
        name="Aperture (f-stop)",
        description="Controls Depth of Field blur: lower values (e.g., 1.8) produce stronger background blur",
        default=2.8,
        min=0.1,
        max=64.0,
        step=10,
        precision=1,
    )

    frame_mode: EnumProperty(
        name="Frame Range",
        description="Which frames are rendered",
        items=[
            ("TIMELINE", "Full Timeline", "Uses the current scene start and end frame range"),
            ("CUSTOM", "Custom Range", "Specify a custom start and end frame range"),
        ],
        default="TIMELINE",
    )

    custom_frame_start: IntProperty(
        name="Start",
        description="First frame to render",
        default=1,
        min=0,
    )

    custom_frame_end: IntProperty(
        name="End",
        description="Last frame to render",
        default=120,
        min=0,
    )

    output_dir: StringProperty(
        name="Output Folder",
        description="Directory where preview videos and still images will be saved",
        subtype='DIR_PATH',
        default="//playblasts/",
    )

    auto_play: BoolProperty(
        name="Open Video on Finish",
        description="Automatically opens the system default media player when the playblast finishes",
        default=True,
    )

    last_rendered_file: StringProperty(
        name="Last Rendered File",
        description="Path of the most recently generated video or image",
        default="",
    )


# ------------------------------------------------------------------------
# Helper Utilities
# ------------------------------------------------------------------------
def _open_path(path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def get_effective_output_dir(context):
    props = context.scene.quick_playblast_settings
    raw_dir = props.output_dir.strip()
    if not raw_dir:
        raw_dir = "//playblasts/"

    if raw_dir.startswith("//"):
        blend_file = bpy.data.filepath
        if blend_file:
            base_dir = os.path.dirname(blend_file)
            sub_path = raw_dir[2:].lstrip("/\\")
            effective_dir = os.path.join(base_dir, sub_path)
        else:
            effective_dir = os.path.join(os.path.expanduser("~"), "Videos", "Blender_Playblasts")
    else:
        effective_dir = os.path.abspath(raw_dir)

    os.makedirs(effective_dir, exist_ok=True)
    return effective_dir


def get_base_name():
    blend_file = bpy.data.filepath
    if blend_file:
        name = os.path.splitext(os.path.basename(blend_file))[0]
    else:
        name = "Untitled_Scene"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{name}_playblast_{timestamp}"


def get_target_meshes_for_selection(context):
    selected_objs = context.selected_objects
    if not selected_objs:
        return []

    target_meshes = set()
    for obj in selected_objs:
        if obj.type == 'MESH':
            target_meshes.add(obj)
        elif obj.type == 'ARMATURE':
            for scene_obj in context.scene.objects:
                if scene_obj.type == 'MESH':
                    if scene_obj.parent == obj:
                        target_meshes.add(scene_obj)
                        continue
                    for mod in scene_obj.modifiers:
                        if mod.type == 'ARMATURE' and mod.object == obj:
                            target_meshes.add(scene_obj)
                            break
    return list(target_meshes)


def apply_resolution_preset(scene, preset):
    """1080P/720P: sets the long edge to 1920/1280 while preserving the scene aspect ratio."""
    if preset not in ('1080P', '720P'):
        return
    long_side = 1920 if preset == '1080P' else 1280
    rx, ry = scene.render.resolution_x, scene.render.resolution_y
    if rx >= ry:
        nx, ny = long_side, int(round(long_side * ry / rx))
    else:
        nx, ny = int(round(long_side * rx / ry)), long_side
    scene.render.resolution_x = nx - (nx % 2)
    scene.render.resolution_y = ny - (ny % 2)
    scene.render.resolution_percentage = 100


def _walk_layer_collections(lc):
    yield lc
    for child in lc.children:
        yield from _walk_layer_collections(child)


def _ensure_crop_group():
    name = "QPB_TempCrop"
    ng = bpy.data.node_groups.get(name)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    iface = ng.interface
    iface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    iface.new_socket('Center', in_out='INPUT', socket_type='NodeSocketObject')
    r = iface.new_socket('Radius', in_out='INPUT', socket_type='NodeSocketFloat')
    r.default_value = 10.0
    iface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')
    oi = N.new('GeometryNodeObjectInfo')
    oi.transform_space = 'RELATIVE'
    L.new(gi.outputs['Center'], oi.inputs['Object'])
    pos = N.new('GeometryNodeInputPosition')
    dist = N.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    L.new(pos.outputs[0], dist.inputs[0])
    L.new(oi.outputs['Location'], dist.inputs[1])
    cmp = N.new('FunctionNodeCompare')
    cmp.data_type = 'FLOAT'
    cmp.operation = 'GREATER_THAN'
    L.new(dist.outputs['Value'], cmp.inputs['A'])
    L.new(gi.outputs['Radius'], cmp.inputs['B'])
    dl = N.new('GeometryNodeDeleteGeometry')
    dl.domain = 'FACE'
    L.new(gi.outputs['Geometry'], dl.inputs['Geometry'])
    L.new(cmp.outputs[0], dl.inputs['Selection'])
    L.new(dl.outputs[0], go.inputs[0])
    return ng


def _find_view3d(context):
    """Returns (window, area, region) for the active 3D Viewport, or the largest one available."""
    if context.area and context.area.type == 'VIEW_3D':
        reg = next((r for r in context.area.regions if r.type == 'WINDOW'), None)
        if reg:
            return context.window, context.area, reg
    best = None
    for win in context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                size = area.width * area.height
                if best is None or size > best[0]:
                    best = (size, win, area)
    if not best:
        return None
    _, win, area = best
    reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
    return (win, area, reg) if reg else None


def _anim_hide_render_curves(obj):
    curves = []
    ad = obj.animation_data
    if not ad or not ad.action:
        return curves
    act = ad.action
    if hasattr(act, "layers") and len(act.layers):
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    if getattr(ad, "action_slot", None) is None or cb.slot == ad.action_slot:
                        curves += [fc for fc in cb.fcurves if fc.data_path == 'hide_render']
    elif hasattr(act, "fcurves"):
        curves += [fc for fc in act.fcurves if fc.data_path == 'hide_render']
    return curves


def run_viewport_playblast(context, props, f_start, f_end, is_animation, out_path):
    """Captures directly from the OpenGL viewport in camera view.
    - Mirrors exact render visibility (including animated hide_render keyframes).
    - Optionally crops heavy animated meshes to a radius around the camera.
    - Restores everything upon completion and returns the generated file path."""
    scene = context.scene
    found = _find_view3d(context)
    if not found:
        raise RuntimeError("An open 3D Viewport is required for Viewport OpenGL mode")
    win, area, region = found
    space = area.spaces.active
    r3d = space.region_3d
    shd = space.shading
    vl = context.view_layer
    rnd = scene.render
    use_eevee = (props.engine_preset == 'VIEWPORT_EEVEE')

    st = {
        'shd': {k: getattr(shd, k) for k in ('type', 'light', 'color_type', 'show_cavity', 'cavity_type',
                                            'background_type', 'show_object_outline', 'show_xray', 'use_dof')
                if hasattr(shd, k)},
        'studio': getattr(shd, 'studio_light', None),
        'single': tuple(shd.single_color), 'bg': tuple(shd.background_color),
        'persp': r3d.view_perspective, 'overlays': space.overlay.show_overlays,
        'local_cam': space.use_local_camera,
        'engine': rnd.engine, 'fmt': rnd.image_settings.file_format, 'color_mode': rnd.image_settings.color_mode,
        'fp': rnd.filepath, 'fs': scene.frame_start, 'fe': scene.frame_end, 'fc': scene.frame_current,
        'ff': (rnd.ffmpeg.format, rnd.ffmpeg.codec, rnd.ffmpeg.audio_codec, rnd.ffmpeg.constant_rate_factor),
        'res': (rnd.resolution_x, rnd.resolution_y, rnd.resolution_percentage),
        'eevee_vp': getattr(scene.eevee, 'taa_samples', None),
    }
    lc_state, obj_state, crop_mods = {}, {}, []
    anim_vis = []
    scope = None
    if props.render_scope == 'SELECTED':
        scope = set(get_target_meshes_for_selection(context)) or None

    def wanted(obj, hidden_render):
        vis = not hidden_render
        if scope is not None and obj.type == 'MESH':
            vis = vis and (obj in scope)
        return vis

    def vis_handler(sc, *args):
        f = sc.frame_current
        for obj, fc in anim_vis:
            want = wanted(obj, fc.evaluate(f) >= 0.5)
            if obj.hide_get() == want:
                try:
                    obj.hide_set(not want)
                except Exception:
                    pass

    try:
        # 1) Match viewport visibility to render visibility
        for lc in _walk_layer_collections(vl.layer_collection):
            lc_state[lc] = (lc.hide_viewport, lc.collection.hide_viewport)
            if lc.exclude:
                continue
            lc.collection.hide_viewport = False
            lc.hide_viewport = lc.collection.hide_render
        for obj in scene.objects:
            obj_state[obj] = (obj.hide_viewport, obj.hide_get())
            obj.hide_viewport = False
            try:
                obj.hide_set(not wanted(obj, obj.hide_render))
            except Exception:
                pass
            for fc in _anim_hide_render_curves(obj):
                anim_vis.append((obj, fc))
        if anim_vis:
            bpy.app.handlers.frame_change_pre.append(vis_handler)

        # 2) Temporarily crop heavy animated meshes around the camera
        if props.fast_crop_heavy and scene.camera:
            for obj in scene.objects:
                if obj.type != 'MESH' or obj.hide_render:
                    continue
                if len(obj.data.vertices) < props.fast_heavy_threshold:
                    continue
                deforming = any(m.show_viewport for m in obj.modifiers) or bool(obj.data.shape_keys)
                if not deforming:
                    continue
                ng = _ensure_crop_group()
                md = obj.modifiers.new("QPB_TempCrop", 'NODES')
                md.node_group = ng
                md.show_render = False
                ids = {i.name: i.identifier for i in ng.interface.items_tree if i.in_out == 'INPUT'}
                md[ids['Center']] = scene.camera
                md[ids['Radius']] = props.fast_crop_radius
                crop_mods.append((obj, md.name))

        # 3) Clean camera view setup
        space.use_local_camera = False
        r3d.view_perspective = 'CAMERA'
        space.overlay.show_overlays = False
        if hasattr(shd, 'show_xray'):
            shd.show_xray = False
        if use_eevee:
            rnd.engine = 'BLENDER_EEVEE_NEXT'
            if hasattr(scene.eevee, 'taa_samples'):
                scene.eevee.taa_samples = 8
            shd.type = 'RENDERED'
        else:
            shd.type = 'SOLID'
            style = props.shading_style
            if style == 'CLAY':
                shd.light = 'MATCAP'
                try:
                    shd.studio_light = 'clay_studio.exr'
                except Exception:
                    pass
                shd.show_cavity = True
                shd.cavity_type = 'BOTH'
                shd.show_object_outline = True
            elif style == 'STUDIO':
                shd.light = 'STUDIO'
                shd.color_type = 'SINGLE'
                shd.show_cavity = True
                shd.cavity_type = 'BOTH'
                shd.show_object_outline = False
            elif style == 'SILHOUETTE':
                shd.light = 'FLAT'
                shd.color_type = 'SINGLE'
                shd.single_color = (0.02, 0.02, 0.02)
                shd.show_cavity = False
                shd.background_type = 'VIEWPORT'
                shd.background_color = (1.0, 1.0, 1.0)
                shd.show_object_outline = False
            else:
                shd.light = 'STUDIO'
                shd.color_type = 'MATERIAL'
                shd.show_cavity = True
                shd.cavity_type = 'BOTH'
                shd.show_object_outline = False
            if hasattr(shd, 'use_dof'):
                shd.use_dof = bool(props.use_dof)

        # 4) Output configuration & OpenGL render
        apply_resolution_preset(scene, props.resolution_preset)
        if is_animation:
            scene.frame_start, scene.frame_end = f_start, f_end
            rnd.image_settings.file_format = 'FFMPEG'
            rnd.ffmpeg.format = 'MPEG4'
            rnd.ffmpeg.codec = 'H264'
            rnd.ffmpeg.constant_rate_factor = 'MEDIUM'
            rnd.ffmpeg.audio_codec = 'AAC'
            rnd.filepath = out_path
            with context.temp_override(window=win, area=area, region=region):
                bpy.ops.render.opengl(animation=True, view_context=True)
            result = rnd.frame_path(frame=f_start)
        else:
            rnd.image_settings.file_format = 'PNG'
            rnd.image_settings.color_mode = 'RGB'
            if anim_vis:
                vis_handler(scene)
            with context.temp_override(window=win, area=area, region=region):
                bpy.ops.render.opengl(write_still=False, view_context=True)
            bpy.data.images['Render Result'].save_render(out_path)
            result = out_path
        return result

    finally:
        try:
            bpy.app.handlers.frame_change_pre.remove(vis_handler)
        except ValueError:
            pass
        for obj, mname in crop_mods:
            md = obj.modifiers.get(mname)
            if md:
                obj.modifiers.remove(md)
        ng = bpy.data.node_groups.get("QPB_TempCrop")
        if ng and ng.users == 0:
            bpy.data.node_groups.remove(ng)
        for k, v in st['shd'].items():
            try:
                setattr(shd, k, v)
            except Exception:
                pass
        if st['studio']:
            try:
                shd.studio_light = st['studio']
            except Exception:
                pass
        shd.single_color = st['single']
        shd.background_color = st['bg']
        r3d.view_perspective = st['persp']
        space.overlay.show_overlays = st['overlays']
        space.use_local_camera = st['local_cam']
        rnd.engine = st['engine']
        rnd.image_settings.file_format = st['fmt']
        try:
            rnd.image_settings.color_mode = st['color_mode']
        except Exception:
            pass
        rnd.filepath = st['fp']
        scene.frame_start, scene.frame_end = st['fs'], st['fe']
        rnd.ffmpeg.format, rnd.ffmpeg.codec, rnd.ffmpeg.audio_codec, rnd.ffmpeg.constant_rate_factor = st['ff']
        rnd.resolution_x, rnd.resolution_y, rnd.resolution_percentage = st['res']
        if st['eevee_vp'] is not None:
            scene.eevee.taa_samples = st['eevee_vp']
        for lc, (lhv, chv) in lc_state.items():
            lc.hide_viewport = lhv
            lc.collection.hide_viewport = chv
        for obj, (hv, hg) in obj_state.items():
            try:
                obj.hide_viewport = hv
                obj.hide_set(hg)
            except Exception:
                pass
        scene.frame_set(st['fc'])


def write_status(out_dir, data):
    """Writes a JSON summary of the last playblast result (useful for pipeline automation)."""
    try:
        import json
        with open(os.path.join(out_dir, "_last_playblast.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ------------------------------------------------------------------------
# Main Operator: Render Playblast
# ------------------------------------------------------------------------
class OBJECT_OT_quick_playblast_render(Operator):
    bl_idname = "render.quick_mesh_playblast"
    bl_label = "Render Quick Playblast"
    bl_description = "Renders a 1080p/720p playblast at maximum speed and restores your original scene settings intact"
    bl_options = {'REGISTER'}

    is_animation: BoolProperty(
        name="Is Animation",
        description="True to render the frame range as an MP4 video; False for a single-frame PNG still",
        default=True,
    )

    frame_start_override: IntProperty(
        name="Start (override)",
        description="If >= 0, overrides the panel range start frame (useful for scripts)",
        default=-1,
    )

    frame_end_override: IntProperty(
        name="End (override)",
        description="If >= 0, overrides the panel range end frame (useful for scripts)",
        default=-1,
    )

    name_suffix: StringProperty(
        name="Suffix",
        description="Optional text appended to the output filename (useful for scripts)",
        default="",
    )

    def execute(self, context):
        scene = context.scene
        props = scene.quick_playblast_settings

        # Verify active camera
        cam = scene.camera
        if not cam or cam.type != 'CAMERA':
            self.report({'ERROR'}, "No active camera in the scene. Add a camera and set it as active (Ctrl+0).")
            return {'CANCELLED'}

        out_dir = get_effective_output_dir(context)
        base_name = get_base_name()
        if self.name_suffix:
            base_name = f"{base_name}_{self.name_suffix}"
        start_time = time.time()

        # Determine frame range
        if self.is_animation:
            if props.frame_mode == 'CUSTOM':
                f_start = props.custom_frame_start
                f_end = max(props.custom_frame_start, props.custom_frame_end)
            else:
                f_start = scene.frame_start
                f_end = scene.frame_end
        else:
            f_start = scene.frame_current
            f_end = scene.frame_current
        if self.is_animation and self.frame_start_override >= 0:
            f_start = self.frame_start_override
        if self.is_animation and self.frame_end_override >= 0:
            f_end = max(f_start, self.frame_end_override)

        # VIEWPORT OPENGL MODE
        if props.engine_preset in ('VIEWPORT', 'VIEWPORT_EEVEE'):
            if self.is_animation:
                out_path = os.path.join(out_dir, f"{base_name}_")
            else:
                out_path = os.path.join(out_dir, f"{base_name}_frame{scene.frame_current:04d}.png")
            try:
                final_filepath = run_viewport_playblast(context, props, f_start, f_end, self.is_animation, out_path)
            except Exception as e:
                write_status(out_dir, {"ok": False, "error": str(e)})
                self.report({'ERROR'}, f"Error during playblast: {e}")
                return {'CANCELLED'}
            elapsed = time.time() - start_time
            n = (f_end - f_start + 1) if self.is_animation else 1
            write_status(out_dir, {"ok": True, "file": final_filepath, "frame_start": f_start, "frame_end": f_end,
                                   "seconds": round(elapsed, 1), "seconds_per_frame": round(elapsed / max(n, 1), 2),
                                   "engine": props.engine_preset, "finished": datetime.now().isoformat(timespec="seconds")})
            if final_filepath and os.path.exists(final_filepath):
                props.last_rendered_file = final_filepath
                self.report({'INFO'}, f"Playblast finished in {elapsed:.1f}s ({elapsed / max(n, 1):.2f}s/frame): {os.path.basename(final_filepath)}")
                if props.auto_play:
                    try:
                        _open_path(final_filepath)
                    except Exception:
                        pass
            else:
                self.report({'INFO'}, f"Playblast processed in {elapsed:.1f}s.")
            return {'FINISHED'}

        # 1. SAVE ORIGINAL SCENE STATE
        orig_engine = scene.render.engine
        orig_res_x = scene.render.resolution_x
        orig_res_y = scene.render.resolution_y
        orig_res_pct = scene.render.resolution_percentage
        orig_format = scene.render.image_settings.file_format
        orig_filepath = scene.render.filepath
        orig_f_start = scene.frame_start
        orig_f_end = scene.frame_end

        # Original FFMPEG settings
        orig_ffmpeg_format = scene.render.ffmpeg.format
        orig_ffmpeg_codec = scene.render.ffmpeg.codec
        orig_ffmpeg_audio = scene.render.ffmpeg.audio_codec

        # Original Workbench shading
        shd = scene.display.shading
        orig_shd_light = shd.light
        orig_shd_studio = getattr(shd, 'studio_light', 'clay_studio.exr')
        orig_shd_color = getattr(shd, 'color_type', 'MATERIAL')
        orig_shd_cavity = shd.show_cavity
        orig_shd_cavity_type = getattr(shd, 'cavity_type', 'BOTH')
        orig_shd_dof = shd.use_dof
        orig_shd_outline = getattr(shd, 'show_object_outline', False)

        # Original EEVEE settings
        orig_eevee_samples = getattr(scene.eevee, 'taa_render_samples', 64) if hasattr(scene, 'eevee') else 64

        # Original Cycles settings
        orig_cycles_device = getattr(scene.cycles, 'device', 'GPU') if hasattr(scene, 'cycles') else 'GPU'
        orig_cycles_samples = getattr(scene.cycles, 'samples', 128) if hasattr(scene, 'cycles') else 128
        orig_cycles_denoising = getattr(scene.cycles, 'use_denoising', True) if hasattr(scene, 'cycles') else True
        orig_cycles_denoiser = getattr(scene.cycles, 'denoiser', 'OPTIX') if hasattr(scene, 'cycles') else 'OPTIX'

        # Original Camera DOF
        orig_cam_dof_use = cam.data.dof.use_dof
        orig_cam_dof_fstop = cam.data.dof.aperture_fstop

        # Original Object render visibility
        orig_hide_render = {obj: obj.hide_render for obj in scene.objects}

        final_filepath = None

        try:
            # 2. APPLY PLAYBLAST SETTINGS FOR THE CHOSEN ENGINE
            if props.engine_preset == 'WORKBENCH':
                scene.render.engine = 'BLENDER_WORKBENCH'

                # Workbench shading style
                if props.shading_style == 'CLAY':
                    shd.light = 'MATCAP'
                    try:
                        shd.studio_light = 'clay_studio.exr'
                    except Exception:
                        pass
                    shd.show_cavity = True
                    shd.cavity_type = 'BOTH'
                    shd.cavity_ridge_factor = 1.5
                    shd.cavity_valley_factor = 1.5
                    shd.show_object_outline = True
                elif props.shading_style == 'STUDIO':
                    shd.light = 'STUDIO'
                    shd.color_type = 'SINGLE'
                    shd.show_cavity = True
                    shd.cavity_type = 'BOTH'
                    shd.show_object_outline = False
                elif props.shading_style == 'MATERIAL':
                    shd.light = 'STUDIO'
                    shd.color_type = 'MATERIAL'
                    shd.show_cavity = True
                    shd.cavity_type = 'BOTH'
                    shd.show_object_outline = False
                elif props.shading_style == 'SILHOUETTE':
                    shd.light = 'FLAT'
                    shd.color_type = 'SINGLE'
                    shd.single_color = (0.02, 0.02, 0.02)
                    shd.show_cavity = False
                    shd.show_object_outline = False

                if props.use_dof:
                    shd.use_dof = True

            elif props.engine_preset == 'EEVEE':
                scene.render.engine = 'BLENDER_EEVEE_NEXT'
                if hasattr(scene.eevee, 'taa_render_samples'):
                    scene.eevee.taa_render_samples = 8

            elif props.engine_preset == 'CYCLES_FAST':
                scene.render.engine = 'CYCLES'
                if hasattr(scene, 'cycles'):
                    scene.cycles.device = 'GPU'
                    scene.cycles.samples = 8
                    scene.cycles.use_denoising = True
                    scene.cycles.denoiser = 'OPTIX'

            # Resolution
            apply_resolution_preset(scene, props.resolution_preset)

            scene.frame_start = f_start
            scene.frame_end = f_end

            # Camera & DOF (Focus)
            if props.use_dof:
                cam.data.dof.use_dof = True
                cam.data.dof.aperture_fstop = props.dof_fstop
            else:
                cam.data.dof.use_dof = False

            # Selection Isolation (if enabled)
            if props.render_scope == 'SELECTED':
                valid_meshes = get_target_meshes_for_selection(context)
                if valid_meshes:
                    for obj in scene.objects:
                        if obj.type == 'MESH':
                            obj.hide_render = (obj not in valid_meshes)

            # Output Format
            if self.is_animation:
                scene.render.image_settings.file_format = 'FFMPEG'
                scene.render.ffmpeg.format = 'MPEG4'
                scene.render.ffmpeg.codec = 'H264'
                scene.render.ffmpeg.audio_codec = 'AAC'
                scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
                try:
                    scene.render.ffmpeg.ffmpeg_preset = 'REALTIME'
                except Exception:
                    pass
                scene.render.filepath = os.path.join(out_dir, f"{base_name}_")
            else:
                scene.render.image_settings.file_format = 'PNG'
                scene.render.image_settings.color_mode = 'RGB'
                scene.render.filepath = os.path.join(out_dir, f"{base_name}_frame{scene.frame_current:04d}.png")

            # Snapshot directory before render to detect output file
            pre_files = set(os.listdir(out_dir))

            # 3. EXECUTE RENDER
            if self.is_animation:
                bpy.ops.render.render(animation=True)
            else:
                bpy.ops.render.render(write_still=True)

            # Locate generated file
            post_files = set(os.listdir(out_dir))
            new_files = post_files - pre_files

            if new_files:
                candidate = max(new_files, key=lambda f: os.path.getmtime(os.path.join(out_dir, f)))
                final_filepath = os.path.join(out_dir, candidate)
            else:
                if not self.is_animation:
                    candidate = f"{base_name}_frame{scene.frame_current:04d}.png"
                    cand_path = os.path.join(out_dir, candidate)
                    if os.path.exists(cand_path):
                        final_filepath = cand_path
                else:
                    for f in os.listdir(out_dir):
                        if f.startswith(base_name) and f.endswith(".mp4"):
                            final_filepath = os.path.join(out_dir, f)
                            break

        except Exception as e:
            self.report({'ERROR'}, f"Error during playblast: {str(e)}")
            return {'CANCELLED'}

        finally:
            # 4. RESTORE ALL ORIGINAL SCENE SETTINGS
            scene.render.engine = orig_engine
            scene.render.resolution_x = orig_res_x
            scene.render.resolution_y = orig_res_y
            scene.render.resolution_percentage = orig_res_pct
            scene.render.image_settings.file_format = orig_format
            scene.render.filepath = orig_filepath
            scene.frame_start = orig_f_start
            scene.frame_end = orig_f_end

            try:
                scene.render.ffmpeg.format = orig_ffmpeg_format
                scene.render.ffmpeg.codec = orig_ffmpeg_codec
                scene.render.ffmpeg.audio_codec = orig_ffmpeg_audio
            except Exception:
                pass

            # Restore EEVEE
            if hasattr(scene, 'eevee') and hasattr(scene.eevee, 'taa_render_samples'):
                scene.eevee.taa_render_samples = orig_eevee_samples

            # Restore Cycles
            if hasattr(scene, 'cycles'):
                scene.cycles.device = orig_cycles_device
                scene.cycles.samples = orig_cycles_samples
                scene.cycles.use_denoising = orig_cycles_denoising
                scene.cycles.denoiser = orig_cycles_denoiser

            # Restore Workbench shading
            try:
                shd.light = orig_shd_light
                if hasattr(shd, 'studio_light'):
                    shd.studio_light = orig_shd_studio
                if hasattr(shd, 'color_type'):
                    shd.color_type = orig_shd_color
                shd.show_cavity = orig_shd_cavity
                if hasattr(shd, 'cavity_type'):
                    shd.cavity_type = orig_shd_cavity_type
                shd.use_dof = orig_shd_dof
                if hasattr(shd, 'show_object_outline'):
                    shd.show_object_outline = orig_shd_outline
            except Exception:
                pass

            # Restore Camera
            if cam:
                cam.data.dof.use_dof = orig_cam_dof_use
                cam.data.dof.aperture_fstop = orig_cam_dof_fstop

            # Restore Object visibility
            for obj, hide_val in orig_hide_render.items():
                if obj and obj.name in scene.objects:
                    obj.hide_render = hide_val

        elapsed = time.time() - start_time
        write_status(out_dir, {"ok": bool(final_filepath), "file": final_filepath, "frame_start": f_start, "frame_end": f_end,
                               "seconds": round(elapsed, 1), "engine": props.engine_preset,
                               "finished": datetime.now().isoformat(timespec="seconds")})

        if final_filepath and os.path.exists(final_filepath):
            props.last_rendered_file = final_filepath
            self.report({'INFO'}, f"Playblast finished in {elapsed:.1f}s: {os.path.basename(final_filepath)}")

            if props.auto_play:
                try:
                    _open_path(final_filepath)
                except Exception:
                    pass
        else:
            self.report({'INFO'}, f"Playblast processed in {elapsed:.1f}s.")

        return {'FINISHED'}


# ------------------------------------------------------------------------
# Operator: Focus Camera on Selected Object
# ------------------------------------------------------------------------
class OBJECT_OT_quick_playblast_focus_selected(Operator):
    bl_idname = "render.quick_playblast_focus_selected"
    bl_label = "Focus Camera on Selected"
    bl_description = "Sets the selected object or character as the active camera focus target and enables Depth of Field"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cam = context.scene.camera
        if not cam or cam.type != 'CAMERA':
            self.report({'ERROR'}, "No active camera in the scene.")
            return {'CANCELLED'}

        sel = context.active_object
        if not sel:
            self.report({'WARNING'}, "Select an object or character to focus on.")
            return {'CANCELLED'}

        if sel == cam:
            self.report({'WARNING'}, "Select the target object or character to focus on, not the camera itself.")
            return {'CANCELLED'}

        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = sel
        context.scene.quick_playblast_settings.use_dof = True

        self.report({'INFO'}, f"Camera '{cam.name}' focused on '{sel.name}'.")
        return {'FINISHED'}


# ------------------------------------------------------------------------
# Operator: Calculate Focus Distance to Selected Object
# ------------------------------------------------------------------------
class OBJECT_OT_quick_playblast_calc_distance(Operator):
    bl_idname = "render.quick_playblast_calc_distance"
    bl_label = "Set Distance to Selected"
    bl_description = "Calculates the exact distance between the active camera and the selected object"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cam = context.scene.camera
        sel = context.active_object
        if not cam or not sel or sel == cam:
            self.report({'WARNING'}, "Select an active camera and a target reference object.")
            return {'CANCELLED'}

        dist = (cam.matrix_world.translation - sel.matrix_world.translation).length
        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = None
        cam.data.dof.focus_distance = dist
        context.scene.quick_playblast_settings.use_dof = True

        self.report({'INFO'}, f"Focus distance set to {dist:.2f} meters.")
        return {'FINISHED'}


# ------------------------------------------------------------------------
# Operator: Open Last Rendered Playblast
# ------------------------------------------------------------------------
class OBJECT_OT_quick_playblast_open_last(Operator):
    bl_idname = "render.quick_playblast_open_last"
    bl_label = "Open Last Playblast"
    bl_description = "Opens the most recently rendered video or image in the system default player"
    bl_options = {'REGISTER'}

    def execute(self, context):
        props = context.scene.quick_playblast_settings
        filepath = props.last_rendered_file
        if not filepath or not os.path.exists(filepath):
            self.report({'WARNING'}, "No recent playblast found in this session.")
            return {'CANCELLED'}

        try:
            _open_path(filepath)
        except Exception as e:
            self.report({'ERROR'}, f"Could not open file: {e}")
            return {'CANCELLED'}

        return {'FINISHED'}


# ------------------------------------------------------------------------
# Operator: Open Playblasts Folder
# ------------------------------------------------------------------------
class OBJECT_OT_quick_playblast_open_folder(Operator):
    bl_idname = "render.quick_playblast_open_folder"
    bl_label = "Open Folder"
    bl_description = "Opens the playblasts output folder in the system file explorer"
    bl_options = {'REGISTER'}

    def execute(self, context):
        out_dir = get_effective_output_dir(context)
        try:
            _open_path(out_dir)
        except Exception as e:
            self.report({'ERROR'}, f"Could not open folder: {e}")
            return {'CANCELLED'}

        return {'FINISHED'}


# ------------------------------------------------------------------------
# 3D Viewport Sidebar (N) Panel
# ------------------------------------------------------------------------
class VIEW3D_PT_quick_mesh_playblast(Panel):
    bl_label = "Quick Mesh Playblast"
    bl_idname = "VIEW3D_PT_quick_mesh_playblast"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Playblast'

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        props = scene.quick_playblast_settings
        cam = scene.camera

        # --------------------------------------------------
        # MAIN ACTIONS (1-CLICK)
        # --------------------------------------------------
        box_main = layout.box()
        col = box_main.column(align=True)

        btn_anim = col.operator(
            "render.quick_mesh_playblast",
            text="Render Playblast (MP4)",
            icon='RENDER_ANIMATION',
        )
        btn_anim.is_animation = True
        col.scale_y = 1.8

        col_still = box_main.column(align=True)
        btn_still = col_still.operator(
            "render.quick_mesh_playblast",
            text="Render Current Frame (PNG)",
            icon='RENDER_STILL',
        )
        btn_still.is_animation = False
        col_still.scale_y = 1.3

        # --------------------------------------------------
        # ENGINE & ACCELERATION
        # --------------------------------------------------
        box_engine = layout.box()
        box_engine.label(text="Engine & Acceleration", icon='RESTRICT_RENDER_OFF')
        box_engine.prop(props, "engine_preset", text="")

        # --------------------------------------------------
        # RESOLUTION & SCOPE
        # --------------------------------------------------
        box_res = layout.box()
        box_res.label(text="Resolution & Scope", icon='PREFERENCES')
        col_res = box_res.column(align=True)
        col_res.prop(props, "resolution_preset", text="")
        col_res.prop(props, "render_scope", text="")

        # Frame Range
        row_fr = box_res.row(align=True)
        row_fr.prop(props, "frame_mode", expand=True)
        if props.frame_mode == 'CUSTOM':
            row_range = box_res.row(align=True)
            row_range.prop(props, "custom_frame_start")
            row_range.prop(props, "custom_frame_end")
        else:
            row_info = box_res.row()
            row_info.enabled = False
            row_info.label(text=f"Frames: {scene.frame_start} - {scene.frame_end} ({scene.frame_end - scene.frame_start + 1} frames)")

        # --------------------------------------------------
        # MESH SHADING STYLE (WORKBENCH / VIEWPORT)
        # --------------------------------------------------
        if props.engine_preset in ('WORKBENCH', 'VIEWPORT'):
            box_shd = layout.box()
            box_shd.label(text="Mesh Style", icon='SHADING_SOLID')
            box_shd.prop(props, "shading_style", text="")

        if props.engine_preset in ('VIEWPORT', 'VIEWPORT_EEVEE'):
            box_fast = layout.box()
            box_fast.label(text="Viewport Speed Optimization", icon='SORTTIME')
            box_fast.prop(props, "fast_crop_heavy")
            if props.fast_crop_heavy:
                col_fast = box_fast.column(align=True)
                col_fast.prop(props, "fast_crop_radius")
                col_fast.prop(props, "fast_heavy_threshold")

        # --------------------------------------------------
        # CAMERA & FOCUS (DOF)
        # --------------------------------------------------
        box_cam = layout.box()
        row_cam_header = box_cam.row(align=True)
        row_cam_header.label(text="Camera & Focus", icon='CAMERA_DATA')

        if cam:
            box_cam.label(text=f"Active Camera: {cam.name}", icon='CHECKMARK')

            box_cam.prop(props, "use_dof")

            if props.use_dof:
                col_dof = box_cam.column(align=True)
                col_dof.prop(props, "dof_fstop")

                col_focus = box_cam.column(align=True)
                col_focus.prop(cam.data.dof, "focus_object", text="Focus Object")

                if not cam.data.dof.focus_object:
                    col_focus.prop(cam.data.dof, "focus_distance", text="Distance")

                row_actions = box_cam.row(align=True)
                row_actions.operator("render.quick_playblast_focus_selected", text="Focus Selected", icon='EYEDROPPER')
                row_actions.operator("render.quick_playblast_calc_distance", text="Distance", icon='DRIVER_DISTANCE')
        else:
            box_cam.alert = True
            box_cam.label(text="No active camera in the scene", icon='ERROR')

        # --------------------------------------------------
        # OUTPUT & PLAYBACK
        # --------------------------------------------------
        box_out = layout.box()
        box_out.label(text="Output & Playback", icon='FILE_FOLDER')
        box_out.prop(props, "output_dir", text="")
        box_out.prop(props, "auto_play")

        row_play = box_out.row(align=True)
        row_play.operator("render.quick_playblast_open_last", text="Open Video", icon='PLAY')
        row_play.operator("render.quick_playblast_open_folder", text="Open Folder", icon='FOLDER_REDIRECT')


# ------------------------------------------------------------------------
# Class Registration
# ------------------------------------------------------------------------
classes = (
    QuickPlayblastSettings,
    OBJECT_OT_quick_playblast_render,
    OBJECT_OT_quick_playblast_focus_selected,
    OBJECT_OT_quick_playblast_calc_distance,
    OBJECT_OT_quick_playblast_open_last,
    OBJECT_OT_quick_playblast_open_folder,
    VIEW3D_PT_quick_mesh_playblast,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.quick_playblast_settings = PointerProperty(type=QuickPlayblastSettings)


def unregister():
    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
    if hasattr(bpy.types.Scene, "quick_playblast_settings"):
        try:
            del bpy.types.Scene.quick_playblast_settings
        except Exception:
            pass


if __name__ == "__main__":
    register()
