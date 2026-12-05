"""v0.1.294: сетка лесов на домах моложе 2005, по F9.

Задача (TODO, раздел «Дома: даты постройки и сетка»): на F9 дома, построенные
после 2005, плавно покрываются сеткой строительных лесов, чтобы визуально
отделять новостройки от старого фонда. Нужно для разбора застройки города.

Откуда берётся год: map/building_db.csv, колонка year_built (кадастр + жилфонд,
заполняется tools/db_enrich.py). В данных CITY года нет — здесь он
подмешивается пятым элементом в каждое здание: [cat, lv, name, P, yr].
Индекс не нужен, поэтому привязка не ломается при пересборке.

Сопоставление базы с полигонами: точка lat/lon -> дециметры той же проекции,
что и в CITY (OX/OY из legacy/tools/gen_v205.py). Сначала проверяем, попадает
ли точка внутрь полигона; если нет — ближайший центр в пределах 30 дм.
Из дублей (одно здание, несколько записей) берём САМЫЙ РАННИЙ год: вопрос про
год постройки, а не про последний ремонт.
"""

import csv
import json
import math
import re
from pathlib import Path

from patchlib import sub_once

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "map" / "building_db.csv"

R = 6378137.0
OX, OY = 10411933.0, 7608072.5
THRESHOLD = 2005
CELL = 500          # сетка поиска, дм
SNAP = 30           # максимум от центра полигона до точки базы, дм (3 м)


def to_dm(lat, lon):
    x = R * math.radians(lon)
    y = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return round((x - OX) * 10), round(-(y - OY) * 10)


def bbox(P):
    xs, zs = P[0::2], P[1::2]
    return min(xs), max(xs), min(zs), max(zs)


