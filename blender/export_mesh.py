"""今のキャラ（数式で表した形）を、Blenderで使える立体データ（ポリゴン＋頂点カラー）に変換する。

  python blender/export_mesh.py renren out.npz [--pose stand] [--expression happy] [--step 0.004]
"""
import argparse
import os
import sys

import numpy as np
from skimage import measure

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import renderer  # noqa: E402
import scene     # noqa: E402
from characters import make_character  # noqa: E402

F = np.float32


def export(ch, path, step=0.004):
    renderer.GROUND_AMP[0] = 0.0
    geo = make_character(ch, renderer.ground_height)
    S = ch.radius / 0.5
    lo = np.array([ch.x - 0.75 * S, -0.02, ch.z - 0.6 * S], F)
    hi = np.array([ch.x + 0.75 * S, 1.75 * S, ch.z + 0.6 * S], F)
    nx, ny, nz = (np.ceil((hi - lo) / step)).astype(int) + 1
    vol = np.empty((nx, ny, nz), F)
    xs = lo[0] + np.arange(nx) * step
    ys = lo[1] + np.arange(ny) * step
    zs = lo[2] + np.arange(nz) * step
    Y, Z = np.meshgrid(ys, zs, indexing="ij")
    yz = np.stack([Y.ravel(), Z.ravel()], -1)
    for i, x in enumerate(xs):                         # 1枚ずつ距離を測る
        p = np.concatenate([np.full((len(yz), 1), x, F), yz], -1).astype(F)
        vol[i] = geo.sdf(p)[0].reshape(ny, nz)
    verts, faces, normals, _ = measure.marching_cubes(vol, 0.0, spacing=(step, step, step))
    verts = (verts + lo).astype(F)
    # 表面の色・材質（目・鼻・服など）は元の塗り分けをそのまま使う
    _, mat = geo.sdf(verts)
    # 法線は距離の勾配から（なめらか）
    e = step * 0.5
    nrm = np.stack([geo.sdf(verts + np.array(d, F) * e)[0] - geo.sdf(verts - np.array(d, F) * e)[0]
                    for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
    col = geo.colorize(verts, nrm.astype(F), mat) if hasattr(geo, "colorize") else np.ones_like(verts)
    np.savez_compressed(path, verts=verts, faces=faces.astype(np.int32), col=np.clip(col, 0, 1).astype(F),
                        mat=mat.astype(np.int16), eye_mat=np.int16(27))
    print(f"{ch.kind}: 頂点 {len(verts):,} / 面 {len(faces):,} → {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind")
    ap.add_argument("out")
    ap.add_argument("--pose", default=None)
    ap.add_argument("--expression", default=None)
    ap.add_argument("--step", type=float, default=0.004)
    a = ap.parse_args()
    maker = {"renren": scene.renren, "aiai": scene.aiai, "lala": scene.lala, "kokoron": scene.kokoron}[a.kind]
    kw = {}
    if a.pose:
        kw["pose"] = a.pose
    if a.expression:
        kw["expression"] = a.expression
    export(maker(**kw), a.out, a.step)
