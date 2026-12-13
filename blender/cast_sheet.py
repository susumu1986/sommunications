"""Blender（Cycles＋Freestyleの輪郭線）で4人の設定画を作る。

  python blender/cast_sheet.py            # → output/blender/cast_sheet.png
  python blender/cast_sheet.py --quick    # 小さく・速く（確認用）

1) 各キャラを数式の形からポリゴンに変換（output/blender/mesh_*.npz にキャッシュ）
2) Blenderで「4人並び」と「各キャラ 正面・斜め・横・後ろ」を描く
3) PILで1枚の設定画にまとめる（名前入り）
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import scene                # noqa: E402
from export_mesh import export  # noqa: E402

OUT = os.path.join(ROOT, "output", "blender")

# 4人の「らしい」ポーズと表情（設定ノート・4コマ漫画より）
CAST = [
    ("renren", "れんれんくん", "柴犬", -1.2, 0.0, 0.25,
     lambda **k: scene.renren(pose="stand", expression="happy", mouth_open=0.7, tail_wag=0.4, **k)),
    ("aiai", "あいあいちゃん", "白うさぎ", -0.4, -0.1, 0.1,
     lambda **k: scene.aiai(expression="happy", mouth_open=0.6, **k)),
    ("lala", "ララちゃん", "小悪魔うさぎ", 0.4, -0.1, -0.1,
     lambda **k: scene.lala(pose="stand", expression="smug", mouth_open=0.0, tail_wag=0.5, **k)),
    ("kokoron", "こころんくん", "癒しペンギン", 1.2, 0.0, -0.25,
     lambda **k: scene.kokoron(expression="happy", **k)),
]
VIEWS = [("正面", 0), ("ななめ", 40), ("よこ", 90), ("うしろ", 180)]


def build_meshes(step, force=False):
    os.makedirs(OUT, exist_ok=True)
    paths = {}
    for kind, _, _, x, z, yaw, make in CAST:
        p = os.path.join(OUT, f"mesh_{kind}.npz")
        if force or not os.path.exists(p):
            export(make(x=x, z=z, yaw=yaw), p, step)
        paths[kind] = p
    return paths


def blender_scene(paths, line_px):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    chars = bpy.data.collections.new("chars")
    sc.collection.children.link(chars)

    # 素材：頂点カラー＋やわらかい毛の質感。目はツヤツヤ
    m = bpy.data.materials.new("fur")
    nt = m.node_tree if m.node_tree else None
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    eye = nt.nodes.new("ShaderNodeAttribute"); eye.attribute_name = "eye"
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.7
    rough.inputs["To Max"].default_value = 0.04
    nt.links.new(eye.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Subsurface Weight"].default_value = 0.06
    bsdf.inputs["Subsurface Radius"].default_value = (0.05, 0.03, 0.02)
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.45

    objs = {}
    centers = {}
    for kind, *_rest in CAST:
        d = np.load(paths[kind])
        v = d["verts"]
        verts = np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1)
        me = bpy.data.meshes.new(kind)
        me.from_pydata(verts.tolist(), [], d["faces"][:, ::-1].tolist())
        me.update()
        me.shade_smooth()
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        c4 = np.concatenate([np.clip(d["col"], 0, 1) ** 2.2, np.ones((len(v), 1), np.float32)], -1)
        col.data.foreach_set("color", c4.ravel())
        ea = me.attributes.new("eye", "FLOAT", "POINT")
        ea.data.foreach_set("value", (d["mat"] == int(d["eye_mat"])).astype(np.float32))
        me.materials.append(m)
        ob = bpy.data.objects.new(kind, me)
        chars.objects.link(ob)
        objs[kind] = ob
        lo, hi = verts.min(0), verts.max(0)
        centers[kind] = ((lo + hi) / 2, hi[2])

    # スタジオ：やさしいクリーム色の床と背景
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    gnd = bpy.context.object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True
    gb = gm.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.80, 0.70, 0.58, 1)
    gb.inputs["Roughness"].default_value = 0.95
    gnd.data.materials.append(gm)
    world = bpy.data.worlds.new("w"); sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1.0, 0.93, 0.84, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 1.9; sun.angle = math.radians(12)
    sun.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("sun", sun); so.rotation_euler = (math.radians(42), 0, math.radians(-28))
    sc.collection.objects.link(so)
    fill = bpy.data.lights.new("fill", "AREA"); fill.energy = 55; fill.size = 4; fill.color = (0.9, 0.94, 1.0)
    fo = bpy.data.objects.new("fill", fill); fo.location = (3.0, -3.5, 2.0)
    fo.rotation_euler = (math.radians(60), 0, math.radians(40))
    sc.collection.objects.link(fo)

    cam = bpy.data.cameras.new("cam")
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co

    # 描画設定
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.15
    # 輪郭線（Freestyle）：キャラの外形だけに、こげ茶の線
    sc.render.use_freestyle = True
    sc.render.line_thickness_mode = "ABSOLUTE"
    vl = sc.view_layers[0]
    fs = vl.freestyle_settings
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new("chars")
    ls.select_by_visibility = True
    ls.select_by_edge_types = True
    ls.select_by_collection = True
    ls.collection = chars
    ls.select_silhouette = True
    ls.select_border = True
    ls.select_crease = False
    ls.select_external_contour = True
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("ink")
    ls.linestyle.color = (0.16, 0.07, 0.03)
    ls.linestyle.thickness = line_px
    return sc, co, cam, objs, centers


def shoot(sc, co, cam, target, dist, azim_deg, elev, lens, w, h, path, samples, show=None, objs=None):
    import bpy
    if objs is not None:
        for k, ob in objs.items():
            ob.hide_render = show is not None and k not in show
    a = math.radians(azim_deg)
    tx, ty, tz = target
    co.location = (tx + math.sin(a) * dist, ty - math.cos(a) * dist, tz + elev)
    direction = np.array(target) - np.array(co.location)
    # カメラを target に向ける
    import mathutils
    co.rotation_euler = mathutils.Vector(direction.tolist()).to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.cycles.samples = samples
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def compose(view_paths, lineup_path, out_path, cell):
    from PIL import Image, ImageDraw
    import overlay
    pad = cell // 10
    lineup = Image.open(lineup_path).convert("RGB")
    W = cell * 4 + pad * 5
    lw = W - 2 * pad
    lineup = lineup.resize((lw, int(lineup.height * lw / lineup.width)))
    title_h = cell // 3
    label_h = cell // 6
    H = title_h + lineup.height + pad * 2 + len(CAST) * (cell + label_h + pad) + pad
    sheet = Image.new("RGB", (W, H), (252, 246, 238))
    d = ImageDraw.Draw(sheet)
    ink = (96, 58, 38)
    d.text((pad, pad // 2), "キャラクター設定画（Blender版）", font=overlay.font(int(title_h * 0.55)), fill=ink)
    y = title_h
    sheet.paste(lineup, (pad, y))
    y += lineup.height + pad * 2
    for kind, name, what, *_ in CAST:
        col = overlay.SPEAKERS[kind]["col"]
        d.rounded_rectangle((pad, y, pad + cell * 1.6, y + label_h * 0.85), radius=label_h // 3, fill=col)
        d.text((pad + label_h * 0.4, y + label_h * 0.1), f"{name}（{what}）", font=overlay.font(int(label_h * 0.55)), fill="white")
        y += label_h
        for j, (vname, _) in enumerate(VIEWS):
            x = pad + j * (cell + pad)
            im = Image.open(view_paths[(kind, vname)]).convert("RGB").resize((cell, cell))
            sheet.paste(im, (x, y))
            d.text((x + 8, y + 6), vname, font=overlay.font(int(label_h * 0.42)), fill=ink)
        y += cell + pad
    sheet.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--remesh", action="store_true", help="ポリゴンを作り直す")
    a = ap.parse_args()
    step = 0.006 if a.quick else 0.0035
    cell = 256 if a.quick else 480
    samples = 16 if a.quick else 48
    paths = build_meshes(step, a.remesh)
    sc, co, cam, objs, centers = blender_scene(paths, 1.6 if a.quick else 2.8)
    vdir = os.path.join(OUT, "views")
    os.makedirs(vdir, exist_ok=True)
    lineup = os.path.join(vdir, "lineup.png")
    shoot(sc, co, cam, (0, 0, 0.7), 5.4, 8, 0.45, 50, cell * 3, int(cell * 1.25), lineup, samples, objs=objs)
    views = {}
    for kind, _n, _w, _x, _z, yaw, _m in CAST:
        c, top = centers[kind]
        tgt = (float(c[0]), float(c[1]), float(top) * 0.5)
        dist = max(top, 1.1) * 2.6
        for vname, az in VIEWS:
            p = os.path.join(vdir, f"{kind}_{az}.png")
            shoot(sc, co, cam, tgt, dist, az + math.degrees(yaw), 0.25, 85, cell, cell, p, samples, show={kind}, objs=objs)
            views[(kind, vname)] = p
            print("  描いた:", p)
    out = compose(views, lineup, os.path.join(OUT, "cast_sheet.png"), cell)
    print("→", out)


if __name__ == "__main__":
    main()
