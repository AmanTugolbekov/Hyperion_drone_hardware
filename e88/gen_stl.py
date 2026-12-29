#!/usr/bin/env python3
"""
E88 Pro frame v0.4: генерация STL из params.scad.

Геометрия задана как SDF (поле расстояний), сетка снимается marching cubes
(scikit-image). Это единственный исходник геометрии v0.4; старый .scad со
складными плечами лежит в archive/ и устарел.

Схема v0.4:
  * корпус = нижняя половина + крышка, 4 винта M1.4 (или клей);
  * плечи жёсткие, съёмные: вкладываются сверху в пазы нижней половины,
    заплечики не дают выдернуть плечо наружу, крышка прижимает сверху;
  * камера в родном корпусе лежит в гнезде спереди, крышка прижимает её;
  * плата — на вспененный скотч к двум рейкам под потолком крышки;
  * АКБ задвигается сзади, зацеп выходит вверх через паз в задней стенке.

Запуск:  python gen_stl.py            — все детали + столы для печати
         python gen_stl.py arm        — одна деталь
Проверка: python check_print.py
"""
import math, os, re, sys, struct
import numpy as np
from skimage import measure

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- параметры из params.scad ----------
P = {}
for line in open(os.path.join(HERE, 'params.scad'), encoding='utf-8'):
    m = re.match(r'\s*(\w+)\s*=\s*([-\d.]+)\s*;', line)
    if m:
        P[m.group(1)] = float(m.group(2))
g = lambda k: P[k]

RES = 0.30          # шаг воксельной сетки, мм
RES_FINE = 0.22     # для мелких деталей
RES_GRID = 0.26     # для калибровочной плиты

# ---------- SDF примитивы ----------
def box(X, Y, Z, size, center=(0, 0, 0)):
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    dx = np.abs(X - center[0]) - hx
    dy = np.abs(Y - center[1]) - hy
    dz = np.abs(Z - center[2]) - hz
    return np.maximum(np.maximum(dx, dy), dz)

def rbox(X, Y, Z, l, w, h, r, center=(0, 0, 0), z0=0.0):
    """скруглённый в плане брусок: w по X, l по Y, высота h от z0"""
    dx = np.abs(X - center[0]) - (w / 2 - r)
    dy = np.abs(Y - center[1]) - (l / 2 - r)
    d_plan = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) \
             + np.minimum(np.maximum(dx, dy), 0) - r
    dz = np.abs(Z - (z0 + h / 2)) - h / 2
    return np.maximum(d_plan, dz)

def cyl(X, Y, Z, d, h, center=(0, 0), z0=0.0, axis='z'):
    if axis == 'z':
        dr = np.hypot(X - center[0], Y - center[1]) - d / 2
        dz = np.abs(Z - (z0 + h / 2)) - h / 2
    elif axis == 'x':
        dr = np.hypot(Y - center[0], Z - center[1]) - d / 2
        dz = np.abs(X - (z0 + h / 2)) - h / 2
    else:
        dr = np.hypot(X - center[0], Z - center[1]) - d / 2
        dz = np.abs(Y - (z0 + h / 2)) - h / 2
    return np.maximum(dr, dz)

def zslab(Z, z0, z1):
    return np.maximum(z0 - Z, Z - z1)

U  = lambda a, b: np.minimum(a, b)
D  = lambda a, b: np.maximum(a, -b)
I  = lambda a, b: np.maximum(a, b)

# ---------- плечи: где они лежат ----------
BL, BW = g('body_l'), g('body_w')
LOW_H, UP_H, WALL = g('low_h'), g('up_h'), g('wall')
AW, AH = g('arm_w'), g('arm_h')
SH = 1.5                                   # заплечик тенона, на сторону
PRELOAD = 0.15                             # плечо выше разъёма: крышка его поджимает
Z_ARM = LOW_H - AH + PRELOAD               # низ плеча в корпусе

