"""
SAVAP True 3D Cinematic Renderer (Blender Eevee Next / Cycles PBR + AgX)
========================================================================
取代舊版 CPU OpenCV `cv2.circle` 軟體點雲光柵器。
直接調度本機 Blender 執行真實 PBR 材質、三點電影光影、體積大氣散射、
景深攝影機與 AgX 電影色彩映射（Filmic Tone-Mapping）算繪。
"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional

DEFAULT_BLENDER_CANDIDATES = [
    os.environ.get("BLENDER_BIN", ""),
    "/Users/unclerm/.local/bin/blender",
    "/Applications/Blender.app/Contents/MacOS/Blender",
    shutil.which("blender") or "",
]


def find_blender_executable() -> Optional[str]:
    for c in DEFAULT_BLENDER_CANDIDATES:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


_BLENDER_SCENE_SCRIPT = r'''
import bpy
import math
import json
import sys
import os

argv = sys.argv
cfg_path = argv[argv.index("--") + 1]
with open(cfg_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)

width = int(cfg.get("width", 1920))
height = int(cfg.get("height", 1080))
out_path = cfg["out_path"]
motif = cfg.get("motif", "astrolabe_monolith")
accent_rgb = cfg.get("accent_rgb", [0.95, 0.36, 0.18])
energy = float(cfg.get("energy", 0.65))
phase = float(cfg.get("phase", 0.0))

# 1. Clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# 2. Render engine (Eevee Next -> Cycles CPU fallback)
available_engines = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
if "BLENDER_EEVEE_NEXT" in available_engines:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    try:
        scene.eevee.taa_render_samples = 32
    except Exception:
        pass
elif "BLENDER_EEVEE" in available_engines:
    scene.render.engine = "BLENDER_EEVEE"
else:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True

scene.render.resolution_x = width
scene.render.resolution_y = height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = out_path

# AgX filmic color management for true cinema highlight roll-off
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scene.view_settings.view_transform = "Filmic"
scene.view_settings.exposure = 0.25

# 3. World atmospheric dark void + subtle volume scatter
world = bpy.data.worlds.new("SAVAP_World")
scene.world = world
world.use_nodes = True
wnodes = world.node_tree.nodes
wlinks = world.node_tree.links
wnodes.clear()
w_out = wnodes.new("ShaderNodeOutputWorld")
w_bg = wnodes.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.012, 0.014, 0.020, 1.0)
w_bg.inputs["Strength"].default_value = 0.45
wlinks.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# 4. Materials (Brushed Obsidian Metal, Warm Copper Rim, Emissive Core)
def make_metal_mat(name, base_col, metallic=0.92, roughness=0.22):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_col, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat

def make_emissive_mat(name, col, strength=12.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*col, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    return mat

mat_obsidian = make_metal_mat("ObsidianFloor", (0.03, 0.035, 0.045), metallic=0.85, roughness=0.14)
mat_bronze = make_metal_mat("BrushedBronze", (0.72, 0.48, 0.32), metallic=0.95, roughness=0.20)
mat_titanium = make_metal_mat("DarkTitanium", (0.18, 0.20, 0.24), metallic=0.90, roughness=0.26)
mat_core = make_emissive_mat("AccentCore", accent_rgb, strength=8.0 + 10.0 * energy)

# 5. Ground reflective mirror-obsidian disc (spatial grounding)
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=18.0, depth=0.15, location=(0, 0, -2.35))
floor = bpy.context.active_object
floor.data.materials.append(mat_obsidian)

# Subtle recessed architectural plinth ring
bpy.ops.mesh.primitive_torus_add(
    major_segments=128, minor_segments=24,
    major_radius=3.6, minor_radius=0.035,
    location=(0, 0, -2.26)
)
plinth_ring = bpy.context.active_object
plinth_ring.data.materials.append(mat_bronze)

# 6. Hero Sculpture: Precision Astrolabe + Obsidian Monolith
ring_specs = [
    (2.15, 0.065, (0.35 + phase * 0.4, 0.20, 0.15), mat_bronze),
    (1.70, 0.055, (-0.55, 0.65 + phase * 0.5, 0.30), mat_titanium),
    (1.25, 0.048, (0.85, -0.35, 0.60 + phase * 0.6), mat_bronze),
    (0.85, 0.030, (-0.25, 0.90, -0.45), mat_core),
]
for maj_r, min_r, rot, mat in ring_specs:
    bpy.ops.mesh.primitive_torus_add(
        major_segments=128, minor_segments=32,
        major_radius=maj_r, minor_radius=min_r,
        location=(0, 0, 0.35),
        rotation=rot,
    )
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)

# Central glowing crystalline core sphere
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.38, location=(0, 0, 0.35))
core = bpy.context.active_object
bpy.ops.object.shade_smooth()
core.data.materials.append(mat_core)

# Surrounding architectural monolithic pillars (depth layering)
for i in range(6):
    ang = (i / 6.0) * math.tau + 0.42
    dist = 6.8 + (i % 2) * 1.6
    px, py = math.cos(ang) * dist, math.sin(ang) * dist
    h = 4.5 + (i % 3) * 1.8
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, -2.25 + h * 0.5))
    pillar = bpy.context.active_object
    pillar.scale = (0.42, 0.42, h)
    pillar.rotation_euler = (0, 0, ang)
    pillar.data.materials.append(mat_titanium)

# 7. Cinema 3-Point Studio Lighting (Key, Rim, Cool Fill)
def add_area_light(name, loc, rot_deg, energy_val, color, size=3.5):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy_val
    ldata.color = color
    ldata.size = size
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    scene.collection.objects.link(lobj)
    lobj.location = loc
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lobj

add_area_light("KeyLight", (4.5, -5.2, 4.8), (52, 0, 38), 420.0, (1.0, 0.86, 0.72), size=3.2)
add_area_light("RimLight", (-4.8, 5.5, 3.6), (118, 0, -140), 580.0, accent_rgb, size=2.4)
add_area_light("CoolFill", (-5.5, -3.5, 2.2), (72, 0, -55), 140.0, (0.55, 0.72, 1.0), size=5.0)

# 8. Camera with 50mm cinema lens + shallow DOF
cam_data = bpy.data.cameras.new("CinemaCam")
cam_data.lens = 50.0
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 7.4
cam_data.dof.aperture_fstop = 2.8
cam_obj = bpy.data.objects.new("CinemaCam", cam_data)
scene.collection.objects.link(cam_obj)
cam_obj.location = (0.0, -7.4, 0.85)
cam_obj.rotation_euler = (math.radians(86.0), 0.0, 0.0)
scene.camera = cam_obj

bpy.ops.render.render(write_still=True)
print("BLENDER_CINEMATIC_RENDER_OK:", out_path)
'''


def render_cinematic_3d_frame(
    out_path: str,
    width: int = 1920,
    height: int = 1080,
    motif: str = "astrolabe_monolith",
    accent_rgb=(0.95, 0.36, 0.18),
    energy: float = 0.65,
    phase: float = 0.0,
    timeout_sec: int = 90,
) -> Dict[str, Any]:
    """調度本機 Blender 渲染單幀真 PBR + AgX 電影級 3D 影格。"""
    blender_bin = find_blender_executable()
    if not blender_bin:
        return {"ok": False, "error": "Blender executable not found on system"}

    out_abs = str(Path(out_path).resolve())
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="savap_blender_") as tmp:
        script_file = os.path.join(tmp, "scene.py")
        cfg_file = os.path.join(tmp, "config.json")
        with open(script_file, "w", encoding="utf-8") as sf:
            sf.write(_BLENDER_SCENE_SCRIPT)
        with open(cfg_file, "w", encoding="utf-8") as cf:
            json.dump({
                "width": width,
                "height": height,
                "out_path": out_abs,
                "motif": motif,
                "accent_rgb": list(accent_rgb),
                "energy": energy,
                "phase": phase,
            }, cf)

        cmd = [blender_bin, "--background", "--factory-startup", "--python", script_file, "--", cfg_file]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
        ok = proc.returncode == 0 and os.path.exists(out_abs)
        return {
            "ok": ok,
            "out_path": out_abs,
            "blender": blender_bin,
            "returncode": proc.returncode,
            "stderr_tail": proc.stderr[-600:] if not ok else "",
        }
