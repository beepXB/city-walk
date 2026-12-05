"""v0.1.298: рельеф 16 x 16 км из Copernicus GLO-30 — вместо кольца из 297.

297 пытался продлить рельеф подделкой (уклон с края + синусоиды). Это была не
данные, а заглушка. Здесь настоящий DEM из того же источника, что и текущий
рельеф: Copernicus DEM 30 m, тайл N56E093, публичный бакет copernicus-dem-30m.

Данные готовит tools/build_terrain_16km.py тем же путём, что и старый
gen_v208.py: билинейка по DEM, сетка 10 м, h = round((H - 100) * 10). Окно
старого города (741 x 641 узлов) взято из старого TERRAIN без изменений, поэтому
дома, дороги и озеро стоят там же, где стояли. Вокруг — чистый DEM и поправка,
которая гасится за 250 м от края окна (без неё на стыке вставал уступ 10-20 м:
старый пайплайн переглаживал территорию у зданий).

Ещё в патче: кламп мира переведён с габаритов застройки (world.bounds) на
границы рельефа. Иначе за город не улететь.
"""
import json
import os

from patchlib import PatchError, sub_once

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERRAIN_JSON = os.path.join(ROOT, "data/raw/TERRAIN_v0.1.298.json")


def _replace_literal(html, prefix, new_body, label):
    """Заменить `const NAME = {...};` — литерал слишком велик для sub_once."""
    if html.count(prefix) != 1:
        raise PatchError(f"якорь {label!r} встречается {html.count(prefix)} раз")
    start = html.index(prefix) + len(prefix)
    end = html.index("};", start) + 1        # только "}", ";" остаётся в файле
    old = html[start:end]
    if not old.startswith("{"):
        raise PatchError(f"{label}: после {prefix!r} не JSON-литерал")
    json.loads(old)          # старый литерал обязан быть валидным JSON
    json.loads(new_body)
    print(f"  {label}: {len(old)/1e6:.2f} -> {len(new_body)/1e6:.2f} МБ")
    return html[:start] + new_body + html[end:]


def apply(html: str) -> str:
    html = sub_once(html,
        "<title>PS1 City Walker \u2014 v0.1.296</title>",
        "<title>PS1 City Walker \u2014 v0.1.298</title>",
        "версия в title")
    html = sub_once(html,
        "<h3>PS1 City Explorer \u2014 v0.1.296</h3>",
        "<h3>PS1 City Explorer \u2014 v0.1.298</h3>",
        "версия в h3")
    html = sub_once(html,
        "const VERSION = 'v0.1.296';",
        "const VERSION = 'v0.1.298';",
        "версия в VERSION")

    with open(TERRAIN_JSON, encoding="utf-8") as f:
        terrain = json.dumps(json.load(f), separators=(",", ":"))
    html = _replace_literal(html, "const TERRAIN = ", terrain, "TERRAIN")

    html = sub_once(
        html,
        "const TER = {\n  get(x, z){\n",
        "// v0.1.298: мир = границы рельефа (16 x 16 км), а не габариты застройки.\n"
        "// Кламп по world.bounds держал игрока в городе и не давал улететь на\n"
        "// новые километры. world.bounds сам не меняю: он задаёт расстановку\n"
        "// медведей и тайги, расширение изменило бы генерацию.\n"
        "function worldLim(){\n"
        "  const c = TERRAIN;\n"
        "  return { minX: c.x0, maxX: c.x0 + (c.n - 1) * c.dx,\n"
        "           minZ: c.z0, maxZ: c.z0 + (c.m - 1) * c.dz };\n"
        "}\n\n"
        "const TER = {\n"
        "  get(x, z){\n",
        "TER + worldLim")

    html = sub_once(
        html,
        "    const nb = world.bounds;\n"
        "    p.x = Math.min(nb.maxX + 60, Math.max(nb.minX - 60, p.x));",
        "    const nb = worldLim();\n"
        "    p.x = Math.min(nb.maxX + 60, Math.max(nb.minX - 60, p.x));",
        "кламп noclip")

    html = sub_once(
        html,
        "  const b = world.bounds;\n"
        "  p.x = Math.min(b.maxX + 60, Math.max(b.minX - 60, p.x));",
        "  const b = worldLim();\n"
        "  p.x = Math.min(b.maxX + 60, Math.max(b.minX - 60, p.x));",
        "кламп ходьбы")

    return html