def arm_frames():
    """4 плеча: (rx, ry, ux, uy, L) — корень в корпусе, направление к мотору, длина."""
    out = []
    for sy in (1, -1):
        for sx in (-1, 1):
            rx, ry = sx * g('root_x'), sy * g('root_y')
            mx, my = sx * g('mot_x'), sy * g('mot_y')
            L = math.hypot(mx - rx, my - ry)
            out.append((rx, ry, (mx - rx) / L, (my - ry) / L, L))
    return out

FRAMES = arm_frames()
ARM_LEN = FRAMES[0][4]
_ux, _uy = abs(FRAMES[0][2]), abs(FRAMES[0][3])
W_TEN = AW + 2 * SH                         # ширина тенона с заплечиками
# заплечик кончается у внутренней грани стенки (по ближнему к стенке краю)
T_SH = (BW / 2 - WALL - g('root_x') - _uy * (W_TEN / 2 + g('sock_gap'))) / _ux - 0.4
# где плечо выходит наружу из корпуса (по оси плеча)
T_OUT = (BW / 2 - g('root_x')) / _ux

def to_arm(X, Y, fr):
    """мировые X,Y -> (lx поперёк плеча, ly вдоль плеча от корня)"""
    rx, ry, ux, uy, _ = fr
    px, py = X - rx, Y - ry
    return px * uy - py * ux, px * ux + py * uy

# ---------- детали ----------
def arm(X, Y, Z):
    """Плечо в своих координатах: корень y=0, мотор y=L, низ z=0.
    U-образная балка открыта сверху (в ней лежит провод), у корня заплечики."""
    L, w = ARM_LEN, g('arm_wall')
    cup_h = g('mot_depth') + 1.2
    d = box(X, Y, Z, (AW, L, AH), (0, L / 2, AH / 2))
    d = U(d, box(X, Y, Z, (W_TEN, T_SH, AH), (0, T_SH / 2, AH / 2)))      # заплечики
    d = U(d, cyl(X, Y, Z, g('mot_boss_d'), cup_h, (0, L), 0))            # стакан
    # жёлоб балки: дно 1.0, открыт сверху, от торцевой стенки до стакана
    y0, y1 = 1.6, L - g('mot_boss_d') / 2 + 0.5
    d = D(d, box(X, Y, Z, (AW - 2 * w, y1 - y0, AH), (0, (y0 + y1) / 2, 1.0 + AH / 2)))
    # гнездо мотора: мотор стоит на кольцевой полке 1.2, в центре проход проводам
    d = D(d, cyl(X, Y, Z, g('mot_d'), cup_h + 2, (0, L), 1.2))
    d = D(d, cyl(X, Y, Z, g('mot_d') - 2.4, 4, (0, L), -1))
    # провод: из-под мотора низом в жёлоб балки
    ws = g('wire_slot')
    d = D(d, box(X, Y, Z, (ws, g('mot_boss_d') / 2 + 2, 3.4),
                 (0, L - (g('mot_boss_d') / 2 + 2) / 2, 0.7)))
    return d

def arm_world(X, Y, Z, fr):
    lx, ly = to_arm(X, Y, fr)
    return arm(lx, ly, Z - Z_ARM)

def socket_parts(X, Y, Z, fr):
    """Паз плеча в нижней половине: (стенки, вырез)."""
    gap, sw, ledge = g('sock_gap'), g('sock_wall'), g('sock_ledge')
    lx, ly = to_arm(X, Y, fr)
    alx = np.abs(lx)
    wt = W_TEN / 2 + gap                    # полуширина паза под тенон
    wn = AW / 2 + gap                       # полуширина прохода через стенку
    a, b = -(gap + sw), T_OUT + 1.0                # стенки паза: от упора у корня до наружной стенки
    walls = np.maximum(np.maximum(alx - (wt + sw), np.abs(ly - (a + b) / 2) - (b - a) / 2),
                       zslab(Z, 0, LOW_H))
    # паз сверху до плоских полок на высоте Z_ARM: на них лежат заплечики плеча.
    # Полость под теноном уже паза, так что полки — верх сплошной стенки до дна:
    # свеса нет, поддержки не нужны.
    half = np.where(ly < T_SH + gap, wt, wn)
    upper = np.maximum(np.maximum(alx - half, Z_ARM - Z),
                       np.maximum(-gap - ly, ly - (T_OUT + 3)))
    # под теноном — облегчающая полость до дна; под стенкой корпуса стенка цела
    void = np.maximum(np.maximum(alx - (wt - ledge), zslab(Z, g('floor_t'), Z_ARM + 0.01)),
                      np.maximum(-gap - ly, ly - (T_SH - 1.0)))
    return walls, np.minimum(upper, void)

