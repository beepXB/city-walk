#!/usr/bin/env python3
"""Врезка площадок (city.a) в рельеф — тем же способом, что дороги в build_v214_fixed.

Проблема: сейчас площадки рисуются как TER.get(x,z)+0.056 по каждой вершине,
то есть асфальт повторяет рельеф. На склоне это выглядит как кривой асфальт.

Решение: для каждого полигона считаем медианную высоту, врезаем плоскую
платформу в TERRAIN.h, снаружи плавный откос 12 м. Ограничитель MAX_CUT
не даёт стадиону на склоне вырыть котлован.

Читает data/intermediate/<ver>/TERRAIN.json, пишет туда же + манифест.

    python3 tools/carve_areas.py v1.1.224 v1.1.225
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = 0.55559

FLAT_EXTRA = 1.5      # м плоской зоны за границей полигона
BLEND_EXTRA = 12.0    # м откоса
MAX_CUT = 14.0        # м максимальная врезка/подсыпка (как у дорог)


def main(src_ver, dst_ver):
    src = os.path.join(ROOT, 'data', 'intermediate', src_ver)
    dst = os.path.join(ROOT, 'data', 'intermediate', dst_ver)
    os.makedirs(dst, exist_ok=True)

    terr = json.load(open(os.path.join(src, 'TERRAIN.json'), encoding='utf-8'))
    city = json.load(open(os.path.join(src, 'CITY.json'), encoding='utf-8'))

    NX, NZ, dx, dz = terr['n'], terr['m'], terr['dx'], terr['dz']
    x0, z0, base, scale = terr['x0'], terr['z0'], terr['base'], terr['scale']
    H = np.asarray(terr['h'], float).reshape(NZ, NX) / scale + base
    H0 = H.copy()

    areas = city.get('a', [])
    print('площадок: %d' % len(areas))
    if not areas:
        return 0

    # маска всех площадок и карта "к какому полигону относится ячейка"
    img = Image.new('I', (NX, NZ), -1)
    dr = ImageDraw.Draw(img)
    for ai, a in enumerate(areas):
        P = a[1]
        pts = [((P[i]*0.1*WS - x0)/dx, (P[i+1]*0.1*WS - z0)/dz) for i in range(0, len(P), 2)]
        if len(pts) >= 3:
            dr.polygon(pts, fill=ai)
    owner = np.asarray(img)

    carved = 0
    capped = 0
    touched = 0
    for ai, a in enumerate(areas):
        mask = (owner == ai)
        cells = int(mask.sum())
        if cells < 1:
            continue
        # цель считаем по ТЕКУЩЕМУ рельефу: соседние площадки уже могли его изменить
        target = float(np.median(H[mask]))
        # откос наружу от полигона
        dist = ndimage.distance_transform_edt(~mask) * dx
        inner = FLAT_EXTRA
        outer = FLAT_EXTRA + BLEND_EXTRA
        u = np.clip((dist - inner) / (outer - inner), 0, 1)
        wgt = 1.0 - u * u * (3 - 2 * u)          # smoothstep
        wgt[mask] = 1.0
        band = wgt > 0.001
        if not band.any():
            continue
        # дельта относительно ТЕКУЩЕГО H, с ограничителем только в зоне полигона
        delta = np.clip(target - H[band], -MAX_CUT, MAX_CUT)
        capped += int((np.abs(target - H[mask]) > MAX_CUT).sum())
        H[band] = H[band] + delta * wgt[band]
        carved += 1
        touched += int(band.sum())

    dB = H - H0
    print('врезано полигонов: %d из %d' % (carved, len(areas)))
    print('ячеек затронуто: %d (%.1f%% сетки)' % (touched, 100.0*touched/(NX*NZ)))
    print('макс врезка: %.2f м, макс подсыпка: %.2f м' % (float(dB.min()), float(dB.max())))
    print('ячеек упёрлось в MAX_CUT: %d' % capped)

    terr['h'] = np.rint((H - base) * scale).astype(np.int32).ravel().tolist()

    # копируем остальные блоки как есть
    for n in ('CITY', 'FOREST'):
        p = os.path.join(src, n + '.json')
        if os.path.exists(p):
            open(os.path.join(dst, n + '.json'), 'w', encoding='utf-8').write(
                open(p, encoding='utf-8').read())
    json.dump(terr, open(os.path.join(dst, 'TERRAIN.json'), 'w', encoding='utf-8'),
              separators=(',', ':'))

    import hashlib
    man = {'source': 'tools/carve_areas.py %s -> %s' % (src_ver, dst_ver),
           'version': dst_ver, 'blocks': {}}
    for n in ('CITY', 'TERRAIN', 'FOREST'):
        raw = open(os.path.join(dst, n + '.json'), encoding='utf-8').read()
        man['blocks'][n] = {'bytes': len(raw.encode()),
                            'sha256': hashlib.sha256(raw.encode()).hexdigest()}
    json.dump(man, open(os.path.join(dst, 'manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
    print('записано в %s' % dst)
    return carved


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
