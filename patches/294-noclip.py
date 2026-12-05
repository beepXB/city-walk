"""v0.1.294: noclip по N — полёт без столкновений.

Решение владельца (2026-12-06):
  - коллизии отключаются полностью, не только гравитация;
  - базовая скорость полёта = скорость бега (CFG.run 8.5 м/с),
    с Shift = CFG.superRun (27.8 м/с);
  - Пробел — только вверх, прыжка в режиме нет; Ctrl — вниз;
  - состояние видно в том же HUD, что и F9.

Почему отдельный ветка в physics(), а не флаг внутри старой:
  старый код каждый кадр тянет игрока к земле (гравитация + привязка к TER)
  и толкает из стен через collide(). Отключить это флагами внутри цикла —
  значит оставить шанс, что что-то забудется. Отдельная ветка выходит
  из physics() до всей этой логики.
"""

from patchlib import sub_once


def apply(html: str) -> str:
    # --- 1. флаг режима -------------------------------------------------
    html = sub_once(
        html,
        "const player = { x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, yaw: 0, pitch: 0, onGround: true, bob: 0 };",
        "const player = { x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, yaw: 0, pitch: 0, onGround: true, bob: 0 };\n"
        "let NOCLIP = false;   // v0.1.294: полёт по N, для разработки",
        "флаг NOCLIP",
    )

    # --- 2. клавиша N ---------------------------------------------------
    html = sub_once(
        html,
        "    if (e.code === 'KeyR' && world) respawn();",
        "    if (e.code === 'KeyR' && world) respawn();\n"
        "    // v0.1.294: N — noclip. Скорость гасим, иначе при выходе из режима\n"
        "    // игрока уносит по инерции со скорости полёта.\n"
        "    if (e.code === 'KeyN' && world){\n"
        "      NOCLIP = !NOCLIP;\n"
        "      player.vx = player.vy = player.vz = 0;\n"
        "      if (HUD.on) hudDraw();\n"
        "    }",
        "клавиша N",
    )

    # --- 3. движение ----------------------------------------------------
    html = sub_once(
        html,
        "  const len = Math.hypot(fx, rx) || 1; fx /= len; rx /= len;",
        "  const len = Math.hypot(fx, rx) || 1; fx /= len; rx /= len;\n"
        "  // v0.1.294: noclip — без collide(), без статуй, без воды и без привязки\n"
        "  // к рельефу сверху. Пол — только чтобы не улететь под террейн.\n"
        "  if (NOCLIP){\n"
        "    const nsp = (K.ShiftLeft || K.ShiftRight) ? CFG.superRun : CFG.run;\n"
        "    const uy = (K.Space ? 1 : 0) - ((K.ControlLeft || K.ControlRight) ? 1 : 0);\n"
        "    const s0 = Math.sin(p.yaw), c0 = Math.cos(p.yaw);\n"
        "    const wx0 = -s0 * fx + c0 * rx, wz0 = -c0 * fx - s0 * rx;\n"
        "    const vl = Math.hypot(wx0, wz0, uy) || 1;\n"
        "    const a0 = Math.min(1, 14 * h);\n"
        "    p.vx += (wx0 / vl * nsp - p.vx) * a0;\n"
        "    p.vz += (wz0 / vl * nsp - p.vz) * a0;\n"
        "    p.vy += (uy / vl * nsp - p.vy) * a0;\n"
        "    p.x += p.vx * h; p.y += p.vy * h; p.z += p.vz * h;\n"
        "    p.onGround = false;\n"
        "    p.inWater = false; p.waterDepth = 0;   // wadeStep пропущен — сбрасываем сами\n"
        "    const nb = world.bounds;\n"
        "    p.x = Math.min(nb.maxX + 60, Math.max(nb.minX - 60, p.x));\n"
        "    p.z = Math.min(nb.maxZ + 60, Math.max(nb.minZ - 60, p.z));\n"
        "    p.y = Math.max(p.y, TER.get(p.x, p.z));\n"
        "    return;\n"
        "  }",
        "ветка noclip в physics",
    )

    # --- 4. HUD ---------------------------------------------------------
    html = sub_once(
        html,
        "  L.push('X ' + player.x.toFixed(1) + '   Z ' + player.z.toFixed(1) + '   Y ' + player.y.toFixed(1));",
        "  L.push('X ' + player.x.toFixed(1) + '   Z ' + player.z.toFixed(1) + '   Y ' + player.y.toFixed(1));\n"
        "  if (NOCLIP) L.push('noclip ВКЛ   Space — вверх, Ctrl — вниз, Shift — быстрее');",
        "строка noclip в HUD",
    )

    # --- 5. в noclip не умираем -----------------------------------------
    # Разведка города на лету: медведь не должен убивать, пока летаешь
    # у самой земли. Режим отладочный, смерть в нём только мешает.
    html = sub_once(
        html,
        "function die(){\n  if (dead) return;",
        "function die(){\n  if (dead) return;\n  if (NOCLIP) return;   // v0.1.294: в noclip медведи не кусают",
        "защита от смерти в noclip",
    )

    # --- 6. подсказка на экране инструкций ------------------------------
    html = sub_once(
        html,
        "<p>R — вернуться на старт | Esc — меню и настройки</p>",
        "<p>R — вернуться на старт | Esc — меню и настройки</p>\n"
        "    <p>N — noclip (полёт)</p>",
        "подсказка N",
    )

    return html
