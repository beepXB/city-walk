#!/usr/bin/env python3
"""Выкапывает ложе водоёмов и русла рек в рельефе.

ПРОБЛЕМА (v0.1.228): вода рисовалась плоскостью на уровне `мин.кромка - 0.15`,
но рельеф ВНУТРИ полигона оставался холмистым и местами выше этой плоскости.
Отсюда «вода проваливается под текстуры» — берег закрывает её.

РЕШЕНИЕ: как у дорог и площадок — плоская чаша.
  1. водоём: внутренность выравнивается на `кромка - 0.6`, вода на `кромка - 0.2`
  2. река: вдоль линии копается канал глубиной 0.5 м, вода на `рельеф - 0.35`
Плюс плавный откос наружу, чтобы берег не обрывался ступенькой.

    python3 tools/carve_water.py v0.1.228 v0.1.229
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = 0.55559

BANK = 0.6          # насколько дно ниже кромки, м
BLEND = 8.0         # откос наружу, м
RIVER_DEPTH = 0.5   # глубина русла, м


def main(src_ver, dst_ver):
    src = os.path.join(ROOT, 'data', 'intermediate', src_ver)
    dst = os.path.join(ROOT, 'data', 'intermediate', dst_ver)
    os.makedirs(dst, exist_ok=True)

    terr = json.load(open(os.path.join(src, 'TERRAIN.json'), encoding='utf-8'))
    city = json.load(open(os.path.join(src, 'CITY.json'), encoding='utf-8'))

    NX, NZ, dx, dz = terr['n'], terr['m'], terr['dx'], terr['dz']
    x0, z0, base, scale = terr['x0'], terr['z0'], terr['base'], terr['scale']
    H = np.asarray(terr['h'], float).reshape(NZ, NX) / scale + base

    water = city.get('w', [])
    kinds = city.get('wk', [])
    rivers = city.get('rv', [])
    print('водоёмов: %d, рек: %d' % (len(water), len(rivers)))

    def to_grid(P):
        """дециметры Меркатора -> индексы сетки"""
        pts = []
        for i in range(0, len(P) - 1, 2):
            xm = P[i] * 0.1 * WS
            zm = P[i + 1] * 0.1 * WS
            pts.append(((xm - x0) / dx, (zm - z0) / dz))
        return pts

    # ---------- 1. ЧАШИ ВОДОЁМОВ ----------
    img = Image.new('I', (NX, NZ), -1)
    dr = ImageDraw.Draw(img)
    for wi, P in enumerate(water):
        pts = to_grid(P)
        if len(pts) >= 3:
            dr.polygon(pts, fill=wi)
    owner = np.asarray(img)

    levels = [None] * len(water)
    carved = 0
    for wi, P in enumerate(water):
        mask = (owner == wi)
        if not mask.any():
            continue
        rim = float(np.median(H[mask]))
        levels[wi] = round(rim - 0.2, 2)
        bed = rim - BANK

        # плавный откос наружу от полигона
        dist = ndimage.distance_transform_edt(~mask) * dx
        u = np.clip(dist / BLEND, 0, 1)
        wgt = 1.0 - u * u * (3 - 2 * u)
        wgt[mask] = 1.0
        band = wgt > 0.002
        if not band.any():
            continue
        # внутри — ровное дно, снаружи плавно возвращаемся к рельефу
        H[band] = H[band] * (1 - wgt[band]) + bed * wgt[band]
        carved += 1

    print('чаш выкопано: %d' % carved)
    if levels and any(v is not None for v in levels):
        got = [v for v in levels if v is not None]
        print('уровни воды: %.1f .. %.1f м' % (min(got), max(got)))

    # ---------- 2. РУСЛА РЕК ----------
    img2 = Image.new('1', (NX, NZ), 0)
    dr2 = ImageDraw.Draw(img2)
    for r in rivers:
        hw = 5.0 if r['k'] == 1 else 12.0
        pts = to_grid(r['P'])
        if len(pts) < 2:
            continue
        wpx = max(1, int(round(hw / dx)))
        for i in range(len(pts) - 1):
            dr2.line([pts[i], pts[i + 1]], fill=1, width=wpx)
    chan = np.asarray(img2, dtype=bool)
    print('ячеек в руслах: %d (%.2f%% сетки)' % (int(chan.sum()), 100 * chan.mean()))

    if chan.any():
        # дно русла — рельеф минус глубина, сглаженный по каналу
        bed_r = H.copy()
        smoothH = ndimage.gaussian_filter(H, 2.0, mode='nearest')
        bed_r[chan] = smoothH[chan] - RIVER_DEPTH
        # откос русла наружу
        dist = ndimage.distance_transform_edt(~chan) * dx
        u = np.clip(dist / 4.0, 0, 1)
        wgt = 1.0 - u * u * (3 - 2 * u)
        band = wgt > 0.002
        H[band] = H[band] * (1 - wgt[band]) + bed_r[band] * wgt[band]
        print('русла врезаны')

    # ---------- 3. запись ----------
    terr['h'] = np.rint((H - base) * scale).astype(np.int32).ravel().tolist()
    terr['wl'] = levels          # уровни воды по водоёмам

    for n in ('CITY', 'FOREST'):
        p = os.path.join(src, n + '.json')
        if os.path.exists(p):
            open(os.path.join(dst, n + '.json'), 'w', encoding='utf-8').write(
                open(p, encoding='utf-8').read())
    json.dump(terr, open(os.path.join(dst, 'TERRAIN.json'), 'w', encoding='utf-8'),
              separators=(',', ':'))

    import hashlib
    man = {'source': 'tools/carve_water.py %s -> %s' % (src_ver, dst_ver),
           'version': dst_ver, 'blocks': {}}
    for n in ('CITY', 'TERRAIN', 'FOREST'):
        raw = open(os.path.join(dst, n + '.json'), encoding='utf-8').read()
        man['blocks'][n] = {'bytes': len(raw.encode()),
                            'sha256': hashlib.sha256(raw.encode()).hexdigest()}
    json.dump(man, open(os.path.join(dst, 'manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
    print('записано в %s' % dst)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
