"""Fabrique un jeu de photos de synthèse pour tester la chaîne sans photos réelles.

Un objet texturé (rocher déformé avec un bloc accolé), posé sur un sol texturé, est rendu
depuis deux tours de caméra. La géométrie est connue : on peut donc comparer la
reconstruction à la vérité.

    blender -b --factory-startup --python tools/make_synthetic_views.py -- <dossier de sortie> \
        [--views 24] [--width 1600] [--height 1200] [--samples 48] [--threads 12] [--gpu 1]

Écrit <sortie>/images/view_XXX.jpg, <sortie>/ground_truth.json et la géométrie vraie :
<sortie>/truth_rock.ply et <sortie>/truth_block.ply (les deux parties de l'objet, repère de la scène,
Z vers le haut, sol à Z = 0). Relancé sur un dossier complet, il ne refait que ces fichiers.
--gpu 1 rend avec Cycles oneAPI sur le GPU Intel. Une vue déjà rendue n'est pas refaite.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("donner le dossier de sortie après --")
    opts = {"out": argv[0], "views": 24, "width": 1600, "height": 1200, "samples": 48, "threads": 12, "gpu": 0}
    i = 1
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key in opts and i + 1 < len(argv):
            opts[key] = int(argv[i + 1])
            i += 2
        else:
            raise SystemExit(f"option inconnue : {argv[i]}")
    return opts


def _material(name, noise_scale, detail_scale, colors):
    """Matériau mat à texture procédurale à deux échelles : beaucoup de points d'intérêt, aucun reflet."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 1.0
    for spec in ("Specular IOR Level", "Specular"):
        if spec in bsdf.inputs:
            bsdf.inputs[spec].default_value = 0.0
            break
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 10.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    elements[0].position, elements[0].color = 0.30, colors[0]
    elements[1].position, elements[1].color = 0.70, colors[-1]
    for k, col in enumerate(colors[1:-1], start=1):
        e = elements.new(0.30 + 0.40 * k / (len(colors) - 1))
        e.color = col
    nt.links.new(noise.outputs["Fac" if "Fac" in noise.outputs else 0], ramp.inputs[0])
    fine = nt.nodes.new("ShaderNodeTexVoronoi")
    fine.inputs["Scale"].default_value = detail_scale
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.55
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(fine.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def main():
    o = _args()
    out = os.path.abspath(o["out"])
    img_dir = os.path.join(out, "images")
    os.makedirs(img_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # L'objet : un rocher (sphère déformée) et un bloc accolé qui casse la symétrie.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.0, location=(0, 0, 1.0))
    rock = bpy.context.object
    tex = bpy.data.textures.new("relief", "CLOUDS")
    tex.noise_scale = 0.7
    mod = rock.modifiers.new("relief", "DISPLACE")
    mod.texture, mod.strength = tex, 0.30
    bpy.ops.object.modifier_apply(modifier="relief")
    bpy.ops.mesh.primitive_cube_add(size=0.9, location=(1.05, 0.15, 0.45))
    block = bpy.context.object
    block.rotation_euler = (0, 0, 0.4)
    bpy.context.view_layer.update()
    # Géométrie vraie, partie par partie (le bloc entre dans le rocher : la surface visible est leur union).
    for part, fname in ((rock, "truth_rock.ply"), (block, "truth_block.ply")):
        bpy.ops.object.select_all(action="DESELECT")
        part.select_set(True)
        bpy.context.view_layer.objects.active = part
        bpy.ops.wm.ply_export(filepath=os.path.join(out, fname), export_selected_objects=True,
                              apply_modifiers=True, forward_axis="Y", up_axis="Z", export_normals=False,
                              export_uv=False, export_colors="NONE", ascii_format=False)
    bpy.ops.object.select_all(action="DESELECT")
    rock.select_set(True)
    block.select_set(True)
    bpy.context.view_layer.objects.active = rock
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = "objet"
    bpy.ops.object.shade_smooth()
    obj.data.materials.clear()
    obj.data.materials.append(_material("objet", 3.0, 28.0, [
        (0.55, 0.12, 0.08, 1), (0.85, 0.62, 0.20, 1), (0.15, 0.40, 0.45, 1), (0.92, 0.90, 0.82, 1)]))

    # Le sol, texturé lui aussi : il aide l'alignement, comme un vrai sol.
    bpy.ops.mesh.primitive_plane_add(size=9.0, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "sol"
    ground.data.materials.append(_material("sol", 7.0, 45.0, [
        (0.30, 0.27, 0.22, 1), (0.52, 0.47, 0.38, 1), (0.20, 0.24, 0.18, 1)]))

    # Lumière diffuse : ciel uniforme et soleil large, donc des ombres douces.
    world = bpy.data.worlds.new("ciel")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.88, 0.92, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scene.world = world
    sun = bpy.data.objects.new("soleil", bpy.data.lights.new("soleil", "SUN"))
    sun.data.energy, sun.data.angle = 2.0, math.radians(35)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)

    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.lens, cam.data.sensor_width = 35.0, 36.0
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    if o["gpu"]:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "ONEAPI"
        prefs.get_devices()
        found = False
        for dev in prefs.devices:
            dev.use = dev.type == "ONEAPI"
            found = found or dev.use
        if found:
            scene.cycles.device = "GPU"
        print("RESULT périphérique de rendu :", scene.cycles.device, flush=True)
    scene.cycles.samples = o["samples"]
    scene.cycles.use_denoising = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = o["threads"]
    scene.render.resolution_x, scene.render.resolution_y = o["width"], o["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95

    # Deux tours : les deux tiers des vues à 20° d'élévation, le reste à 50°, décalé d'un demi-pas.
    low = max(3, round(o["views"] * 2 / 3))
    high = o["views"] - low
    target = Vector((0.2, 0.0, 0.85))
    radius = 4.6
    poses = []
    for ring, (count, elev) in enumerate(((low, 20.0), (high, 50.0))):
        for k in range(count):
            az = 2 * math.pi * (k + 0.5 * ring) / count
            e = math.radians(elev)
            poses.append((az, e))
    views = []
    for i, (az, e) in enumerate(poses):
        pos = target + Vector((radius * math.cos(e) * math.cos(az), radius * math.cos(e) * math.sin(az), radius * math.sin(e)))
        cam.location = pos
        cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
        name = f"view_{i:03d}.jpg"
        scene.render.filepath = os.path.join(img_dir, name)
        if not (os.path.exists(scene.render.filepath) and os.path.getsize(scene.render.filepath) > 10000):
            bpy.ops.render.render(write_still=True)
        views.append({"name": name, "azimuth_deg": round(math.degrees(az), 2), "elevation_deg": round(math.degrees(e), 2),
                      "position": [round(c, 4) for c in pos]})
        print(f"RESULT vue {i + 1}/{len(poses)}", flush=True)

    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    size = [max(c[a] for c in corners) - min(c[a] for c in corners) for a in range(3)]
    truth = {
        "object_size_m": [round(s, 4) for s in size],
        "object_triangles": sum(len(p.vertices) - 2 for p in obj.data.polygons),
        "focal_px": round(cam.data.lens / cam.data.sensor_width * o["width"], 2),
        "image_size": [o["width"], o["height"]],
        "camera_radius_m": radius,
        "views": views,
    }
    with open(os.path.join(out, "ground_truth.json"), "w", encoding="utf-8") as f:
        json.dump(truth, f, indent=1)
    print("RESULT terminé :", len(views), "vues, objet de", truth["object_size_m"], "m", flush=True)


main()