def pip(P, x, z):
    inside = False
    n = len(P) // 2
    j = n - 1
    for i in range(n):
        xi, zi = P[i * 2], P[i * 2 + 1]
        xj, zj = P[j * 2], P[j * 2 + 1]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def read_years(buildings):
    """Вернуть {индекс здания: год постройки}."""
    if not DB.exists():
        raise FileNotFoundError(f"нет базы домов: {DB}")

    boxes = [bbox(b[3]) for b in buildings]
    grid = {}
    for i, (x0, x1, z0, z1) in enumerate(boxes):
        for cx in range(int(x0 // CELL), int(x1 // CELL) + 1):
            for cz in range(int(z0 // CELL), int(z1 // CELL) + 1):
                grid.setdefault((cx, cz), []).append(i)

    years = {}
    with open(DB, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw = (row.get("year_built") or "").strip()
            if not raw.isdigit():
                continue
            year = int(raw)
            if not (1800 < year < 2030):
                continue
            try:
                x, z = to_dm(float(row["lat"]), float(row["lon"]))
            except (KeyError, ValueError):
                continue

            near = grid.get((int(x // CELL), int(z // CELL)), ())
            hits = [i for i in near if pip(buildings[i][3], x, z)]
            if not hits:
                best = None
                for i in near:
                    x0, x1, z0, z1 = boxes[i]
                    d = math.hypot((x0 + x1) / 2 - x, (z0 + z1) / 2 - z)
                    if best is None or d < best[0]:
                        best = (d, i)
                if best and best[0] <= SNAP:
                    hits = [best[1]]
            if not hits:
                continue

            i = hits[0]
            years[i] = min(years.get(i, 9999), year)   # дубли: самый ранний
    return years


NEW_TEXTURE = '''// v0.1.294: сетка строительных лесов — прозрачная, клетка 0.5 м при тайле 2 м
function scaffoldTex(){
  const cv = document.createElement('canvas'); cv.width = cv.height = 32;
  const c = cv.getContext('2d');
  c.clearRect(0, 0, 32, 32);
  c.strokeStyle = 'rgba(226,236,242,0.9)'; c.lineWidth = 1;
  for (let i = 0; i < 32; i += 8){
    c.beginPath(); c.moveTo(i + 0.5, 0); c.lineTo(i + 0.5, 32); c.stroke();
    c.beginPath(); c.moveTo(0, i + 0.5); c.lineTo(32, i + 0.5); c.stroke();
  }
  c.strokeStyle = 'rgba(148,162,172,0.95)'; c.lineWidth = 2;   // стойки лесов
  c.beginPath(); c.moveTo(1, 0); c.lineTo(1, 32); c.stroke();
  return makeTex(cv);
}

'''

SCAFFOLD_MESH = '''  // v0.1.294: сетка лесов на домах моложе 2005 (проявляется на F9)
  SCAFF = null; SCAFF_MAT = null;
  if (world.scaffold && world.scaffold.p.length){
    const sg = world.scaffold, sgeo = new THREE.BufferGeometry();
    sgeo.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(sg.p), 3));
    sgeo.setAttribute('normal',   new THREE.BufferAttribute(Float32Array.from(sg.n), 3));
    sgeo.setAttribute('uv',       new THREE.BufferAttribute(Float32Array.from(sg.uv), 2));
    SCAFF_MAT = new THREE.MeshBasicMaterial({
      map: scaffoldTex(), transparent: true, opacity: 0, depthWrite: false,
      side: THREE.DoubleSide, fog: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    SCAFF = new THREE.Mesh(sgeo, SCAFF_MAT);
    SCAFF.frustumCulled = false; SCAFF.renderOrder = 4; SCAFF.visible = false;
    scene.add(SCAFF);
  }
'''


def apply(html: str) -> str:
    # --- 1. годы в данные CITY -----------------------------------------
    m = re.search(r"const CITY = (\{.*?\});\n", html, re.S)
    if not m:
        raise ValueError("в базе нет блока const CITY")
    raw = m.group(1)
    city = json.loads(raw)

    years = read_years(city["b"])
    for i, year in years.items():
        entry = city["b"][i]
        entry[4:] = [year]          # ровно пятый элемент

    packed = json.dumps(city, separators=(",", ":"), ensure_ascii=False)
    html = sub_once(html, raw, packed, "годы в CITY.b")

    young = sum(1 for y in years.values() if y > THRESHOLD)
    print(f"       годы: {len(years)} дом. из {len(city['b'])}, "
          f"моложе {THRESHOLD} — {young}")

    # --- 2. чтение года в decodeCity -----------------------------------
    html = sub_once(
        html,
        "    b: C.b.map(e => ({ cat: e[0], lv: e[1], name: e[2], P: dec(e[3]) })),",
        "    b: C.b.map(e => ({ cat: e[0], lv: e[1], name: e[2], P: dec(e[3]), yr: e[4] | 0 })),",
        "поле yr в decodeCity",
    )
    html = sub_once(
        html,
        "  return {\n    names: C.n,",
        "  return {\n"
        "    young: C.b.filter(e => (e[4] | 0) > %d).length,   // v0.1.294: для HUD\n"
        "    names: C.n," % THRESHOLD,
        "счётчик молодых домов",
    )

    # --- 3. геометрия лесов --------------------------------------------
    html = sub_once(
        html,
        "const facades = {}; STYLE_IDS.forEach(id => facades[id] = newG());",
        "const facades = {}; STYLE_IDS.forEach(id => facades[id] = newG());\n"
        "  const scaffold = newG();   // v0.1.294: накладка-леса, отдельный меш",
        "буфер scaffold",
    )
    html = sub_once(
        html,
        "    const by = s.y0 || 0;",
        "    const by = s.y0 || 0;\n"
        "    // v0.1.294: дом моложе 2005 — второй слой поверх фасада, отступ 0.3 м,\n"
        "    // иначе сетка утонет в текстуре стены и будет z-fighting.\n"
        "    if (bi >= 0 && city.b[bi].yr > %d){\n"
        "      const ofs = 0.3;\n"
        "      const q0x = s.ax + s.nx * ofs, q0z = s.az + s.nz * ofs;\n"
        "      const q1x = s.bx + s.nx * ofs, q1z = s.bz + s.nz * ofs;\n"
        "      const sy0 = by - 0.5, sy1 = by + H;\n"
        "      quad(scaffold, [q0x, sy0, q0z], [q1x, sy0, q1z], [q1x, sy1, q1z], [q0x, sy1, q0z],\n"
        "           s.nx, 0, s.nz,\n"
        "           [0, sy0 / 2], [L / 2, sy0 / 2], [L / 2, sy1 / 2], [0, sy1 / 2]);\n"
        "    }" % THRESHOLD,
        "выпуск квадов сетки",
    )
    html = sub_once(
        html,
        "segs, nSeg: nAll, nBuildSeg: nSeg, facades, roofs, green, walks, groups, areas, fences, roofT, roofGrid, places, city,",
        "segs, nSeg: nAll, nBuildSeg: nSeg, facades, roofs, green, walks, groups, areas, fences, roofT, roofGrid, places, city,\n"
        "    scaffold,",
        "scaffold в возврате buildWorld",
    )

    # --- 4. текстура, материал, меш ------------------------------------
    html = sub_once(html, "function makeTex(cv, opt){", NEW_TEXTURE + "function makeTex(cv, opt){",
                    "текстура сетки")
    html = sub_once(
        html,
        "let plinth = null;",
        "let plinth = null;\n"
        "let SCAFF = null, SCAFF_MAT = null, SCAFF_T = false;   // v0.1.294: сетка лесов на F9",
        "глобалы сетки",
    )
    html = sub_once(
        html,
        "  for (const id of STYLE_IDS) meshFrom(world.facades[id], makeMat(textures.facade[id]));",
        "  for (const id of STYLE_IDS) meshFrom(world.facades[id], makeMat(textures.facade[id]));\n" + SCAFFOLD_MESH,
        "меш сетки",
    )

    # --- 5. переключатель и плавное появление --------------------------
    html = sub_once(
        html,
        "function hudToggle(){\n  HUD.on = !HUD.on;",
        "function hudToggle(){\n"
        "  HUD.on = !HUD.on;\n"
        "  SCAFF_T = HUD.on;   // v0.1.294: сетка лесов живёт на том же F9",
        "переключатель сетки",
    )
    html = sub_once(
        html,
        "  const spd = Math.hypot(player.vx, player.vz);\n  const bob = player.onGround",
        "  // v0.1.294: сетка проявляется и гаснет плавно, ~0.25 с до половины\n"
        "  if (SCAFF && SCAFF_MAT){\n"
        "    const want = SCAFF_T ? 0.42 : 0;\n"
        "    SCAFF_MAT.opacity += (want - SCAFF_MAT.opacity) * Math.min(1, dt * 4);\n"
        "    SCAFF.visible = SCAFF_MAT.opacity > 0.004;\n"
        "  }\n"
        "  const spd = Math.hypot(player.vx, player.vz);\n  const bob = player.onGround",
        "плавное появление",
    )

    # --- 6. строка в HUD ------------------------------------------------
    # якорь — сама строка координат, а не правка noclip: иначе патчи
    # зависят друг от друга и порядок в config.yaml становится важным.
    html = sub_once(
        html,
        "  L.push('X ' + player.x.toFixed(1) + '   Z ' + player.z.toFixed(1) + '   Y ' + player.y.toFixed(1));",
        "  L.push('X ' + player.x.toFixed(1) + '   Z ' + player.z.toFixed(1) + '   Y ' + player.y.toFixed(1));\n"
        "  if (SCAFF_T) L.push('леса: ' + (world ? world.city.young : 0) + ' дом. моложе %d');" % THRESHOLD,
        "строка сетки в HUD",
    )

    return html
