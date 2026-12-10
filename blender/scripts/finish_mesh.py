"""Finition d'un maillage texturé dans Blender, sans interface.

    blender -b --factory-startup --python blender/scripts/finish_mesh.py -- \
        --input scene_texture.obj --out <dossier> [--game-triangles 5000] [--game-texture 1024] \
        [--game-texture-dir <dossier de textures déjà réduites>] [--up x,y,z] [--ground-offset d] \
        [--scale-height <mètres> | --scale-longest <mètres>] [--game-uv bake|keep] [--collision-points 128] \
        [--crop <crop.json>]

Écrit dans <dossier> : model_high.glb, model_game.glb, preview.png, mesh_stats.json (avec, sous « collision »,
l'enveloppe convexe simplifiée de la version jeu).

Étapes :
- découpe (--crop) : faces retirées par les boîtes tracées dans la vue 3D, dans le repère de la reconstruction,
  avant tout le reste (voir processing/optimization/crop.py) ;
- nettoyage : sommets fusionnés, morceaux isolés retirés, normales cohérentes ;
- model_high.glb : le maillage nettoyé, avec sa texture d'origine ;
- model_game.glb : décimation jusqu'au nombre de triangles demandé, puis (--game-uv bake, par défaut) nouveau
  dépliage et couleur du modèle complet cuite dans une texture neuve (voir _bake_game). Avec --game-uv keep, ou si
  la cuisson échoue, les UV d'origine sont gardées et seule la texture est réduite (méthode d'avant).
  Textures : de préférence réduites hors de Blender (--game-texture-dir, fichiers de même nom),
  car Blender 5.3 ajoute à tout JPEG qu'il réencode un profil ICC que Godot 4.7.2 refuse de lire.
  Sans ce dossier, la texture est réduite ici, avec ce défaut, et le résultat le signale.
Orientation : --up donne la verticale dans le repère de la reconstruction (moyenne des axes « haut »
des caméras, voir colmap_sfm.camera_coverage). Le modèle est tourné pour que cette verticale devienne
+Z dans Blender (+Y dans le GLB), puis centré en X et Y et posé au niveau 0 : le plan du sol n·x = d
si --ground-offset donne d (n étant alors --up, la normale du sol), sinon le bas de sa boîte.
Sans --up, il reste dans le repère de la reconstruction, souvent renversé (l'axe Y de COLMAP pointe vers le bas).
Échelle : la reconstruction n'a pas d'unité. Si une dimension réelle est connue, --scale-height donne la hauteur
de l'objet au-dessus du sol, en mètres, ou --scale-longest sa plus grande dimension ; le modèle nettoyé est mis
à cette taille (1 unité = 1 m). Sans l'une des deux, les unités restent celles de la reconstruction.
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"input": None, "out": None, "game-triangles": 5000, "game-texture": 1024, "min-island-ratio": 0.02,
            "game-texture-dir": None, "up": None, "ground-offset": None, "scale-height": None,
            "scale-longest": None, "collision-points": 128, "game-uv": "bake", "crop": None}
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key not in opts or i + 1 >= len(argv):
            raise SystemExit(f"option inconnue ou sans valeur : {argv[i]}")
        opts[key] = argv[i + 1]
        i += 2
    if not opts["input"] or not opts["out"]:
        raise SystemExit("--input et --out sont obligatoires")
    opts["game-triangles"] = int(opts["game-triangles"])
    opts["game-texture"] = int(opts["game-texture"])
    opts["min-island-ratio"] = float(opts["min-island-ratio"])
    opts["collision-points"] = int(opts["collision-points"])
    if opts["game-uv"] not in ("bake", "keep"):
        raise SystemExit("--game-uv : bake ou keep")
    if opts["up"]:
        opts["up"] = Vector([float(v) for v in opts["up"].split(",")]).normalized()
    if opts["ground-offset"] is not None:
        opts["ground-offset"] = float(opts["ground-offset"])
    for key in ("scale-height", "scale-longest"):
        if opts[key] is not None:
            opts[key] = float(opts[key])
            if opts[key] <= 0:
                raise SystemExit(f"--{key} doit être positif")
    if opts["scale-height"] and opts["scale-longest"]:
        raise SystemExit("donner --scale-height ou --scale-longest, pas les deux")
    return opts


def _triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def _clean(obj, min_island_ratio):
    """Fusionne les sommets confondus, retire les morceaux isolés trop petits, refait les normales."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.verts.ensure_lookup_table()
    seen, islands = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, island = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            island.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        islands.append(island)
    largest = max(len(i) for i in islands)
    removed = 0
    for island in islands:
        if len(island) < largest * min_island_ratio:
            bmesh.ops.delete(bm, geom=island, context="VERTS")
            removed += 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {"islands": len(islands), "islands_removed": removed}


