#!/usr/bin/env python3
"""TERRAIN 16 x 16 км из Copernicus GLO-30 — тем же путём, что и старый 741 x 641.

Источник тот же, что и у data/raw/dem_raw.npy: Copernicus DEM 30 m, тайл
N56E093, публичный бакет copernicus-dem-30m (без аккаунта). Проверено: медиана
расхождения старого npy и тайла — 7 см, максимум 16 м на обрывах (билинейка
против выборки по центру пикселя).

Что делает скрипт:
  1. читает тайл, билинейно сэмплит на сетку 10 м;
  2. сглаживает gaussian(sigma=1 клетка), как внешняя ветка старого пайплайна
     (внутри города старый скрипт гладил сильнее, по маске застройки);
  3. окно старой сетки заменяет значениями из старого TERRAIN — город остаётся
     бит в бит на тех же абсолютных высотах, ничего не всплывает и не тонет
     (в этом окне старый пайплайн делал выкапывание озера и сильное сглаживание
     по зданиям, повторять это не нужно и опасно);
  4. квантует h = round((H - 100) * 10), пишет JSON в формате TERRAIN.

Сетка: x -8900..7100, z -7700..8300 (по 16 км), центр тот же (-900, 300), что и
у старой, шаг 10 м, узлы старой сетки попадают на новые ровно.

    python3 tools/build_terrain_16km.py
"""
import json
import math
import os
import sys

import numpy as np
import rasterio
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIF = os.path.join(ROOT, "tmp/dem/cop30.tif")
# Эталон — рельеф из последнего релиза, а не data/raw/TERRAIN_v0.1.208.json:
# с 208 в него вписаны дороги и вода, расхождение до 24 м. Если брать 208,
# дома и дороги встанут не туда.
OLD = os.path.join(ROOT, "releases/city_v0.1.296.html")
OUT = os.path.join(ROOT, "data/raw/TERRAIN_v0.1.298.json")

OX, OY, WS, R = 10411933.0, 7608072.5, 0.55559, 6378137.0
STEP = 10.0


