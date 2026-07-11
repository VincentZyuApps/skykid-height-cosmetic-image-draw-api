# 本文件负责 Blender 路径解析、预览图居中和渲染脚本生成。
from __future__ import annotations

from pathlib import Path
from typing import Any

from PyQt6.QtGui import QImage


DEFAULT_BLENDER_EXE = Path("blender")


def resolve_blender_exe(value: str = "") -> Path:
    text = value.strip()
    if not text:
        return DEFAULT_BLENDER_EXE
    path = Path(text)
    if path.is_dir():
        path = path / "blender.exe"
    if not path.exists():
        raise FileNotFoundError(f"找不到 Blender：{path}")
    return path


def center_preview_png(path: Path, padding: int = 32) -> None:
    image = QImage(str(path))
    if image.isNull():
        raise RuntimeError(f"3D 预览图后处理失败，无法读取 PNG：{path}")
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width = image.width()
    height = image.height()
    has_transparency = False
    for y in range(height):
        for x in range(width):
            if image.pixelColor(x, y).alpha() < 255:
                has_transparency = True
                break
        if has_transparency:
            break

    def is_model_pixel(x: int, y: int) -> bool:
        color = image.pixelColor(x, y)
        if has_transparency:
            return color.alpha() > 0
        return color.red() + color.green() + color.blue() > 18

    min_x = width
    min_y = height
    max_x = -1
    max_y = -1
    for y in range(height):
        for x in range(width):
            if is_model_pixel(x, y):
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    if max_x < min_x or max_y < min_y:
        raise RuntimeError(f"3D 预览图后处理失败，没有检测到非透明像素：{path}")
    crop = image.copy(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)
    scale = min((width - padding * 2) / max(crop.width(), 1), (height - padding * 2) / max(crop.height(), 1))
    target_width = max(1, int(crop.width() * scale))
    target_height = max(1, int(crop.height() * scale))
    crop = crop.scaled(target_width, target_height)
    canvas = QImage(width, height, QImage.Format.Format_RGBA8888)
    canvas.fill(0)
    x = (width - target_width) // 2
    y = (height - target_height) // 2
    for cy in range(target_height):
        for cx in range(target_width):
            canvas.setPixelColor(x + cx, y + cy, crop.pixelColor(cx, cy))
    if not canvas.save(str(path)):
        raise RuntimeError(f"3D 预览图后处理失败，无法写入 PNG：{path}")


