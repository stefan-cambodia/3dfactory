# Ramène un fichier 3D (.blend, .glb, .gltf, .obj, .fbx, .ply, .stl, .usd*) à un OBJ, entrée commune de la finition.
#
#   blender -b [fichier.blend] --factory-startup --python to_obj.py -- --input <fichier> --out <dossier>
#
# Un .blend est ouvert par Blender lui-même (passé avant --python) ; les autres formats sont importés dans une
# scène vide. Seuls les maillages visibles sont gardés, modificateurs appliqués, repère de Blender (Z vers le
# haut, mètres). Les images de couleur sont écrites à part (chemin absolu dans le MTL) : la conversion en JPEG
# par Pillow et la réécriture du MTL se font hors de Blender (processing/model_import.py), car Blender ajoute à
# ses JPEG un profil ICC que Godot refuse.
# Dernière ligne de la sortie : RESULT <json>.
import json
import os
import sys
import time

import bpy

IMPORTERS = {
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".ply": lambda p: bpy.ops.wm.ply_import(filepath=p),
    ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
    ".usd": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usda": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usdc": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usdz": lambda p: bpy.ops.wm.usd_import(filepath=p),
}


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"input": None, "out": None}
    for i in range(0, len(argv) - 1, 2):
        opts[argv[i].lstrip("-")] = argv[i + 1]
    if not opts["input"] or not opts["out"]:
        raise SystemExit("--input et --out sont obligatoires")
    return opts


def _color_images(objects):
    """Images branchées (directement ou non) sur la couleur de base des matériaux de ces objets."""
    found = {}
    for ob in objects:
        for slot in ob.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image is not None:
                    found[node.image.name] = node.image
    return list(found.values())


def main():
    o = _args()
    out = os.path.abspath(o["out"])
    os.makedirs(out, exist_ok=True)
    src = os.path.abspath(o["input"])
    ext = os.path.splitext(src)[1].lower()
    t = time.perf_counter()
    result = {"input": src, "blender": bpy.app.version_string}
    if ext == ".blend":
        if os.path.abspath(bpy.data.filepath) != src:
            raise SystemExit("un .blend doit être ouvert par Blender : blender -b fichier.blend --python …")
        scene = bpy.context.scene
        result["unit_scale"] = scene.unit_settings.scale_length
        result["unit_system"] = scene.unit_settings.system
    elif ext in IMPORTERS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        IMPORTERS[ext](src)
    else:
        raise SystemExit(f"format non pris en charge : {ext}")
    # Courbes, textes et surfaces visibles comptent aussi : l'export OBJ les convertit en maillage.
    kinds = {"MESH", "CURVE", "SURFACE", "META", "FONT"}
    objects = [ob for ob in bpy.context.view_layer.objects if ob.type in kinds and ob.visible_get()]
    result["objects"] = len(objects)
    result["hidden_or_other"] = len(bpy.context.view_layer.objects) - len(objects)
    if not objects:
        raise SystemExit("aucun maillage visible dans le fichier")
    images = []
    for im in _color_images(objects):
        path = bpy.path.abspath(im.filepath) if im.filepath else ""
        if im.packed_file is not None or not os.path.isfile(path):
            # Image empaquetée dans le fichier, ou calculée : écrite telle quelle, au format de Blender.
            fmt = im.file_format if im.file_format in ("PNG", "JPEG") else "PNG"
            path = os.path.join(out, f"image_{len(images):02d}.{'jpg' if fmt == 'JPEG' else 'png'}")
            try:
                im.filepath_raw = path
                im.file_format = fmt
                im.save()
            except RuntimeError as exc:
                images.append({"name": im.name, "error": str(exc)[:200]})
                continue
        im.filepath = path
        images.append({"name": im.name, "path": path, "size": list(im.size)})
    result["images"] = images
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    obj_path = os.path.join(out, "model.obj")
    bpy.ops.wm.obj_export(filepath=obj_path, export_selected_objects=True, apply_modifiers=True,
                          export_materials=True, path_mode="ABSOLUTE", forward_axis="Y", up_axis="Z",
                          export_uv=True, export_normals=True, export_triangulated_mesh=True)
    result["obj"] = obj_path
    result["seconds"] = round(time.perf_counter() - t, 2)
    print("RESULT " + json.dumps(result), flush=True)


main()
