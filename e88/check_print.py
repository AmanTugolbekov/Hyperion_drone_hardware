#!/usr/bin/env python3
"""
Проверка v0.4 перед печатью. Запускать после python gen_stl.py:

    python check_print.py

1. Цельность: каждая деталь — один кусок, сетка замкнута.
2. Печать: свесы и мосты в том положении, в котором деталь лежит на столе.
3. Сборка: плечи входят в пазы сверху, крышка садится, АКБ задвигается
   сзади, камера ложится в гнездо — и ничто ни во что не врезается.

Пересечения меряются по полю расстояний (SDF) на сетке 0.3 мм, поэтому
касание и натяг до ~0.2 мм — норма; плохо, когда глубина больше.
"""
import os, sys, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
spec = importlib.util.spec_from_file_location('gs', os.path.join(HERE, 'gen_stl.py'))
gs = importlib.util.module_from_spec(spec); spec.loader.exec_module(gs)
g = gs.g
problems = []

def say(ok, text):
    print(('  ок   ' if ok else '  ПЛОХО ') + text)
    if not ok:
        problems.append(text)

# ---------- 1. цельность ----------
print('1. Цельность деталей')
for name in gs.PARTS:
    d = np.load(f'{name}_mesh.npz'); v, f = d['verts'], d['faces']
    bad, _ = gs.check_watertight(f)
    isl = gs.islands(v, f)
    say(bad == 0 and isl == 1, f'{name:11s} островов {isl}, неманифолдных рёбер {bad}')

# ---------- 2. печать ----------
print('\n2. Свесы в положении печати (круче 45° от вертикали, не на столе)')
LIMIT = {'body_lower': 450, 'body_upper': 450, 'arm': 80, 'fit_grid': 150}
for name in gs.PARTS:
    d = np.load(f'{name}_mesh.npz')
    v = gs.to_print(name, d['verts'].astype(float)); f = d['faces']
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    n = np.cross(b - a, c - a); ar = np.linalg.norm(n, axis=1) / 2
    nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    zc = (a[:, 2] + b[:, 2] + c[:, 2]) / 3
    over = (nz < -0.72) & (zc > 0.45)
    bed = (nz < -0.97) & (zc <= 0.45)
    s = ar[over].sum()
    say(s < LIMIT[name], f'{name:11s} на столе {ar[bed].sum():6.0f} мм², свесы {s:5.0f} мм² (допуск {LIMIT[name]})')

# ---------- 3. сборка ----------
print('\n3. Сборка')
res = 0.3
xs = np.arange(-gs.BW / 2 - 1, gs.BW / 2 + 1, res)
ys = np.arange(-gs.BL / 2 - 1, gs.BL / 2 + 1, res)
zs = np.arange(-1, gs.LOW_H + gs.UP_H + 1, res)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
LOW = gs.body_lower(X, Y, Z)
UPP = gs.body_upper(X, Y, Z - gs.LOW_H)
ARM = np.min([gs.arm_world(X, Y, Z, fr) for fr in gs.FRAMES], axis=0)

def overlap(a, b, label, allow=0.25):
    both = np.maximum(a, b)                     # < 0 там, где обе детали сразу
    depth = -both.min()
    vol = (both < 0).sum() * res ** 3
    ok = depth <= allow
    extra = ''
    if vol > 0:
        m = both < 0
        extra = f'  (x {X[m].min():.0f}..{X[m].max():.0f}, y {Y[m].min():.0f}..{Y[m].max():.0f}, z {Z[m].min():.1f}..{Z[m].max():.1f})'
    say(ok, f'{label}: глубина {max(depth, 0):.2f} мм, объём {vol:.0f} мм³' + (extra if not ok else ''))

overlap(LOW, UPP, 'низ и крышка')
overlap(ARM, LOW, 'плечи и низ')
overlap(ARM, UPP, 'плечи и крышка, грубо')

# плечо опускается в паз сверху: над плечом в низу не должно быть пластика
foot = np.min([np.min([gs.arm_world(X, Y, np.full_like(Z, gs.Z_ARM + zz), fr) for zz in (0.5, 3.5, 7.0)], axis=0)
               for fr in gs.FRAMES], axis=0)
above = (foot < -0.15) & (LOW < -0.15) & (Z > gs.Z_ARM + 0.2)
say(above.sum() == 0, f'плечи вкладываются сверху: над плечами в низу {above.sum() * res**3:.0f} мм³ пластика')

# контакты: тонкий натяг сетка 0.3 мм не видит, поэтому меряем по высоте шагом 0.01
def contact(top_fn, bot_fn, X0, Y0, z_lo, z_hi):
    """Зазор между верхом нижней детали и низом верхней в точках (X0,Y0):
    > 0 — люфт, < 0 — натяг. None — одной из деталей в точке нет."""
    zz = np.arange(z_lo, z_hi, 0.01)[None, :]
    Xa, Ya = X0[:, None] + 0 * zz, Y0[:, None] + 0 * zz
    b, t = bot_fn(Xa, Ya, zz), top_fn(Xa, Ya, zz)
    out = []
    for i in range(len(X0)):
        if not (b[i] < 0).any() or not (t[i] < 0).any():
            out.append(None); continue
        out.append(zz[0][t[i] < 0].min() - zz[0][b[i] < 0].max())
    return out

