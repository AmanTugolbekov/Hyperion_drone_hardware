"""Выкройки картонного корпуса E88 (демо-макет), масштаб 1:1, листы A4."""
import math, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

T = 5.0                      # толщина переплётного картона
MX, MY = 87.5, 68.0          # оси моторов от центра (замер донора)
R = math.hypot(MX, MY)
BEAM_L = round(2 * R + 14)   # длина балки
BL, BW, H = 118, 56, 24      # дно и высота стенок
IN_W = BW - 2 * T            # ширина между боковыми стенками

HEAD = ('<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">'
        '<style>.c{fill:none;stroke:#000;stroke-width:0.4}'
        '.t{font:bold 5px sans-serif;text-anchor:middle;dominant-baseline:middle}'
        '.d{font:3.5px sans-serif;text-anchor:middle;dominant-baseline:middle}'
        '.s{font:3.2px sans-serif}</style>')

def part(x, y, w, h, letter, name, holes=(), window=None, ty=None, below=False):
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" class="c"/>'
    for cx, cy, d in holes:
        s += f'<circle cx="{x+cx}" cy="{y+cy}" r="{d/2}" class="c"/>'
    if window:
        wx, wy, ww, wh = window
        s += f'<rect x="{x+wx}" y="{y+wy}" width="{ww}" height="{wh}" class="c"/>'
        s += f'<line x1="{x+wx+ww}" y1="{y+wy}" x2="{x+w+6}" y2="{y-4}" stroke="#000" stroke-width="0.2"/>'
        s += f'<text x="{x+w+8}" y="{y-5}" class="d" style="text-anchor:start">окно вырезать</text>'
    cy = y + h + 8 if below else y + (ty if ty is not None else h / 2)
    s += f'<text x="{x+w/2}" y="{cy-3}" class="t">{letter} — {name}</text>'
    s += f'<text x="{x+w/2}" y="{cy+3.5}" class="d">{w:g} × {h:g} мм</text>'
    return s

def page(name, body, note):
    svg = (HEAD + body +
           '<line x1="10" y1="291" x2="110" y2="291" stroke="#000" stroke-width="0.6"/>'
           '<line x1="10" y1="289" x2="10" y2="293" stroke="#000" stroke-width="0.6"/>'
           '<line x1="110" y1="289" x2="110" y2="293" stroke="#000" stroke-width="0.6"/>'
           '<text x="10" y="287" class="s">ПРОВЕРЬТЕ ЛИНЕЙКОЙ: эта линия = 100 мм. Печать 100 %, без «вписать в лист».</text>'
           f'<text x="115" y="292" class="s">{note}</text></svg>')
    open(name, 'w', encoding='utf-8').write(svg)

# ---- Лист 1: коробка ----
p = part(12, 12, BL, BW, 'A', 'ДНО', holes=[(BL/2 - 10, BW/2, 6), (BL/2 + 10, BW/2, 6)], ty=13)
p += part(12, 78, BL, BW, 'E', 'КРЫШКА')
p += part(12, 144, BL, H, 'B', 'БОК (деталь 1 из 2)')
p += part(12, 176, BL, H, 'B', 'БОК (деталь 2 из 2)')
p += part(12, 212, IN_W, H, 'C', 'ПЕРЁД', window=(IN_W/2 - 8, 6, 16, 12), below=True)
p += part(95, 212, IN_W, H, 'D', 'ЗАД', below=True)
p += '<text x="105" y="262" class="d">Всего 6 деталей. Два кружка в дне А — отверстия для проводов моторов.</text>'
page('sheet1_box.svg', p, 'Лист 1 из 2: коробка')

# ---- Лист 2: балки ----
p = ''
for i, lab in enumerate(('H', 'K')):
    x = 30 + i * 60
    p += f'<rect x="{x}" y="28" width="15" height="{BEAM_L}" class="c"/>'
    for cy in (7, BEAM_L - 7):
        p += f'<circle cx="{x+7.5}" cy="{28+cy}" r="3.5" class="c"/>'
        p += f'<text x="{x+19}" y="{28+cy}" class="d" style="text-anchor:start">мотор</text>'
    mid = 28 + BEAM_L / 2
    p += f'<line x1="{x}" y1="{mid}" x2="{x+15}" y2="{mid}" stroke="#000" stroke-width="0.25" stroke-dasharray="2 1.5"/>'
    p += f'<text x="{x+7.5}" y="22" class="t">{lab}</text>'
    p += f'<text x="{x+19}" y="{mid}" class="d" style="text-anchor:start">середина</text>'
p += f'<text x="105" y="14" class="d">БАЛКИ: 2 штуки, 15 × {BEAM_L} мм. Круги Ø7 — под моторы.</text>'
p += f'<text x="105" y="277" class="d">Пунктир = середина балки. По ней балки склеиваются крест-накрест.</text>'
page('sheet2_beams.svg', p, 'Лист 2 из 2: балки')

print(f'ok  балка {BEAM_L} мм, отверстие в {R:.1f} мм от середины, '
      f'угол балки {math.degrees(math.atan2(MY, MX)):.1f}°, перёд/зад {IN_W:g} мм')
