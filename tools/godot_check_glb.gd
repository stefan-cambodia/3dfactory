## Vérifie qu'un fichier GLB se charge dans Godot et en donne les chiffres, en JSON.
##   godot --headless --path tools/godot_probe -s ../godot_check_glb.gd -- <fichier.glb>
extends SceneTree


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		print("RESULT ", JSON.stringify({"ok": false, "error": "donner le fichier GLB"}))
		quit(1)
		return
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var t := Time.get_ticks_msec()
	var err := doc.append_from_file(args[0], state)
	if err != OK:
		print("RESULT ", JSON.stringify({"ok": false, "error": "append_from_file", "code": err}))
		quit(1)
		return
	var root := doc.generate_scene(state)
	var out := {"ok": root != null, "load_ms": Time.get_ticks_msec() - t, "meshes": 0, "triangles": 0,
		"materials": 0, "textures": [], "has_uv": true, "has_normals": true, "size": [0.0, 0.0, 0.0],
		"godot": Engine.get_version_info()["string"]}
	var box := AABB()
	var first := true
	var stack: Array = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		stack.append_array(n.get_children())
		if not (n is MeshInstance3D) or (n as MeshInstance3D).mesh == null:
			continue
		var mi := n as MeshInstance3D
		out["meshes"] += 1
		for s in mi.mesh.get_surface_count():
			var arrays: Array = mi.mesh.surface_get_arrays(s)
			var idx = arrays[Mesh.ARRAY_INDEX]
			out["triangles"] += (idx.size() if idx != null else arrays[Mesh.ARRAY_VERTEX].size()) / 3
			out["has_uv"] = out["has_uv"] and arrays[Mesh.ARRAY_TEX_UV] != null
			out["has_normals"] = out["has_normals"] and arrays[Mesh.ARRAY_NORMAL] != null
			var mat: Material = mi.mesh.surface_get_material(s)
			if mat != null:
				out["materials"] += 1
				if mat is BaseMaterial3D and (mat as BaseMaterial3D).albedo_texture != null:
					var tex := (mat as BaseMaterial3D).albedo_texture
					out["textures"].append([tex.get_width(), tex.get_height()])
		var bb: AABB = mi.global_transform * mi.mesh.get_aabb() if mi.is_inside_tree() else mi.transform * mi.mesh.get_aabb()
		box = bb if first else box.merge(bb)
		first = false
	out["size"] = [snappedf(box.size.x, 0.0001), snappedf(box.size.y, 0.0001), snappedf(box.size.z, 0.0001)]
	# Une texture déclarée dans le fichier mais absente après chargement : Godot n'a pas su la lire.
	out["declared_images"] = (state.json.get("images", []) as Array).size()
	if out["declared_images"] > 0 and (out["textures"] as Array).is_empty():
		out["ok"] = false
		out["error"] = "texture déclarée mais illisible par Godot"
	print("RESULT ", JSON.stringify(out))
	quit(0)