fr = gs.FRAMES[1]
rx, ry, ux, uy, _ = fr
pts = [(s * lx, ly) for s in (-1, 1) for lx in (5.9, 6.4) for ly in (1.5, 3.5, 5.5)]
PX = np.array([rx + lx * uy + ly * ux for lx, ly in pts])
PY = np.array([ry - lx * ux + ly * uy for lx, ly in pts])
seat = contact(lambda x, y, z: gs.arm_world(x, y, z, fr), gs.body_lower, PX, PY, gs.Z_ARM - 1, gs.Z_ARM + 1)
say(all(s is not None and -0.05 <= s <= 0.05 for s in seat),
    f'заплечики лежат на полках: зазор {min(s for s in seat if s is not None):+.2f}..{max(s for s in seat if s is not None):+.2f} мм'
    if any(s is not None for s in seat) else 'заплечики лежат на полках: ПОЛОК ПОД ПЛЕЧОМ НЕТ')
clamp = contact(lambda x, y, z: gs.body_upper(x, y, z - gs.LOW_H), lambda x, y, z: gs.arm_world(x, y, z, fr),
                PX, PY, gs.LOW_H - 1, gs.LOW_H + 1)
say(all(c is not None and -0.3 <= c <= 0.0 for c in clamp),
    f'крышка прижимает плечи: натяг {-max(c for c in clamp if c is not None):.2f}..{-min(c for c in clamp if c is not None):.2f} мм'
    if any(c is not None for c in clamp) else 'крышка прижимает плечи: ПРИЖИМА НЕТ')

# аккумулятор: реальный размер по замеру, лежит на рёбрах, зацеп сзади вверх
bl0 = -gs.BL / 2
bz = g('batt_z')
def battery(y_shift):
    body = gs.box(X, Y, Z, (28.90, 71.90, 12.14), (0, bl0 + 0.4 + 71.90 / 2 + y_shift, bz + 12.14 / 2))
    tab = gs.box(X, Y, Z, (16.22, 16.54, 20.0), (0, bl0 + 0.4 + 16.54 / 2 + y_shift, bz + 10.0))
    return np.minimum(body, tab)
BAT = battery(0)
overlap(BAT, LOW, 'АКБ на месте и низ')
overlap(BAT, UPP, 'АКБ на месте и крышка')
overlap(BAT, ARM, 'АКБ и плечи')
path = np.min([battery(-s) for s in np.arange(5, 80, 5)], axis=0)
overlap(path, np.minimum(LOW, UPP), 'АКБ задвигается сзади в закрытый корпус')

# камера в родном корпусе
cl = g('cam_l'); ycb = gs.BL / 2 - gs.WALL - cl
cz = gs.LOW_H - g('cam_h_real') - 0.1
CAM = gs.box(X, Y, Z, (19.70, 14.55, 14.90), (0, ycb + cl / 2, cz + 14.90 / 2))
overlap(CAM, LOW, 'камера и низ')
overlap(CAM, UPP, 'камера и крышка, грубо', allow=0.3)
cam_fn = lambda x, y, z: gs.box(x, y, z, (19.70, 14.55, 14.90), (0, ycb + cl / 2, cz + 14.90 / 2))
CX = np.array([8.9, -8.9, 0.0, 0.0]); CY = np.array([ycb + cl / 2, ycb + cl / 2, ycb + 1.0, ycb + cl - 1.0])
cseat = contact(cam_fn, gs.body_lower, CX[:2] * 0 + np.array([7.7, -7.7]), CY[:2], cz - 1, cz + 1)
say(all(s is not None and -0.05 <= s <= 0.05 for s in cseat),
    f'камера стоит на рейках: зазор {min(cseat):+.2f}..{max(cseat):+.2f} мм' if None not in cseat
    else 'камера стоит на рейках: РЕЕК ПОД КАМЕРОЙ НЕТ')
cclamp = contact(lambda x, y, z: gs.body_upper(x, y, z - gs.LOW_H), cam_fn, CX, CY, gs.LOW_H - 1.5, gs.LOW_H + 0.5)
say(all(c is not None and -0.35 <= c <= 0.0 for c in cclamp),
    f'крышка прижимает камеру: натяг {-max(cclamp):.2f}..{-min(cclamp):.2f} мм' if None not in cclamp
    else 'крышка прижимает камеру: ПРИЖИМА НЕТ')

# зазоры пропеллеров
import math
pr = g('prop_d') / 2
mx, my = g('mot_x'), g('mot_y')
rr = g('corner_r')
clr = math.hypot(max(mx - (gs.BW / 2 - rr), 0), max(my - (gs.BL / 2 - rr), 0)) - rr - pr
say(clr > 3, f'пропеллер до корпуса {clr:+.1f} мм')
say(2 * my - g('prop_d') > 3, f'пропеллеры спереди-сзади {2 * my - g("prop_d"):+.1f} мм')

print()
if problems:
    print(f'ИТОГ: {len(problems)} проблем(ы) — печатать рано.')
    sys.exit(1)
print('ИТОГ: всё чисто, можно печатать.')