def body_lower(X, Y, Z):
    bl, bw, h, w, ft = BL, BW, LOW_H, WALL, g('floor_t')
    bwid, bz = g('batt_w'), g('batt_z')
    btop = bz + g('batt_h')
    yb0 = -bl / 2                                   # задний торец АКБ у задней стенки
    yb1 = yb0 + g('batt_l')                         # передний торец АКБ
    yc = yb1 + g('batt_conn_l')                     # стенка за контактной колодкой

    outline = rbox(X, Y, Z, bl, bw, h, g('corner_r'))
    d = D(outline, rbox(X, Y, Z, bl - 2 * w, bw - 2 * w, h, g('corner_r') - w, z0=ft))

    # --- отсек АКБ: направляющие стенки + упор спереди ---
    for sx in (-1, 1):
        d = U(d, box(X, Y, Z, (1.2, yc - yb0, btop), (sx * (bwid / 2 + 0.6), (yb0 + yc) / 2, btop / 2)))
    d = U(d, box(X, Y, Z, (bwid + 2.4, 1.2, btop), (0, yc + 0.6, btop / 2)))

    # --- гнездо камеры спереди ---
    cw, cl = g('cam_w'), g('cam_l')
    cf = h - g('cam_h_real') - 0.1                  # высота подставки под камеру
    ycb = bl / 2 - w - cl                           # задняя грань гнезда
    for sx in (-1, 1):
        d = U(d, box(X, Y, Z, (1.2, cl + 1.2, h), (sx * (cw / 2 + 0.6), ycb + (cl - 1.2) / 2, h / 2)))
        d = U(d, box(X, Y, Z, (2.0, cl, cf), (sx * (cw / 2 - 2.5), ycb + cl / 2, cf / 2)))
    d = U(d, box(X, Y, Z, (cw + 2.4, 1.2, h), (0, ycb - 0.6, h / 2)))

    # --- бобышки винтов корпуса ---
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = U(d, cyl(X, Y, Z, g('screw_boss_d'), h, (sx * g('scr_x'), sy * g('scr_y')), 0))

    # --- пазы плеч (стенки), потом всё режем ---
    cuts = []
    for fr in FRAMES:
        walls, cut = socket_parts(X, Y, Z, fr)
        d = U(d, I(walls, outline))
        cuts.append(cut)
    for c in cuts:
        d = D(d, c)

    # отсек АКБ открыт вниз и назад: дна нет, АКБ лежит на поперечных рёбрах
    d = D(d, box(X, Y, Z, (bwid, yb1 - yb0 + 4, btop + 2), (0, (yb0 + yb1) / 2 - 2, btop / 2 - 1)))
    d = D(d, box(X, Y, Z, (bwid, g('batt_conn_l') + 0.2, btop), (0, yb1 + g('batt_conn_l') / 2, ft + btop / 2)))
    # паз под выступ-зацеп: смотрит вверх, выходит через заднюю стенку
    tl, tw = g('batt_tab_len'), g('batt_tab_w')
    d = D(d, box(X, Y, Z, (tw, tl + 4, h - btop + 4), (0, yb0 + tl / 2 - 2, btop + (h - btop + 4) / 2)))
    for yy in (yb0 + 5, yb0 + 25, yb0 + 47, yb1 - 6):
        d = U(d, box(X, Y, Z, (bwid + 1.2, g('rib'), bz), (0, yy, bz / 2)))
    # провод от контактной колодки к плате
    d = D(d, box(X, Y, Z, (6, 4, btop), (0, yc + 0.6, ft + btop / 2 + 3)))

    # окно объектива в передней стенке, проход шлейфа в задней стенке гнезда
    d = D(d, box(X, Y, Z, (cw - 5, w * 4, h), (0, bl / 2 - w / 2, cf + 2 + h / 2)))
    d = D(d, box(X, Y, Z, (8, 4, h), (0, ycb - 0.6, cf + 2 + h / 2)))

    # отверстия под самонарез в бобышках
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = D(d, cyl(X, Y, Z, g('pin_tap'), h, (sx * g('scr_x'), sy * g('scr_y')), 4))

    # окна облегчения в дне: по бокам от отсека АКБ и перед ним
    for sx in (-1, 1):
        d = D(d, rbox(X, Y, Z, 30, 5.5, ft + 2, 2, center=(sx * 20.8, -2, 0), z0=-1))
    d = D(d, rbox(X, Y, Z, 11, 14, ft + 2, 2.5, center=(0, (yc + 1.2 + ycb - 1.2) / 2, 0), z0=-1))

    # вентиляция в боковых стенках (мимо бобышек винтов)
    for sx in (-1, 1):
        y = -28.0
        while y <= 28.0:
            if abs(abs(y) - g('scr_y')) > 4.5:
                d = D(d, cyl(X, Y, Z, g('vent_d'), 6, (y, h * 0.5), z0=sx * bw / 2 - 3, axis='x'))
            y += g('vent_pitch')
    return d