def _crop(obj, boxes):
    """Retire les faces dont le centre est dans une boîte « remove », ou hors de toutes les boîtes « keep ».

    Même règle que processing/optimization/crop.keep_mask. Le maillage est encore dans le repère de la reconstruction.
    """
    mats = [(b["mode"], Matrix(b["unit_from_reconstruction"])) for b in boxes]
    has_keep = any(mode == "keep" for mode, _ in mats)

    def inside(m, p):
        u = m @ p
        return abs(u.x) <= 1 and abs(u.y) <= 1 and abs(u.z) <= 1

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    gone = []
    for f in bm.faces:
        c = f.calc_center_median()
        keep = any(inside(m, c) for mode, m in mats if mode == "keep") if has_keep else True
        if keep and any(inside(m, c) for mode, m in mats if mode == "remove"):
            keep = False
        if not keep:
            gone.append(f)
    before = len(bm.faces)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    left = len(bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    if left == 0:
        raise SystemExit("la découpe ne laisse rien du modèle")
    return {"boxes": len(boxes), "faces_before": before, "faces_removed": before - left}


def _images(obj):
    out = []
    for slot in obj.material_slots:
        if slot.material and slot.material.use_nodes:
            for node in slot.material.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image and node.image not in out:
                    out.append(node.image)
    return out


def _convex_collision(obj, max_points=128):
    """Enveloppe convexe simplifiée du modèle, pour une forme de collision (ConvexPolygonShape3D de Godot).

    Points d'appui du maillage dans des directions réparties sur la sphère (spirale de Fibonacci) : ce sont des
    sommets du modèle, donc l'enveloppe qu'ils forment reste à l'intérieur de la vraie enveloppe convexe et un peu
    du modèle en dépasse. `outside_max` : la plus grande distance d'un sommet au-delà du plan d'une face, mesurée
    face par face ; c'est un minorant de l'écart (près d'une arête ou d'un coin, il peut être un peu plus grand).
    Sur le rocher de synthèse (2,5 m) : 64 points → 10 cm, 128 → 5 cm, 256 → 2 cm. Points dans les axes du GLB.
    Écrite dans la fiche plutôt que dans le GLB : les suffixes « -colonly » de Godot ne valent qu'à l'import dans
    l'éditeur ; un jeu qui charge le GLB pendant la partie afficherait l'enveloppe comme un maillage.
    """
    verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if len(verts) < 4:
        return None
    golden = math.pi * (3.0 - math.sqrt(5.0))
    count = max_points * 2
    while True:
        chosen = {}
        for i in range(count):
            z = 1.0 - 2.0 * (i + 0.5) / count
            r = math.sqrt(max(0.0, 1.0 - z * z))
            d = Vector((math.cos(golden * i) * r, math.sin(golden * i) * r, z))
            best = max(range(len(verts)), key=lambda k: verts[k].dot(d))
            chosen[best] = verts[best]
        if len(chosen) <= max_points or count <= 8:
            break
        count = int(count * 0.8)
    bm = bmesh.new()
    for p in chosen.values():
        bm.verts.new(p)
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    faces = [f for f in hull["geom"] if isinstance(f, bmesh.types.BMFace)]
    planes = []
    for f in faces:
        f.normal_update()
        planes.append((f.normal.copy(), f.normal.dot(f.verts[0].co)))
    kept = [v.co.copy() for v in bm.verts if v.link_faces]
    bm.free()
    outside = max((max(n.dot(v) - d for n, d in planes) for v in verts), default=0.0) if planes else 0.0
    return {"type": "convex", "points": [[round(p.x, 4), round(p.z, 4), round(-p.y, 4)] for p in kept],
            "faces": len(faces), "outside_max": round(max(0.0, outside), 4)}


def _activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


FILL = (1.0, 0.0, 1.0)   # couleur de départ de la texture cuite : un texel resté de cette couleur n'a pas été atteint


def _bake_game(high, game_triangles, size, tex_dir):
    """Version jeu par cuisson : copie décimée, nouveau dépliage, couleur du modèle complet cuite dans une texture neuve.

    La décimation seule garde les UV d'origine, découpées par OpenMVS en centaines d'îlots : les coutures s'abîment
    et la texture garde la résolution de l'atlas d'origine, mal remplie. Ici :
    - dépliage neuf (Smart UV Project, 66°) de la copie décimée ;
    - cuisson Cycles « couleur diffuse » seule (sans lumière) du modèle complet vers la copie (selected to active) ;
    - texels non atteints repérés grâce à une couleur de départ, puis remplis par la couleur moyenne ;
    - texture écrite en JPEG par Pillow (le JPEG que Blender écrirait porte un profil ICC refusé par Godot 4.7.2),
      puis rechargée : l'export la recopie telle quelle.
    """
    import numpy as np
    from PIL import Image as PImage, ImageDraw

    t = time.perf_counter()
    low = high.copy()
    low.data = high.data.copy()
    low.name = "jeu"
    bpy.context.scene.collection.objects.link(low)
    tris = _triangles(low)
    if tris > game_triangles:
        mod = low.modifiers.new("jeu", "DECIMATE")
        mod.ratio = game_triangles / tris
        _activate(low)
        bpy.ops.object.modifier_apply(modifier="jeu")
    for uv in list(low.data.uv_layers):
        low.data.uv_layers.remove(uv)
    low.data.uv_layers.new(name="UVMap")
    _activate(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    t_uv = time.perf_counter() - t

    img = bpy.data.images.new("jeu_couleur", size, size, alpha=False)
    img.generated_color = (*FILL, 1.0)
    # Copie du matériau d'origine (rugosité, spéculaire… inchangés), dont la texture devient l'image cuite.
    source = next((sl.material for sl in high.material_slots if sl.material and sl.material.use_nodes), None)
    mat = source.copy()
    mat.name = "jeu"
    nodes = mat.node_tree.nodes
    tex = next(n for n in nodes if n.type == "TEX_IMAGE" and n.image)
    tex.image = img
    nodes.active = tex
    low.data.materials.clear()
    low.data.materials.append(mat)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    diag = max(high.dimensions.length, 1e-6)
    bpy.ops.object.select_all(action="DESELECT")
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    t1 = time.perf_counter()
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True,
                        cage_extrusion=0.01 * diag, max_ray_distance=0.0, margin=8, margin_type="EXTEND")
    t_bake = time.perf_counter() - t1

    # Masque des îlots UV, pour compter les texels non atteints à l'intérieur.
    mask = PImage.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    uvs = low.data.uv_layers.active.data
    for poly in low.data.polygons:
        pts = [(uvs[i].uv.x * size, (1.0 - uvs[i].uv.y) * size) for i in poly.loop_indices]
        draw.polygon(pts, fill=255)
    inside = np.asarray(mask) > 0
    px = np.array(img.pixels[:], dtype=np.float32).reshape(size, size, 4)[::-1, :, :3]   # Blender : origine en bas
    rgb = np.clip(px * 255.0 + 0.5, 0, 255).astype(np.uint8)
    unreached = np.all(np.abs(px - np.array(FILL, dtype=np.float32)) < 1.5 / 255, axis=2)
    reached_inside = inside & ~unreached
    mean = rgb[reached_inside].mean(axis=0) if reached_inside.any() else np.array([128, 128, 128])
    rgb[unreached] = mean.astype(np.uint8)
    os.makedirs(tex_dir, exist_ok=True)
    path = os.path.join(tex_dir, "jeu_couleur.jpg")
    PImage.fromarray(rgb, "RGB").save(path, quality=90)
    img.filepath = path
    img.source = "FILE"
    img.reload()
    stats = {"seconds": round(time.perf_counter() - t, 2), "uv_seconds": round(t_uv, 2),
             "bake_seconds": round(t_bake, 2), "size": [size, size],
             "uv_coverage": round(float(inside.mean()), 4),
             "unreached_inside": round(float((inside & unreached).sum() / max(inside.sum(), 1)), 5),
             "texture_bytes": os.path.getsize(path)}
    return low, img, stats


def _export(path, obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_image_format="JPEG", export_image_quality=88)
    return os.path.getsize(path)


def _preview(path, obj, size=512):
    scene = bpy.context.scene
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[a] for c in corners) for a in range(3)])
    hi = Vector([max(c[a] for c in corners) for a in range(3)])
    centre, radius = (lo + hi) / 2, max((hi - lo).length / 2, 1e-3)
    cam = bpy.data.objects.new("apercu", bpy.data.cameras.new("apercu"))
    cam.data.lens, cam.data.sensor_width = 50.0, 36.0
    scene.collection.objects.link(cam)
    dist = radius / math.tan(math.atan(18.0 / 50.0)) * 1.15
    direction = Vector((1.0, -1.0, 0.75)).normalized()
    cam.location = centre + direction * dist
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start, cam.data.clip_end = dist / 100, dist * 10
    scene.camera = cam
    world = bpy.data.worlds.new("apercu")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scene.world = world
    # Fond blanc et soleil : sans eux, la scène vide n'est éclairée que par un fond presque noir.
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1.0)
    sun = bpy.data.objects.new("soleil", bpy.data.lights.new("soleil", "SUN"))
    sun.data.energy = 2.5
    sun.rotation_euler = (math.radians(40), 0.0, math.radians(30))
    scene.collection.objects.link(sun)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    o = _args()
    out = os.path.abspath(o["out"])
    os.makedirs(out, exist_ok=True)
    stats = {"input": os.path.abspath(o["input"]), "blender": bpy.app.version_string, "timings_s": {}}
    bpy.ops.wm.read_factory_settings(use_empty=True)

    t = time.perf_counter()
    ext = os.path.splitext(o["input"])[1].lower()
    if ext == ".obj":
        # Axes laissés tels quels : le repère de la reconstruction est conservé, --up s'y rapporte.
        bpy.ops.wm.obj_import(filepath=o["input"], forward_axis="Y", up_axis="Z")
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=o["input"])
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=o["input"])
    else:
        raise SystemExit(f"format non pris en charge : {ext}")
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
    if not meshes:
        raise SystemExit("aucun maillage dans le fichier")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if o["crop"]:
        with open(o["crop"], encoding="utf-8") as f:
            crop = json.load(f)
        t2 = time.perf_counter()
        stats["crop"] = _crop(obj, crop["boxes"]) | {"saved": crop.get("saved")}
        stats["timings_s"]["crop"] = round(time.perf_counter() - t2, 2)
    placed = None
    if o["up"] is not None:
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = o["up"].rotation_difference(Vector((0.0, 0.0, 1.0)))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        corners = [Vector(c) for c in obj.bound_box]
        lo = Vector([min(c[a] for c in corners) for a in range(3)])
        hi = Vector([max(c[a] for c in corners) for a in range(3)])
        # Avec un plan de sol (n·x = d, n donné par --up), le sol passe à Z = 0 ; sinon, le bas de la boîte.
        ground_z = -o["ground-offset"] if o["ground-offset"] is not None else -lo.z
        obj.location = (-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, ground_z)
        # Transformation appliquée, pour revenir au repère de la reconstruction (contrôle de fidélité).
        placed = Matrix.Translation(obj.location) @ o["up"].rotation_difference(Vector((0.0, 0.0, 1.0))).to_matrix().to_4x4()
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    stats["oriented"] = o["up"] is not None
    stats["placed_on_ground_plane"] = o["ground-offset"] is not None
    stats["timings_s"]["import"] = round(time.perf_counter() - t, 2)
    stats["raw_triangles"] = _triangles(obj)

    t = time.perf_counter()
    stats["cleaning"] = _clean(obj, o["min-island-ratio"])
    stats["timings_s"]["clean"] = round(time.perf_counter() - t, 2)

    def bbox():
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        return ([min(c[a] for c in corners) for a in range(3)], [max(c[a] for c in corners) for a in range(3)])

    lo, hi = bbox()
    stats["scale"] = {"known": False}
    if o["scale-height"] or o["scale-longest"]:
        # Après le nettoyage : un débris isolé ne doit pas fausser la dimension mesurée.
        if o["scale-height"]:
            # Hauteur au-dessus du niveau 0 : le sol s'il a été trouvé, sinon le bas du modèle.
            measured, basis, target = hi[2] - min(0.0, lo[2]), "hauteur au-dessus du sol", o["scale-height"]
        else:
            measured, basis, target = max(hi[a] - lo[a] for a in range(3)), "plus grande dimension", o["scale-longest"]
        if measured <= 1e-9:
            raise SystemExit("modèle sans dimension : échelle impossible")
        factor = target / measured
        stats["bbox_size_reconstruction_units"] = [round(hi[a] - lo[a], 4) for a in range(3)]
        obj.scale = (factor, factor, factor)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        placed = Matrix.Scale(factor, 4) @ (placed if placed is not None else Matrix.Identity(4))
        stats["scale"] = {"known": True, "factor": round(factor, 9), "basis": basis, "metres": target}
        lo, hi = bbox()
    if placed is not None:
        stats["output_from_reconstruction"] = [[round(v, 9) for v in row] for row in placed]
    stats["bbox_size"] = [round(hi[a] - lo[a], 4) for a in range(3)]
    stats["top_above_ground"] = round(hi[2], 4)
    images = _images(obj)
    stats["textures_high"] = [[im.size[0], im.size[1]] for im in images]
    stats["has_uv"] = len(obj.data.uv_layers) > 0

    t = time.perf_counter()
    stats["high_triangles"] = _triangles(obj)
    stats["high_glb_bytes"] = _export(os.path.join(out, "model_high.glb"), obj)
    stats["timings_s"]["export_high"] = round(time.perf_counter() - t, 2)

    t = time.perf_counter()
    _preview(os.path.join(out, "preview.png"), obj)
    stats["timings_s"]["preview"] = round(time.perf_counter() - t, 2)

    t = time.perf_counter()
    baked = None
    if o["game-uv"] == "bake" and images and stats["has_uv"]:
        before = set(bpy.data.objects)
        try:
            game, baked, stats["bake"] = _bake_game(obj, o["game-triangles"], o["game-texture"],
                                                    o["game-texture-dir"] or os.path.join(out, "cuisson"))
        except Exception as exc:   # la cuisson est un plus : en cas d'échec, l'ancienne méthode
            if bpy.context.object and bpy.context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            for extra in set(bpy.data.objects) - before:
                bpy.data.objects.remove(extra, do_unlink=True)
            stats["bake_error"] = f"{type(exc).__name__}: {exc}"[:300]
            print("cuisson impossible, UV d'origine gardées :", stats["bake_error"], flush=True)
    if baked is not None:
        stats["game_uv"] = "dépliage neuf et texture cuite depuis le modèle complet"
        stats["game_texture_source"] = ["cuite depuis le modèle complet, écrite par Pillow"]
        stats["game_triangles"] = _triangles(game)
        t2 = time.perf_counter()
        stats["collision"] = _convex_collision(game, o["collision-points"])
        stats["timings_s"]["collision"] = round(time.perf_counter() - t2, 2)
        stats["textures_game"] = [[baked.size[0], baked.size[1]]]
        stats["game_glb_bytes"] = _export(os.path.join(out, "model_game.glb"), game)
        stats["timings_s"]["export_game"] = round(time.perf_counter() - t, 2)
        with open(os.path.join(out, "mesh_stats.json"), "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=1)
        print("RESULT", json.dumps(stats), flush=True)
        return
    stats["game_uv"] = "UV d'origine gardées après décimation"
    if stats["high_triangles"] > o["game-triangles"]:
        mod = obj.modifiers.new("jeu", "DECIMATE")
        mod.ratio = o["game-triangles"] / stats["high_triangles"]
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier="jeu")
    stats["game_texture_source"] = []
    for im in images:
        ready = None
        if o["game-texture-dir"]:
            candidate = os.path.join(o["game-texture-dir"], os.path.basename(bpy.path.abspath(im.filepath)))
            ready = candidate if os.path.isfile(candidate) else None
        if ready:
            # Fichier non modifié dans Blender : l'export le recopie tel quel, sans réencodage.
            im.filepath = ready
            im.reload()
            stats["game_texture_source"].append("fichier réduit hors de Blender")
        elif max(im.size) > o["game-texture"]:
            factor = o["game-texture"] / max(im.size)
            im.scale(max(1, round(im.size[0] * factor)), max(1, round(im.size[1] * factor)))
            stats["game_texture_source"].append("réduite par Blender (profil ICC illisible par Godot 4.7.2)")
        else:
            stats["game_texture_source"].append("texture d'origine")
    stats["game_triangles"] = _triangles(obj)
    t2 = time.perf_counter()
    stats["collision"] = _convex_collision(obj, o["collision-points"])
    stats["timings_s"]["collision"] = round(time.perf_counter() - t2, 2)
    stats["textures_game"] = [[im.size[0], im.size[1]] for im in images]
    stats["game_glb_bytes"] = _export(os.path.join(out, "model_game.glb"), obj)
    stats["timings_s"]["export_game"] = round(time.perf_counter() - t, 2)

    with open(os.path.join(out, "mesh_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=1)
    print("RESULT", json.dumps(stats), flush=True)


main()
