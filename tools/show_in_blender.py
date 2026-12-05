# Ouvre un ou plusieurs modèles (GLB, glTF, OBJ, FBX…) dans Blender avec son interface, côte à côte, en vue
# « matériau », cadrés. Utilisé par l'interface (bouton « Ouvrir dans Blender ») :
#   blender --python tools/show_in_blender.py -- a.glb [b.glb ...]
import os
import sys

import bpy

paths = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for o in list(bpy.data.objects):          # cube, lampe et caméra de départ
    bpy.data.objects.remove(o, do_unlink=True)
x = 0.0
for path in paths:
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext.startswith(".usd"):
        bpy.ops.wm.usd_import(filepath=path)
    else:
        print("format non pris en charge :", path)
        continue
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    width = max((max(o.dimensions) for o in new if o.type == "MESH"), default=1.0)
    for o in roots:
        o.location.x += x
    x += width * 1.3


def frame():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                for space in area.spaces:
                    if space.type == "VIEW_3D":
                        space.shading.type = "MATERIAL"
                        space.overlay.show_floor = True
                region = next(r for r in area.regions if r.type == "WINDOW")
                with bpy.context.temp_override(window=window, area=area, region=region):
                    bpy.ops.object.select_all(action="SELECT")
                    bpy.ops.view3d.view_all()
                    bpy.ops.object.select_all(action="DESELECT")
    return None


bpy.app.timers.register(frame, first_interval=1.0)
