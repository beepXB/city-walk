"""v0.1.296: сетка больше не просвечивает сквозь дома + Shift в noclip ×5.

ПРИЧИНА ПРОСВЕЧИВАНИЯ (нашлась не там, где искали в 295).

`renderer` создан с `logarithmicDepthBuffer: true`. При этом three.js вставляет
лог-глубину только в СВОИ материалы (через чанки logdepthbuf_*). Весь город —
дома, земля, дороги — рисуется самописным ShaderMaterial (makeMat + VS/FS), и в этих
шейдерах ни одного logdepth-чанка нет: они пишут обычный gl_FragCoord.z.

Сетка же была `THREE.MeshBasicMaterial` — встроенный, значит получала ЛОГ-глубину
автоматически. В итоге depthTest сравнивал лог-значение с линейным, лог почти всегда
оказывался меньше, тест проходил — сетка рисовалась поверх домов. polygonOffset
тут был ни при чём (его снятие в 295 и не помогло).

Лечение: привести сетку к ТОЙ ЖЕ шкале, что и весь город — свой ShaderMaterial без
частей logdepth, то есть пишущий обычную глубину. Обратный вариант (вставлять чанки
в VS/FS города) трогать нельзя: это ровно то, что AGENTS.md запрещает менять без
согласования, и он переписал бы глубину для всего города.

Скорость: владелец просил Shift в noclip ×5 от базовой (было ×2).
"""

from patchlib import sub_once, sub_all

OLD_VERSION = "v0.1.295"
NEW_VERSION = "v0.1.296"
VERSION_OCCURRENCES = 3   # <title>, <h3>, const VERSION


def apply(html: str) -> str:
    # В 295 в комментариях уже встречается строка версии, поэтому меняем
    # только три реальных места — по полному контексту, а не подстрокой.
    html = sub_once(
        html,
        "<title>PS1 City Walker \u2014 v0.1.295</title>",
        "<title>PS1 City Walker \u2014 v0.1.296</title>",
        "версия в title",
    )
    html = sub_once(
        html,
        "<h3>PS1 City Explorer \u2014 v0.1.295</h3>",
        "<h3>PS1 City Explorer \u2014 v0.1.296</h3>",
        "версия в h3",
    )
    html = sub_once(
        html,
        "const VERSION = 'v0.1.295';",
        "const VERSION = 'v0.1.296';",
        "версия в VERSION",
    )

    # --- 2. шейдеры сетки ---------------------------------------------------
    # Обычная глубина: ни одного #include <logdepthbuf_*>, как у makeMat.
    html = sub_once(
        html,
        "function scaffoldTex(){",
        "// v0.1.296: сетка пишет ОБЫЧНУЮ глубину — ту же шкалу, что весь город.\n"
        "// Иначе (встроенный материал под logarithmicDepthBuffer) она получала лог-глубину\n"
        "// и depthTest сравнивал несравнимое — сетка выходила поверх домов.\n"
        "const SCAFF_VS = `\n"
        "varying vec2 vUv;\n"
        "void main(){\n"
        "  vUv = uv;\n"
        "  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);\n"
        "}`;\n"
        "const SCAFF_FS = `\n"
        "uniform sampler2D map; uniform float uOpacity;\n"
        "varying vec2 vUv;\n"
        "void main(){\n"
        "  vec4 tx = texture2D(map, vUv);\n"
        "  if (tx.a < 0.02) discard;\n"
        "  gl_FragColor = vec4(tx.rgb, tx.a * uOpacity);\n"
        "}`;\n"
        "function scaffoldTex(){",
        "шейдеры сетки",
    )

    # --- 3. материал сетки --------------------------------------------------
    html = sub_once(
        html,
        "    SCAFF_MAT = new THREE.MeshBasicMaterial({\n"
        "      map: scaffoldTex(), transparent: true, opacity: 0,\n"
        "      depthWrite: false, depthTest: true,   // v0.1.295: дома перекрывают сетку\n"
        "      side: THREE.DoubleSide, fog: false });",
        "    SCAFF_MAT = new THREE.ShaderMaterial({\n"
        "      uniforms: { map: { value: scaffoldTex() }, uOpacity: { value: 0 } },\n"
        "      vertexShader: SCAFF_VS, fragmentShader: SCAFF_FS,\n"
        "      transparent: true, depthWrite: false, depthTest: true,\n"
        "      side: THREE.DoubleSide, fog: false });",
        "материал сетки",
    )

    # --- 4. анимация прозрачности (opacity -> uOpacity) ---------------------
    html = sub_once(
        html,
        "    const want = SCAFF_T ? 0.42 : 0;\n"
        "    SCAFF_MAT.opacity += (want - SCAFF_MAT.opacity) * Math.min(1, dt * 4);\n"
        "    SCAFF.visible = SCAFF_MAT.opacity > 0.004;",
        "    const want = SCAFF_T ? 0.42 : 0;\n"
        "    const uo = SCAFF_MAT.uniforms.uOpacity;\n"
        "    uo.value += (want - uo.value) * Math.min(1, dt * 4);\n"
        "    SCAFF.visible = uo.value > 0.004;",
        "анимация прозрачности сетки",
    )

    # --- 5. Shift в noclip ×5 ----------------------------------------------
    html = sub_once(
        html,
        "    // v0.1.295: база = бег на F9 с Shift, Shift в полёте — вдвое\n"
        "    const nsp = (K.ShiftLeft || K.ShiftRight) ? CFG.superRun * 2 : CFG.superRun;",
        "    // v0.1.296: база = 27.8 м/с, Shift в полёте — ×5 (~139 м/с)\n"
        "    const nsp = (K.ShiftLeft || K.ShiftRight) ? CFG.superRun * 5 : CFG.superRun;",
        "скорость полёта ×5",
    )

    # --- 6. HUD -------------------------------------------------------------
    html = sub_once(
        html,
        "Shift — ×2');",
        "Shift — ×5');",
        "подсказка в HUD",
    )

    return html
