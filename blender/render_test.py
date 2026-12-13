"""export_mesh.py で作った立体データを Blender（Cycles）で描く。

  python blender/render_test.py output/blender/renren.npz out.png [--size 640] [--samples 48]
"""
import argparse
import math

import bpy
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("npz")
ap.add_argument("out")
ap.add_argument("--size", type=int, default=640)
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--cam", default="34", help="34(斜め前) / front")
a = ap.parse_args()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---- キャラのメッシュ（数式の座標: y上・z前 → Blender: z上・-y前）
d = np.load(a.npz)
v = d["verts"]
verts = np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1)
faces = d["faces"][:, ::-1]          # 座標の向きを変えたので面の向きも反転
me = bpy.data.meshes.new("char")
me.from_pydata(verts.tolist(), [], faces.tolist())
me.update()
me.shade_smooth()
col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
c4 = np.concatenate([d["col"] ** 2.2, np.ones((len(v), 1), np.float32)], -1)
col.data.foreach_set("color", c4.ravel())
eye = me.attributes.new("eye", "FLOAT", "POINT")
eye.data.foreach_set("value", (d["mat"] == int(d["eye_mat"])).astype(np.float32))
ob = bpy.data.objects.new("char", me)
sc.collection.objects.link(ob)

# 体の素材：頂点カラー＋ほんの少しの表面下散乱（ぬいぐるみのような柔らかさ）。目はツヤツヤ
m = bpy.data.materials.new("fur")
m.use_nodes = True
nt = m.node_tree
bsdf = nt.nodes["Principled BSDF"]
ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Col"
attr = nt.nodes.new("ShaderNodeAttribute"); attr.attribute_name = "eye"
rough = nt.nodes.new("ShaderNodeMapRange")
rough.inputs["To Min"].default_value = 0.65
rough.inputs["To Max"].default_value = 0.05
nt.links.new(attr.outputs["Fac"], rough.inputs["Value"])
nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
nt.links.new(ca.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Subsurface Weight"].default_value = 0.08
bsdf.inputs["Subsurface Radius"].default_value = (0.05, 0.03, 0.02)
bsdf.inputs["Sheen Weight"].default_value = 0.4          # 起毛した布・毛の光沢
bsdf.inputs["Sheen Roughness"].default_value = 0.4
ob.data.materials.append(m)

# 輪郭線：裏返した外殻（イラスト風のこげ茶の線）
ol = bpy.data.materials.new("outline")
ol.use_nodes = True
on = ol.node_tree
for n in list(on.nodes):
    if n.type != "OUTPUT_MATERIAL":
        on.nodes.remove(n)
geo = on.nodes.new("ShaderNodeNewGeometry")
em = on.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.09, 0.04, 0.02, 1)
tr = on.nodes.new("ShaderNodeBsdfTransparent")
mix = on.nodes.new("ShaderNodeMixShader")
on.links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
on.links.new(em.outputs[0], mix.inputs[1])   # 表向き（キャラの後ろ側の殻）→ 線
on.links.new(tr.outputs[0], mix.inputs[2])   # 裏向き（手前の殻）→ 透明
on.links.new(mix.outputs[0], on.nodes["Material Output"].inputs["Surface"])
ob.data.materials.append(ol)
sol = ob.modifiers.new("outline", "SOLIDIFY")
sol.thickness = 0.008
sol.offset = 1.0
sol.use_flip_normals = True
sol.use_rim = False
sol.material_offset = 1

# ---- 地面・空・光
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
gnd = bpy.context.object
gm = bpy.data.materials.new("ground"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.12, 0.33, 0.07, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
gnd.data.materials.append(gm)

world = bpy.data.worlds.new("w"); sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.62, 0.95, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 2.6; sun.angle = math.radians(8)
sun.color = (1.0, 0.95, 0.88)
so = bpy.data.objects.new("sun", sun); so.rotation_euler = (math.radians(50), math.radians(-10), math.radians(-35))
sc.collection.objects.link(so)
fill = bpy.data.lights.new("fill", "AREA"); fill.energy = 60; fill.size = 3; fill.color = (0.85, 0.9, 1.0)
fo = bpy.data.objects.new("fill", fill); fo.location = (-2.0, -2.5, 1.6)
sc.collection.objects.link(fo)
fo.rotation_euler = (math.radians(65), 0, math.radians(-38))

# ---- カメラ
cam = bpy.data.cameras.new("cam"); cam.lens = 85
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
if a.cam == "front":
    co.location = (0, -3.6, 0.75)
else:
    co.location = (1.7, -3.2, 0.95)
tgt = bpy.data.objects.new("tgt", None); tgt.location = (0, 0, 0.62); sc.collection.objects.link(tgt)
con = co.constraints.new("TRACK_TO"); con.target = tgt; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"

# ---- 描画設定
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = a.size
sc.view_settings.view_transform = "Standard"
sc.render.filepath = a.out
bpy.ops.render.render(write_still=True)
print("→", a.out)