def write_blender_preview_script(
    path: Path,
    obj_path: Path,
    preview_path: Path,
    mode: str,
    texture_path: Path | None = None,
    material_info: dict[str, Any] | None = None,
) -> None:
    texture_line = f'texture_path = Path(r"{texture_path}")' if texture_path else "texture_path = None"
    material_line = f"material_info = {material_info or {}}"
    script = f'''
import math
from pathlib import Path

import bpy
from mathutils import Vector

obj_path = Path(r"{obj_path}")
preview_path = Path(r"{preview_path}")
mode = "{mode}"
{texture_line}
{material_line}
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
try:
    bpy.ops.wm.obj_import(filepath=str(obj_path))
except Exception:
    bpy.ops.import_scene.obj(filepath=str(obj_path))
mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
material = bpy.data.materials.new("SkyMeshPreview_" + mode)
wire_material = None
if mode == "color":
    if texture_path is None or not texture_path.exists():
        raise RuntimeError(f"彩色预览缺少贴图 PNG: {{texture_path}}")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    image_node = nodes.new(type="ShaderNodeTexImage")
    image_node.image = bpy.data.images.load(str(texture_path))
    image_node.extension = "REPEAT"
    image_node.interpolation = "Closest"
    shader_name = str(material_info.get("shader", "")).casefold()
    if "ice" in shader_name or "glacier" in shader_name:
        bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
        ramp = nodes.new(type="ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (0.10, 0.44, 0.70, 1.0)
        ramp.color_ramp.elements[1].position = 0.82
        ramp.color_ramp.elements[1].color = (0.78, 0.96, 1.0, 1.0)
        material.node_tree.links.new(image_node.outputs["Color"], ramp.inputs["Fac"])
        material.node_tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.2
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.22
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.22
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.31
        material.node_tree.links.new(bsdf.outputs["BSDF"], output_node.inputs["Surface"])
    else:
        emission_node = nodes.new(type="ShaderNodeEmission")
        emission_node.inputs["Strength"].default_value = 1.0
        material.node_tree.links.new(image_node.outputs["Color"], emission_node.inputs["Color"])
        material.node_tree.links.new(emission_node.outputs["Emission"], output_node.inputs["Surface"])
elif mode == "wire":
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    base_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    base_bsdf.inputs["Base Color"].default_value = (0.025, 0.045, 0.070, 1.0)
    base_bsdf.inputs["Roughness"].default_value = 0.72
    material.node_tree.links.new(base_bsdf.outputs["BSDF"], output_node.inputs["Surface"])
    wire_material = bpy.data.materials.new("SkyMeshPreviewWireEdges")
    wire_material.use_nodes = True
    nodes = wire_material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    emission_node = nodes.new(type="ShaderNodeEmission")
    emission_node.inputs["Color"].default_value = (0.16, 0.82, 1.0, 1.0)
    emission_node.inputs["Strength"].default_value = 2.2
    wire_material.node_tree.links.new(emission_node.outputs["Emission"], output_node.inputs["Surface"])
else:
    material.diffuse_color = (0.82, 0.86, 0.92, 1.0)
points = []
for obj in mesh_objects:
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.material_index = 0
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for vertex in obj.data.vertices:
        co = obj.matrix_world @ vertex.co
        if all(math.isfinite(v) for v in (co.x, co.y, co.z)):
            points.append(co)
if points:
    def trimmed_axis(values):
        values = sorted(values)
        if len(values) < 20:
            return values[0], values[-1]
        low = values[int(len(values) * 0.01)]
        high = values[int(len(values) * 0.99)]
        return low, high

    min_x, max_x = trimmed_axis([p.x for p in points])
    min_y, max_y = trimmed_axis([p.y for p in points])
    min_z, max_z = trimmed_axis([p.z for p in points])
    min_v = Vector((min_x, min_y, min_z))
    max_v = Vector((max_x, max_y, max_z))
    center = (min_v + max_v) * 0.5
    size = max((max_v - min_v).x, (max_v - min_v).y, (max_v - min_v).z) or 1.0
    for obj in mesh_objects:
        for vertex in obj.data.vertices:
            vertex.co = (vertex.co - center) / size * 3.0
        obj.data.update()
if mode == "wire" and wire_material is not None:
    for obj in list(mesh_objects):
        wire_obj = obj.copy()
        wire_obj.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(wire_obj)
        wire_obj.data.materials.clear()
        wire_obj.data.materials.append(wire_material)
        modifier = wire_obj.modifiers.new(name="PolygonEdges", type="WIREFRAME")
        modifier.thickness = 0.012
        modifier.use_even_offset = True
        modifier.use_replace = True
camera_data = bpy.data.cameras.new("PreviewCamera")
camera = bpy.data.objects.new("PreviewCamera", camera_data)
bpy.context.scene.collection.objects.link(camera)
bpy.context.scene.camera = camera
fit_points = []
for obj in mesh_objects:
    for vertex in obj.data.vertices:
        co = obj.matrix_world @ vertex.co
        if all(math.isfinite(v) for v in (co.x, co.y, co.z)):
            fit_points.append(co)
def sky_viewer_direction(yaw, pitch):
    pitch = max(-1.45, min(1.45, pitch))
    cp = math.cos(pitch)
    direction = Vector((cp * math.cos(yaw), math.sin(pitch), cp * math.sin(yaw)))
    if direction.length < 0.000001:
        return Vector((-0.6, -0.35, -0.6)).normalized()
    return direction.normalized()

def point_camera_at(camera_obj, target):
    direction = target - camera_obj.location
    camera_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

def add_sun(name, color, energy, direction):
    light_data = bpy.data.lights.new(name, type="SUN")
    light = bpy.data.objects.new(name, light_data)
    bpy.context.scene.collection.objects.link(light)
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    light_data.color = color
    light_data.energy = energy
    return light

if fit_points:
    min_v = Vector((min(p.x for p in fit_points), min(p.y for p in fit_points), min(p.z for p in fit_points)))
    max_v = Vector((max(p.x for p in fit_points), max(p.y for p in fit_points), max(p.z for p in fit_points)))
    center = (min_v + max_v) * 0.5
    span = max_v - min_v
    radius = max(span.x, span.y, span.z) * 0.5
    if radius <= 0 or not math.isfinite(radius):
        radius = 0.5
    yaw = -2.3561944902
    pitch = -0.35
    distance = max(radius * 3.4, 0.35)
    forward = sky_viewer_direction(yaw, pitch)
    camera.location = center - (forward * distance)
    point_camera_at(camera, center)
    camera_data.angle = math.radians(55)
    camera_data.clip_start = max(0.001, distance * 0.0005)
    camera_data.clip_end = max(5000, radius * 100)
    print(f"camera frame: center={{center}} radius={{radius}} distance={{distance}} location={{camera.location}} points={{len(fit_points)}}")
else:
    camera.location = (0, -6, 2.2)
    point_camera_at(camera, Vector((0, 0, 0)))
    camera_data.angle = math.radians(55)

bpy.context.scene.render.engine = "BLENDER_EEVEE"
bpy.context.scene.view_settings.view_transform = "Standard"
bpy.context.scene.view_settings.look = "Medium High Contrast"
bpy.context.scene.view_settings.exposure = 0
bpy.context.scene.view_settings.gamma = 1
bpy.context.scene.world = bpy.data.worlds.new("SkyPreviewWorld")
bpy.context.scene.world.color = (0.46, 0.46, 0.46)
key_dir = sky_viewer_direction(-2.0344439358, -0.52)
fill_dir = Vector((-key_dir.x * 0.35, -0.5, -key_dir.z * 0.35)).normalized()
add_sun("SkyViewerKeyLight", (0.96, 0.96, 0.96), 3.2, key_dir)
add_sun("SkyViewerFillLight", (0.59, 0.63, 0.69), 1.4, fill_dir)
light_data = bpy.data.lights.new("PreviewSoftBox", type="AREA")
light = bpy.data.objects.new("PreviewSoftBox", light_data)
bpy.context.scene.collection.objects.link(light)
light.location = camera.location
if fit_points:
    point_camera_at(light, center)
light_data.energy = 180
light_data.size = 5
bpy.context.scene.render.resolution_x = 768
bpy.context.scene.render.resolution_y = 768
bpy.context.scene.render.film_transparent = True
bpy.context.scene.render.filepath = str(preview_path)
bpy.ops.render.render(write_still=True)
for obj in mesh_objects:
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
bpy.context.view_layer.update()
for window in bpy.context.window_manager.windows:
    for area in window.screen.areas:
        if area.type != "VIEW_3D":
            continue
        region = next((item for item in area.regions if item.type == "WINDOW"), None)
        space = area.spaces.active
        if region is None or space is None:
            continue
        space.shading.type = "MATERIAL"
        with bpy.context.temp_override(window=window, area=area, region=region, space_data=space):
            try:
                bpy.ops.view3d.view_camera()
                bpy.ops.view3d.view_selected(use_all_regions=False)
            except Exception as exc:
                print(f"设置 Blender 初始视角失败: {{exc}}")
'''
    path.write_text(script.lstrip(), encoding="utf-8")