def body_upper(X, Y, Z):
    """Крышка в положении сборки: z=0 — плоскость разъёма, буртик ниже нуля."""
    bl, bw, h, w = BL, BW, UP_H, WALL
    ceil = h - w
    d = rbox(X, Y, Z, bl, bw, h, g('corner_r'))
    d = D(d, rbox(X, Y, Z, bl - 2 * w, bw - 2 * w, ceil + 0.01, g('corner_r') - w, z0=-0.01))

    # буртик: заходит в нижнюю половину и центрирует крышку
    fit, lh = g('fit'), g('lip_h')
    lo_ = rbox(X, Y, Z, bl - 2 * w - 2 * fit, bw - 2 * w - 2 * fit, lh, g('corner_r') - w, z0=-lh)
    # перемычка над разъёмом прирастает буртик к стенке крышки
    web = rbox(X, Y, Z, bl - 2 * w + 0.4, bw - 2 * w + 0.4, 1.5, g('corner_r') - w, z0=-0.01)
    li_ = rbox(X, Y, Z, bl - 2 * w - 2 * fit - 2.4, bw - 2 * w - 2 * fit - 2.4, lh + 4, g('corner_r') - w - 1, z0=-lh - 0.5)
    lip = D(U(lo_, web), li_)
    keep = U(box(X, Y, Z, (bw, 34, 10), (0, 0, 0)),                     # бока между винтами
             box(X, Y, Z, (2 * 13.5, 10, 10), (0, -bl / 2, 0)))           # зад у паза зацепа
    lip = I(lip, keep)
    lip = D(lip, box(X, Y, Z, (2 * 9.8, 12, 10), (0, -bl / 2, 0)))       # сам паз зацепа
    for sx in (-1, 1):
        for sy in (-1, 1):
            lip = D(lip, cyl(X, Y, Z, g('screw_boss_d') + 2, 10, (sx * g('scr_x'), sy * g('scr_y')), -5))
    d = U(d, lip)

    # колонны винтов
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = U(d, cyl(X, Y, Z, g('screw_boss_d'), h, (sx * g('scr_x'), sy * g('scr_y')), 0))

    # прижимы плеч: по две рейки над стенками тенона, середина свободна под провод
    for fr in FRAMES:
        lx, ly = to_arm(X, Y, fr)
        alx = np.abs(lx)
        band = np.maximum(alx - (W_TEN / 2 - 0.3), alx * -1 + (AW / 2 - g('arm_wall') + 0.2))
        p = np.maximum(band, np.maximum(0.6 - ly, ly - T_SH))
        p = np.maximum(p, zslab(Z, 0, ceil + 0.5))
        d = U(d, I(p, rbox(X, Y, Z, bl - 2 * w + 0.4, bw - 2 * w + 0.4, h + 4, g('corner_r') - w, z0=-2)))

    # прижим камеры: рамка по верхнему краю её корпуса
    cw, cl = g('cam_w'), g('cam_l')
    ycb = bl / 2 - w - cl
    ring = box(X, Y, Z, (cw - 0.4, cl - 0.4, ceil + 0.3), (0, ycb + cl / 2, (ceil - 0.3) / 2))
    ring = D(ring, box(X, Y, Z, (cw - 4.4, cl - 4.4, ceil + 4), (0, ycb + cl / 2, ceil / 2)))
    d = U(d, ring)

    # рейки под плату (на вспененный скотч)
    pr = g('pcb_rail')
    for sx in (-1, 1):
        d = U(d, box(X, Y, Z, (3, g('pcb_l') - 4, pr + 0.5), (sx * 11, 0, ceil - pr / 2 + 0.25)))

    # окна облегчения в потолке
    for cy, l_, w_ in ((-40, 28, 24), (33, 14, 24)):
        d = D(d, rbox(X, Y, Z, l_, w_, w + 3, 4, center=(0, cy), z0=ceil - 1))
    for sx in (-1, 1):
        d = D(d, rbox(X, Y, Z, 30, 7, w + 3, 3, center=(sx * 18, 0), z0=ceil - 1))

    # паз под зацеп АКБ в задней стенке
    tl, tw = g('batt_tab_len'), g('batt_tab_w')
    tz = g('batt_tab_h') - LOW_H + 1.5
    d = D(d, box(X, Y, Z, (tw, tl + 4, tz + 4), (0, -bl / 2 + tl / 2 - 2, tz / 2 - 2)))

    # винты: сквозное отверстие + колодец под головку сверху
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * g('scr_x'), sy * g('scr_y'))
            d = D(d, cyl(X, Y, Z, g('pin_hole'), h + 6, c, -3))
            d = D(d, cyl(X, Y, Z, g('screw_head_d'), h, c, g('screw_grip')))
    return d

