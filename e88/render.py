#!/usr/bin/env python3
"""Рендеры v0.4 для документации (z-буфер, плоское затенение).
Запускать после python gen_stl.py: читает *_mesh.npz."""
import importlib.util, os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
spec = importlib.util.spec_from_file_location('gs', os.path.join(HERE, 'gen_stl.py'))
gs = importlib.util.module_from_spec(spec); spec.loader.exec_module(gs)

W, H = 1100, 900
GREY = (205, 208, 214); BLUE = (150, 170, 205); ORANGE = (226, 160, 96)
GREEN = (170, 200, 160); DARK = (120, 124, 132)

def load(name):
    d = np.load(f'{name}_mesh.npz')
    return d['verts'].astype(float), d['faces']

def rot(view):
    if view == 'top':    return np.eye(3)
    if view == 'bottom': return np.diag([1., -1., -1.])
    if view in ('iso', 'iso_back'):
        a = np.radians(-55)
        b = np.radians(-30 if view == 'iso' else 150)
        Rz = np.array([[np.cos(b), -np.sin(b), 0], [np.sin(b), np.cos(b), 0], [0, 0, 1.]])
        Rx = np.array([[1., 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
        return Rx @ Rz
    raise ValueError(view)

def render(parts, view, path, light=np.array([0.35, 0.45, 0.82])):
    R = rot(view)
    tris = [((v @ R.T)[f], shade) for v, f, shade in parts]
    allp = np.vstack([t[:, :, :2].reshape(-1, 2) for t, _ in tris])
    lo, hi = allp.min(0), allp.max(0)
    span = (hi - lo).max() * 1.08
    s = min(W, H) / span
    off = (np.array([W, H]) / 2) - ((lo + hi) / 2) * s
    img = np.full((H, W, 3), 246, dtype=np.uint8)
    zb = np.full((H, W), -1e9)
    light = light / np.linalg.norm(light)
    for t, shade in tris:
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 1e-12)
        lam = np.clip(n @ light, 0, 1) * 0.78 + 0.22
        sx = t[:, :, 0] * s + off[0]
        sy = H - (t[:, :, 1] * s + off[1])
        z = t[:, :, 2].mean(1)
        for i in np.argsort(z):
            x0, x1 = sx[i], sy[i]
            xmin, xmax = int(max(x0.min(), 0)), int(min(x0.max() + 1, W))
            ymin, ymax = int(max(x1.min(), 0)), int(min(x1.max() + 1, H))
            if xmin >= xmax or ymin >= ymax:
                continue
            if z[i] <= zb[ymin:ymax, xmin:xmax].min() - 1e-6:
                continue
            yy, xx = np.mgrid[ymin:ymax, xmin:xmax]
            ax, ay = x0[0], x1[0]; bx, by = x0[1], x1[1]; cx, cy = x0[2], x1[2]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9:
                continue
            w0 = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / den
            w1 = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / den
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (1 - w0 - w1 >= -1e-6)
            sub = zb[ymin:ymax, xmin:xmax]
            m &= z[i] > sub
            if not m.any():
                continue
            sub[m] = z[i]
            img[ymin:ymax, xmin:xmax][m] = np.clip(np.array(shade) * lam[i], 0, 255).astype(np.uint8)
    Image.fromarray(img).save(path)
    print('ok', path)

def box_mesh(size, center):
    sx, sy, sz = np.array(size) / 2
    c = np.array(center)
    v = np.array([[x, y, z] for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]) + c
    f = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
                  [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    return v, f

def arm_in_place(av, af, fr, dz=0.0):
    rx, ry, ux, uy, _ = fr
    lx, ly, lz = av[:, 0], av[:, 1], av[:, 2]
    # поворот в плане (определитель +1): обход граней сохраняется
    v = np.column_stack([rx + lx * uy + ly * ux, ry - lx * ux + ly * uy, lz + gs.Z_ARM + dz])
    return v, af

if __name__ == '__main__':
    lo = load('body_lower'); up = load('body_upper'); arm = load('arm'); gr = load('fit_grid')
    g = gs.g
    # 1. нижняя половина сверху и в изометрии
    render([(lo[0], lo[1], GREY)], 'top', 'render_lower_top.png')
    render([(lo[0], lo[1], GREY)], 'iso', 'render_lower_iso.png')
    # 2. крышка изнутри (как лежит на столе при печати)
    upv = gs.to_print('body_upper', up[0])
    render([(upv, up[1], BLUE)], 'top', 'render_upper_inside.png')
    # 3. плечо
    render([(arm[0], arm[1], ORANGE)], 'iso', 'render_arm.png')
    # 4. внутренности: АКБ и камера на своих местах (без крышки)
    bl0 = -gs.BL / 2
    bat = box_mesh((28.9, 71.9, 12.14), (0, bl0 + 0.4 + 71.9 / 2, g('batt_z') + 6.07))
    tab = box_mesh((16.22, 16.54, 20.0), (0, bl0 + 0.4 + 8.27, g('batt_z') + 10.0))
    ycb = gs.BL / 2 - gs.WALL - g('cam_l')
    cam = box_mesh((19.7, 14.55, 14.9), (0, ycb + g('cam_l') / 2, gs.LOW_H - g('cam_h_real') - 0.1 + 7.45))
    arms = [arm_in_place(arm[0], arm[1], fr) for fr in gs.FRAMES]
    inside = [(lo[0], lo[1], GREY), (bat[0], bat[1], GREEN), (tab[0], tab[1], GREEN),
              (cam[0], cam[1], DARK)] + [(v, f, ORANGE) for v, f in arms]
    render(inside, 'iso', 'render_inside_iso.png')
    # 5. сборка в разнесённом виде
    upz = up[0].copy(); upz[:, 2] += gs.LOW_H + 34
    arms_up = [arm_in_place(arm[0], arm[1], fr, dz=16) for fr in gs.FRAMES]
    render([(lo[0], lo[1], GREY), (upz, up[1], BLUE)] + [(v, f, ORANGE) for v, f in arms_up]
           + [(cam[0] + [0, 0, 16], cam[1], DARK)], 'iso', 'render_exploded.png')
    # 6. в сборе
    upa = up[0].copy(); upa[:, 2] += gs.LOW_H
    render([(lo[0], lo[1], GREY), (upa, up[1], BLUE)] + [(v, f, ORANGE) for v, f in arms],
           'iso', 'render_assembly_iso.png')
    render([(lo[0], lo[1], GREY), (upa, up[1], BLUE)] + [(v, f, ORANGE) for v, f in arms],
           'top', 'render_assembly_top.png')
    # 7. калибр
    render([(gr[0], gr[1], (200, 206, 200))], 'top', 'render_fit_grid.png')
