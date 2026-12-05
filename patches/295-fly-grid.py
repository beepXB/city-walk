"""v0.1.295: полёт N только на F9, скорость полёта = бег на F9+Shift, сетка розовая и не сквозь дома.

Решение владельца (2026-12-06):
  - N работает только при включённом F9. Выключил F9 — noclip гаснет сам,
    иначе можно было летать, не видя HUD, и не понять, почему не падаешь;
  - базовая скорость полёта = скорость бега на F9 с зажатым Shift (CFG.superRun),
    Shift в полёте — ещё вдвое (×2);
  - сетка лесов на F9 — розовая;
  - сетка просвечивала сквозь дома.

Почему просвечивала: у материала стоял polygonOffsetFactor/Units = -2, а геометрия
и так отодвинута от стены на 0.3 м. Polygon offset считается от наклона полигона,
и на стенах, видимых под острым углом, сдвиг по глубине раздувается так, что сетка
дальнего дома обгоняет ближний дом в z-буфере. Отступ 0.3 м при logarithmicDepthBuffer
достаточен сам по себе — polygonOffset убран целиком.
"""

from patchlib import sub_once, sub_all

OLD_VERSION = "v0.1.293"
NEW_VERSION = "v0.1.295"
VERSION_OCCURRENCES = 3   # <title>, <h3>, const VERSION


def apply(html: str) -> str:
    # --- 1. версия ----------------------------------------------------------
    html = sub_all(
        html, OLD_VERSION, NEW_VERSION,
        "версия в title/h3/VERSION", expect=VERSION_OCCURRENCES,
    )

    # --- 2. N только при включённом F9 --------------------------------------
    html = sub_once(
        html,
        "    if (e.code === 'KeyN' && world){\n      NOCLIP = !NOCLIP;",
        "    // v0.1.295: N — только при включённом F9\n"
        "    if (e.code === 'KeyN' && world && HUD.on){\n"
        "      NOCLIP = !NOCLIP;",
        "N только на F9",
    )

    # --- 3. выключили F9 — режим гаснет -------------------------------------
    html = sub_once(
        html,
        "  HUD.on = !HUD.on;\n  SCAFF_T = HUD.on;",
        "  HUD.on = !HUD.on;\n"
        "  // v0.1.295: noclip живёт только вместе с F9\n"
        "  if (!HUD.on && NOCLIP){ NOCLIP = false; player.vx = player.vy = player.vz = 0; }\n"
        "  SCAFF_T = HUD.on;",
        "выход из noclip вместе с F9",
    )

    # --- 4. скорость полёта -------------------------------------------------
    # было: Shift ? superRun : run  (27.8 / 8.5)
    # стало: Shift ? superRun*2 : superRun  (55.6 / 27.8 = бег на F9+Shift)
    html = sub_once(
        html,
        "    const nsp = (K.ShiftLeft || K.ShiftRight) ? CFG.superRun : CFG.run;",
        "    // v0.1.295: база = бег на F9 с Shift, Shift в полёте — вдвое\n"
        "    const nsp = (K.ShiftLeft || K.ShiftRight) ? CFG.superRun * 2 : CFG.superRun;",
        "скорость полёта",
    )

    # --- 5. сетка розовая ---------------------------------------------------
    html = sub_once(
        html,
        "  c.strokeStyle = 'rgba(226,236,242,0.9)'; c.lineWidth = 1;",
        "  c.strokeStyle = 'rgba(255,150,205,0.95)'; c.lineWidth = 1;   // v0.1.295: розовая сетка",
        "цвет сетки",
    )
    html = sub_once(
        html,
        "  c.strokeStyle = 'rgba(148,162,172,0.95)'; c.lineWidth = 2;   // стойки лесов",
        "  c.strokeStyle = 'rgba(232,86,166,0.98)'; c.lineWidth = 2;   // стойки лесов",
        "цвет стоек",
    )

    # --- 6. сетка не сквозь дома -------------------------------------------
    html = sub_once(
        html,
        "      map: scaffoldTex(), transparent: true, opacity: 0, depthWrite: false,\n"
        "      side: THREE.DoubleSide, fog: false,\n"
        "      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });",
        "      map: scaffoldTex(), transparent: true, opacity: 0,\n"
        "      depthWrite: false, depthTest: true,   // v0.1.295: дома перекрывают сетку\n"
        "      side: THREE.DoubleSide, fog: false });",
        "материал сетки",
    )

    # --- 7. подсказка в HUD -------------------------------------------------
    html = sub_once(
        html,
        "  if (NOCLIP) L.push('noclip ВКЛ   Space — вверх, Ctrl — вниз, Shift — быстрее');",
        "  if (NOCLIP) L.push('noclip ВКЛ   Space — вверх, Ctrl — вниз, Shift — ×2');",
        "строка noclip в HUD",
    )

    return html