def fit_grid(X, Y, Z):
    t, gw, gl = g('grid_t'), 104.0, 76.0
    d = rbox(X, Y, Z, gl, gw, t, 3)
    # B: отверстия под винт M1.4
    n = int(round((g('grid_pin_to') - g('grid_pin_from')) / g('grid_pin_step'))) + 1
    for k in range(n):
        d = D(d, cyl(X, Y, Z, g('grid_pin_from') + k * g('grid_pin_step'), t + 3,
                     (-gw / 2 + 8 + k * 5.2, gl / 2 - 20), -1))
    # C: посадка мотора
    n = int(round((g('grid_mot_to') - g('grid_mot_from')) / g('grid_mot_step'))) + 1
    for k in range(n):
        d = D(d, cyl(X, Y, Z, g('grid_mot_from') + k * g('grid_mot_step'), t + 3,
                     (-gw / 2 + 9 + k * 12.5 % (gw - 18), gl / 2 - 34 - 24 * (k * 12.5 // (gw - 18))), -1))
    # пробник отсека АКБ: сечение отсека, открытое с двух концов
    d = U(d, box(X, Y, Z, (g('batt_w') + 2 * 1.4, 30, g('batt_z') + g('batt_h')),
                 (26, -21, t + (g('batt_z') + g('batt_h')) / 2)))
    d = D(d, box(X, Y, Z, (g('batt_w'), 34, g('batt_h')),
                 (26, -21, t + g('batt_z') + g('batt_h') / 2)))
    return d

# ---------- сетка + marching cubes ----------
def mesh_part(fn, bounds, res):
    (x0, x1), (y0, y1), (z0, z1) = bounds
    # сдвиг сетки на иррациональную долю шага: ни одна грань модели
    # не ложится ровно на узел сетки -> нет касательных/вырожденных рёбер
    j = res * 0.1373
    xs = np.arange(x0 + j, x1 + res, res, dtype=np.float32)
    ys = np.arange(y0 + j * 1.7, y1 + res, res, dtype=np.float32)
    zs = np.arange(z0 + j * 2.3, z1 + res, res, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    F = fn(X, Y, Z).astype(np.float32)
    del X, Y, Z
    if F.min() > 0 or F.max() < 0:
        raise RuntimeError('пустая или полностью заполненная область')
    # закрываем объём на границе сетки, чтобы сетка всегда была замкнутой
    F[0], F[-1], F[:, 0], F[:, -1], F[:, :, 0], F[:, :, -1] = 1, 1, 1, 1, 1, 1
    verts, faces, _, _ = measure.marching_cubes(F, level=0.0, spacing=(res, res, res))
    verts = verts + np.array([xs[0], ys[0], zs[0]], dtype=np.float32)
    v = verts[faces]
    vol = np.einsum('ij,ij->i', v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6.0
    if vol < 0:
        faces = faces[:, ::-1]
        vol = -vol
    return verts, faces, vol

def check_watertight(faces):
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    key = np.sort(e, axis=1)
    _, counts = np.unique(key, axis=0, return_counts=True)
    return int((counts != 2).sum()), len(faces)

def islands(verts, faces):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(verts)
    r = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    c = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    k, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)
    return len(np.unique(lab[np.unique(faces)]))

def write_stl(path, verts, faces):
    v = verts[faces].astype(np.float32)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    with open(path, 'wb') as f:
        f.write(b'E88 Pro frame v0.4 - generated from params.scad'.ljust(80, b' '))
        f.write(struct.pack('<I', len(faces)))
        buf = np.zeros((len(faces), 12), dtype=np.float32)
        buf[:, 0:3] = n
        buf[:, 3:6] = v[:, 0]
        buf[:, 6:9] = v[:, 1]
        buf[:, 9:12] = v[:, 2]
        raw = np.zeros((len(faces), 50), dtype=np.uint8)
        raw[:, 0:48] = buf.view(np.uint8).reshape(len(faces), 48)
        f.write(raw.tobytes())

# ---------- положение на столе принтера ----------
def to_print(name, verts):
    """Модельные координаты -> положение для печати (на столе, z>=0)."""
    v = verts.copy()
    if name == 'body_upper':            # потолком на стол: поворот 180° вокруг X
        v[:, 1] *= -1
        v[:, 2] *= -1
    v[:, 2] -= v[:, 2].min()
    v[:, :2] -= (v[:, :2].min(0) + v[:, :2].max(0)) / 2
    return v

HB = max(BL, BW) / 2 + 3
PARTS = {
    'body_lower': (body_lower, ((-BW / 2 - 2, BW / 2 + 2), (-BL / 2 - 2, BL / 2 + 2), (-1, LOW_H + 1)), RES),
    'body_upper': (body_upper, ((-BW / 2 - 2, BW / 2 + 2), (-BL / 2 - 2, BL / 2 + 2),
                                (-g('lip_h') - 1, UP_H + 1)), RES),
    'arm':        (arm, ((-W_TEN / 2 - 1.5, W_TEN / 2 + 1.5), (-1.5, ARM_LEN + g('mot_boss_d') / 2 + 1.5),
                         (-1, g('mot_depth') + 2.5)), RES_FINE),
    'fit_grid':   (fit_grid, ((-55, 55), (-41, 41), (-1, g('grid_t') + g('batt_z') + g('batt_h') + 2)), RES_GRID),
}

# Столы: какие детали и где лежат (смещение в мм от центра стола)
PLATES = {
    '1_calib.stl':      [('fit_grid', (0, 0))],
    '2_arms_x4.stl':    [('arm', (dx, 0)) for dx in (-25.5, -8.5, 8.5, 25.5)],
    '3_body_lower.stl': [('body_lower', (0, 0))],
    '4_body_upper.stl': [('body_upper', (0, 0))],
}

DECIMATE = 0.90   # доля треугольников, убираемая со столов для печати

def decimate(v, f):
    """Прорежает сетку для публикации: воксельная сетка даёт сотни тысяч
    почти одинаковых треугольников. Геометрия при этом не меняется
    (средняя ошибка ~0.005 мм), а файл становится в 10 раз меньше.
    Без пакета fast-simplification просто возвращает исходную сетку."""
    if not DECIMATE:
        return v, f
    try:
        import fast_simplification
    except ImportError:
        return v, f
    v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), DECIMATE)
    bad, _ = check_watertight(f2)
    if bad or islands(v2, f2) != 1:        # прореживание испортило сетку — отдаём исходную
        return v, f
    return v2, f2

def build_plates(meshes):
    os.makedirs(os.path.join(HERE, 'print'), exist_ok=True)
    out = []
    for fname, items in PLATES.items():
        vs, fs, off = [], [], 0
        for name, (dx, dy) in items:
            v, f = meshes[name]
            v, f = decimate(to_print(name, v), f)
            v[:, 0] += dx
            v[:, 1] += dy
            vs.append(v)
            fs.append(f + off)
            off += len(v)
        V, F = np.vstack(vs), np.vstack(fs)
        write_stl(os.path.join(HERE, 'print', fname), V, F)
        ext = V.max(0) - V.min(0)
        out.append((fname, ext, len(F)))
    return out

def geometry_report():
    pr = g('prop_d') / 2
    mx, my = g('mot_x'), g('mot_y')
    rr = g('corner_r')
    ex = max(mx - (BW / 2 - rr), 0.0)
    ey = max(my - (BL / 2 - rr), 0.0)
    clr = math.hypot(ex, ey) - rr - pr
    ang = math.degrees(math.atan2(abs(FRAMES[0][3]), abs(FRAMES[0][2])))
    print(f'\nПлечо: {ARM_LEN:.1f} мм от корня до оси мотора, {abs(ang):.1f}° от поперечной оси')
    print(f'  внутри корпуса {T_OUT:.1f} мм, заплечики {T_SH:.1f} мм')
    print(f'  низ плеча на {Z_ARM:.2f} мм над столом, верх стакана мотора на {Z_ARM + g("mot_depth") + 1.2:.1f}')
    print(f'Оси моторов: ±{mx} x ±{my} мм от центра (донор: 175 x 136 между центрами)')
    print(f'  габарит с винтами: {2*mx + g("prop_d"):.0f} x {2*my + g("prop_d"):.0f} мм')
    print(f'  зазор винт-винт поперёк {2*mx - g("prop_d"):.1f}, вдоль {2*my - g("prop_d"):.1f} мм')
    print(f'  зазор винт-корпус: {clr:+.1f} мм ({"проходит" if clr > 0 else "НЕ проходит"})')

if __name__ == '__main__':
    os.chdir(HERE)
    want = sys.argv[1:] or list(PARTS)
    rho = 1.24e-3           # PLA, г/мм3
    meshes, report, bad_any = {}, {}, False
    for name in want:
        fn, bounds, res = PARTS[name]
        verts, faces, vol = mesh_part(fn, bounds, res)
        bad, nf = check_watertight(faces)
        isl = islands(verts, faces)
        write_stl(f'{name}.stl', to_print(name, verts), faces)
        np.savez_compressed(f'{name}_mesh.npz', verts=verts, faces=faces)
        meshes[name] = (verts, faces)
        mass = vol * rho
        report[name] = mass
        flag = '' if (bad == 0 and isl == 1) else '   <-- ОШИБКА'
        bad_any |= bool(flag)
        print(f'{name:11s} tris={nf:7d} неманиф.рёбер={bad:3d} островов={isl}  '
              f'V={vol/1000:6.2f} см3  сплошняком {mass:5.1f} г  на печати ~{mass*0.62:5.1f} г{flag}')
    if set(PARTS) <= set(meshes):
        print('\nСтолы для печати (print/):')
        for fname, ext, nf in build_plates(meshes):
            print(f'  {fname:18s} {ext[0]:5.0f} x {ext[1]:5.0f} x {ext[2]:4.1f} мм, '
                  f'{nf} тр., {nf*50/1e6:.1f} МБ')
        tot = report['body_lower'] + report['body_upper'] + 4 * report['arm']
        print(f'\nКорпус + 4 плеча: сплошняком {tot:.1f} г, на печати ~{tot*0.62:.1f} г PLA')
    geometry_report()
    if bad_any:
        sys.exit(1)