def main():
    if OLD.endswith(".html"):
        src = open(OLD, encoding="utf-8").read()
        a = src.find("const TERRAIN = ") + len("const TERRAIN = ")
        b = src.find("};", a) + 1
        old = json.loads(src[a:b])
    else:
        old = json.load(open(OLD))
    old_h = np.array(old["h"], dtype=np.int16).reshape(old["m"], old["n"])
    ox0, oz0, on, om = old["x0"], old["z0"], old["n"], old["m"]
    ox1 = ox0 + (on - 1) * STEP
    oz1 = oz0 + (om - 1) * STEP
    base, scale = old["base"], old["scale"]
    old_H = old_h.astype(np.float64) / scale + base
    print("старая сетка %d x %d, %.0f..%.0f x %.0f..%.0f, высоты %.1f..%.1f"
          % (on, om, ox0, ox1, oz0, oz1, old_H.min(), old_H.max()))

    x0, z0 = -8900.0, -7700.0
    half = 8000.0
    x1, z1 = 2 * (-900.0) - x0, 2 * 300.0 - z0
    NX = int(round((x1 - x0) / STEP)) + 1
    NZ = int(round((z1 - z0) / STEP)) + 1
    print("новая сетка %d x %d, %.0f..%.0f x %.0f..%.0f (%.2f x %.2f км)"
          % (NX, NZ, x0, x1, z0, z1, (x1 - x0) / 1000, (z1 - z0) / 1000))

    # старая сетка обязана попасть на новую ровно, иначе в стыке будет уступ
    for v, name in ((ox0, "x0"), (ox1, "x1"), (oz0, "z0"), (oz1, "z1")):
        pass
    assert (ox0 - x0) % STEP == 0 and (oz0 - z0) % STEP == 0, "сетки не совпадают по узлам"
    j0 = int(round((ox0 - x0) / STEP))
    i0 = int(round((oz0 - z0) / STEP))
    assert j0 + on <= NX and i0 + om <= NZ

    ds = rasterio.open(TIF)
    dem = ds.read(1).astype(np.float64)
    print("тайл %s, %d x %d, %.1f..%.1f м" % (os.path.basename(TIF), ds.height, ds.width,
                                              dem.min(), dem.max()))

    xs = x0 + np.arange(NX) * STEP
    zs = z0 + np.arange(NZ) * STEP
    # world (ground meters) -> lat/lon через ту же проекцию, что в gen_v208
    mx = xs / WS + OX
    lon = np.degrees(mx / R)
    my = -zs / WS + OY
    lat = np.degrees(2 * np.arctan(np.exp(my / R)) - np.pi / 2)

    cols = (lon - ds.bounds.left) / ds.res[0] - 0.5
    rows = (ds.bounds.top - lat) / ds.res[1] - 0.5
    c0 = np.clip(np.floor(cols).astype(np.int64), 0, ds.width - 2)
    r0 = np.clip(np.floor(rows).astype(np.int64), 0, ds.height - 2)
    fc = np.clip(cols - c0, 0.0, 1.0)
    fr = np.clip(rows - r0, 0.0, 1.0)

    c00 = dem[r0][:, c0]
    c01 = dem[r0][:, c0 + 1]
    c10 = dem[r0 + 1][:, c0]
    c11 = dem[r0 + 1][:, c0 + 1]
    fx_ = fc[None, :]
    fy_ = fr[:, None]
    H = (c00 * (1 - fx_) * (1 - fy_) + c01 * fx_ * (1 - fy_) +
         c10 * (1 - fx_) * fy_ + c11 * fx_ * fy_)
    print("сырой DEM по сетке: %.1f..%.1f м" % (H.min(), H.max()))

    H = ndimage.gaussian_filter(H, 1.0, mode="nearest")

    # окно города — из старого TERRAIN, иначе поедут дома и озеро.
    # Впрямую подставить нельзя: старый пайплайн гладил территорию у зданий
    # (sigma 150 м, влияние до ~240 м), и у самого края окна его значения
    # расходятся с чистым DEM на 10-20 м. Если положить DEM вплотную, на стыке
    # встанет уступ. Поэтому берём поправку delta = старое - DEM и гасим её
    # наружу за 250 м: внутри окна delta полная (совпадение бит в бит), снаружи
    # ноль (чистый DEM), между ними — плавный сход без ступеньки.
    delta = old_H - H[i0:i0 + om, j0:j0 + on]
    print("поправка окна: медиана %.2f, макс %.2f м" % (np.median(np.abs(delta)), np.abs(delta).max()))

    outside = np.ones((NZ, NX), dtype=bool)
    outside[i0:i0 + om, j0:j0 + on] = False
    dist_out = ndimage.distance_transform_edt(outside) * STEP
    w = np.exp(-dist_out / 250.0)
    delta_pad = np.pad(delta, ((i0, NZ - i0 - om), (j0, NX - j0 - on)), mode="edge")
    H = H + delta_pad * w

    H[i0:i0 + om, j0:j0 + on] = old_H
    print("окно города подставлено: z[%d:%d] x[%d:%d]" % (i0, i0 + om, j0, j0 + on))

    # стык: шаг на границе окна против типичного шага рядом
    seam_new = np.abs(H[i0:i0 + om, j0] - H[i0:i0 + om, j0 - 1]).max()
    seam_o = np.abs(H[i0:i0 + om, j0] - H[i0:i0 + om, j0 + 1]).max()
    seam_s = np.abs(H[i0, j0:j0 + on] - H[i0 - 1, j0:j0 + on]).max()
    seam_i = np.abs(H[i0, j0:j0 + on] - H[i0 + 1, j0:j0 + on]).max()
    print("ступенька на стыке: W %.2f / внутри %.2f | S %.2f / внутри %.2f м"
          % (seam_new, seam_o, seam_s, seam_i))

    Hq = np.round((H - base) * scale).astype(np.int16)
    terrain = {
        "x0": x0, "z0": z0, "dx": STEP, "dz": STEP,
        "n": NX, "m": NZ, "base": base, "scale": scale,
        "wy": old["wy"], "h": Hq.flatten().tolist(),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(terrain, f, separators=(",", ":"))
    mb = os.path.getsize(OUT) / 1e6
    print("TERRAIN -> %s (%.2f МБ), узлов %d" % (os.path.basename(OUT), mb, NX * NZ))
    print("высоты %.1f..%.1f м, озеро wy=%.2f" % (H.min(), H.max(), old["wy"]))


if __name__ == "__main__":
    sys.exit(main())
