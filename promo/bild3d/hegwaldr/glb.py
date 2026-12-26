"""The parts into Blender: hegwaldr.blend to work on, hegwaldr.glb for the page. Run with the bpy Python."""
import sys
from pathlib import Path

import bpy
import numpy as np

FIG = sys.argv[1]
OUT = Path(__file__).resolve().parents[3] / "output/bild3d/hegwaldr"
bpy.ops.wm.read_factory_settings(use_empty=True)
z = np.load(OUT / f"delar-{FIG}.npz")
for n in dict.fromkeys(k.split("|")[0] for k in z.files):
    v, f, uv = z[n + "|v"], z[n + "|f"], z[n + "|uv"]
    used = np.unique(f); f = np.searchsorted(used, f); v, uv = v[used], uv[used]
    me = bpy.data.meshes.new(n); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    lay = me.uv_layers.new(name="uv"); lay.data.foreach_set("uv", uv[f.ravel()].ravel().astype("f4"))
    me.shade_smooth()
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .8
    b.inputs["Base Color"].default_value = (*(z[n + "|color"] ** 2.2), 1)
    if (OUT / f"tex-{FIG}-{n}.png").exists() and n + "|tex" in z.files:
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(OUT / f"tex-{FIG}-{n}.png")); m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    me.materials.append(m); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"hegwaldr-{FIG}.blend"))
bpy.ops.export_scene.gltf(filepath=str(OUT / f"hegwaldr-{FIG}.glb"), export_format="GLB", export_yup=True)
print("glb", (OUT / f"hegwaldr-{FIG}.glb").stat().st_size // 1000, "kB")
