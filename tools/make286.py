import re, subprocess

s = open('/home/user/city_v1.1.285.html', encoding='utf-8').read()

def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, (tag, n)
    s = s.replace(old, new)

def cut(a_tok, b_tok, new, tag, inclusive=False):
    global s
    a = s.index(a_tok)
    b = s.index(b_tok, a)
    if inclusive:
        b += len(b_tok)
    s = s[:a] + new + s[b:]

# ---------- 1. ЗВУКИ ВЗАИМОДЕЙСТВИЯ С ВОДОЙ: убрать ----------
# всплеск при ходьбе по мелководью (игрок в воде)
cut("    if (player.inWater && spd > 0.6 && player.onGround){",
    "    } else splashT = 0;\n", "", 'wade', inclusive=True)
rep("    // всплеск при ходьбе по мелководью\n", "", 'wade-comment')
rep(", lastPlace = 0, splashT = 0;", ", lastPlace = 0;", 'splashT-decl')

# sfxSplash и sfxLap убираем, на их месте — волновой цикл озера
cut("function sfxSplash(vol_){", "function sfxDrop(vol_){", """// v1.1.286: накат-удар-откат. Озеро — отдельный ambient-цикл, не реакция на игрока.
// Накат: широкий шум через ФНЧ, который растёт и затем падает. Удар: короткий полосовой
// всплеск в пике. Откат: ещё один проход ФНЧ вниз, тише. Период случайный, от ветра.
function lakeWave(v){
  if (!AC || v <= 0.002) return;
  const t = AC.currentTime, D = 4.0 + Math.random() * 3.0;
  const src = AC.createBufferSource(); src.buffer = noiseBuf();
  const hp = AC.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 170;
  const lp = AC.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.6;
  lp.frequency.setValueAtTime(260, t);
  lp.frequency.linearRampToValueAtTime(1100, t + D * 0.45);
  lp.frequency.exponentialRampToValueAtTime(220, t + D);
  const g = AC.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(v, t + D * 0.45);
  g.gain.exponentialRampToValueAtTime(0.0001, t + D);
  src.connect(hp); hp.connect(lp); lp.connect(g); g.connect(FOOT_BUS || AC.destination);
  src.start(t, Math.random() * 1.5, D + 0.05); src.stop(t + D + 0.05);
  burst({ delay: D * 0.45, dur: 0.28, f0: 600 + Math.random() * 300, f1: 260,
          type: 'bandpass', Q: 1.1, gain: v * 0.7, att: 0.02 });
}

""", 'lake-wave')

# озеро в audioUpdate: вместо шлепков — периодические волны
cut("  // ---- озеро: тихая подложка + нерегулярные шлепки ----",
    "  } else AMB.lake.lapAcc = 0;\n}", """  // ---- озеро: тихая подложка + волновой цикл ----
  const lkT = LAKE_PROX < 0.05 ? 0 : LAKE_PROX * (0.25 + 0.6 * wK) * vol('volLake') * M;
  setGain(AMB.lake, 'lake', lkT * 0.25, t);
  if (lkT > 0.004){
    AMB.lake.wT -= dt;
    if (AMB.lake.wT <= 0){
      lakeWave(lkT * (0.55 + Math.random() * 0.45));
      AMB.lake.wT = (9 - 4 * wK) * (0.7 + 0.6 * Math.random());
    }
  }
}""", 'lake-upd', inclusive=True)
rep("lake: { g: lakeG, mod: lakeMod, cur: -1, lapAcc: 0 },", "lake: { g: lakeG, mod: lakeMod, cur: -1, wT: 3 },", 'lake-obj')

# ---------- 2. ШАГИ ----------
# асфальт: один глухой удар, без тика и клика
rep("""    thud({ dur: 0.11 * sh, att: 0.014,
           lf0: 250 * pv, lf1: 105 * pv, lq: 0.7, lg: 1.0,
           hf0: 2500 * pv, hf1: 1500 * pv, hq: 0.8, hg: 0.14,
           gain: 0.16 * gv * k });""",
"""    thud({ dur: 0.085 * sh, att: 0.010,
           lf0: 120 * pv, lf1: 60 * pv, lq: 0.6, lg: 1.0,
           hf0: 1000 * pv, hf1: 700 * pv, hq: 0.8, hg: 0.0,
           gain: 0.20 * gv * k });""", 'asphalt')

# земля: глухой низ, мягкая атака, тихий короткий шорох вместо снежного хруста
cut("    // земля: прежний «мокрый берег» без изменений — его одобрили",
    "function lakeWave(v){",
"""    // земля: глухой низ и тихий короткий шорох (v1.1.286)
    thud({ dur: 0.14 * sh, att: 0.012,
           lf0: 200 * pv, lf1: 100 * pv, lq: 0.7, lg: 1.0,
           hf0: 1200 * pv, hf1: 700 * pv, hq: 1.2, hg: 0.12,
           gain: 0.14 * gv * k });
  }
}

""", 'ground')

# ---------- 3. КНОПКА И ПОЛЗУНОК «БРЫЗГИ (шаг по воде)» ----------
rep("'volStepWalk','volStepRun','volSplash','volDrop','volJump','volBite','volGrowl'];",
    "'volStepWalk','volStepRun','volDrop','volJump','volBite','volGrowl'];", 'keys')
rep("  ['volSplash',   'Брызги (шаг по воде)',   'мелководье'],\n", "", 'ui-row')
rep("""                  '<button class="btn" data-snd="splash">БРЫЗГИ</button>' +\n""", "", 'btn')
rep("    if (k === 'splash') sfxSplash(0.12);\n", "", 'btn-handler')
rep("volSplash: 60, ", "", 'defaults')

# ---------- 4. НОЧНЫЕ БРЫЗГИ: цвет от дня/ночи ----------
rep("const matR = new THREE.ShaderMaterial({\n    transparent: true,",
    "const matR = new THREE.ShaderMaterial({\n    uniforms: { uDay: { value: 1 } },\n    transparent: true,", 'matR-u')
rep("varying float vAge; varying vec2 vC;\n      void main(){\n        float d = length(vC);",
    "uniform float uDay;\n      varying float vAge; varying vec2 vC;\n      void main(){\n        float d = length(vC);", 'matR-fs-decl')
rep("        gl_FragColor = vec4(vec3(0.88, 0.93, 0.97), a);",
    "        gl_FragColor = vec4(vec3(0.88, 0.93, 0.97) * mix(0.22, 1.0, uDay), a * mix(0.35, 1.0, uDay));", 'matR-fs')
rep("    uniforms: { uFocal: { value: 1 } },\n    transparent: true, depthWrite: false, depthTest: true, fog: false,\n    vertexShader: `\n      attribute float aAge;",
    "    uniforms: { uFocal: { value: 1 }, uDay: { value: 1 } },\n    transparent: true, depthWrite: false, depthTest: true, fog: false,\n    vertexShader: `\n      attribute float aAge;", 'matD-u')
rep("      varying float vA;\n      void main(){\n        // квадрат без сглаживания",
    "      uniform float uDay;\n      varying float vA;\n      void main(){\n        // квадрат без сглаживания", 'matD-fs-decl')
rep("        gl_FragColor = vec4(vec3(0.84, 0.90, 0.95), vA * 0.85);",
    "        gl_FragColor = vec4(vec3(0.84, 0.90, 0.95) * mix(0.22, 1.0, uDay), vA * mix(0.35, 0.85, uDay));", 'matD-fs')
rep("  R.geo.attributes.aCenter.needsUpdate = true;",
    "  const dayS = (shared && shared.uDayMix) ? shared.uDayMix.value : 1;\n  R.mat.uniforms.uDay.value = dayS;\n  D.mat.uniforms.uDay.value = dayS;\n  R.geo.attributes.aCenter.needsUpdate = true;", 'day-set')

# ---------- 5. ПЯТНО НА КУПОЛЕ: тёплый тон без базы в зените ----------
rep("        c *= mix(vec3(1.0), uWarm, toward * uWarmAmt * (0.30 + 0.70 * hz));",
    "        c *= mix(vec3(1.0), uWarm, toward * uWarmAmt * hz);", 'sky-warm')

# ---------- 6. ВЕРСИЯ ----------
rep("const VERSION = 'v1.1.285';", "const VERSION = 'v1.1.286';", 'ver')
rep("<title>PS1 City Walker — v1.1.285</title>", "<title>PS1 City Walker — v1.1.286</title>", 'title')
rep("<h3>PS1 City Explorer — v1.1.285</h3>", "<h3>PS1 City Explorer — v1.1.286</h3>", 'h3')

open('/home/user/city_v1.1.286.html', 'w', encoding='utf-8').write(s)
print('байт:', len(s.encode()))
for w in ("sfxSplash", "sfxLap", "splashT", "volSplash", "lapAcc"):
    print(f'  {w}:', s.count(w))
print('  lakeWave:', s.count('lakeWave('), '| thud(:', s.count('thud('))
for k, blk in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", s, flags=re.S)):
    fn = f'/tmp/r286_{k}.js'
    open(fn, 'w', encoding='utf-8').write(blk)
    r = subprocess.run(['node', '--check', fn], capture_output=True, text=True)
    print('script', k, 'OK' if r.returncode == 0 else 'FAIL ' + r.stderr[:400])

# ---- v1.1.286: пятно на куполе — азимут у зенита ----
s = open('/home/user/city_v1.1.286.html', encoding='utf-8').read()
old_a = """        vec3 vh = normalize(vec3(vDir.x, 1e-5, vDir.z));
        vec3 sh = normalize(vec3(uSunDir.x, 1e-5, uSunDir.z));
        float toSun  = max(dot(vh, sh), 0.0);"""
new_a = """        // v1.1.286: у зенита горизонтальная часть вектора ~0, normalize усиливал
        // шум по азимуту -> сектор у солнца («пятно на темечке»). Теперь азимут
        // берётся только где горизонтальная длина заметна, и плавно гаснет к зениту.
        float hl = length(vDir.xz);
        vec3 vh = vec3(vDir.x, 0.0, vDir.z) / max(hl, 1e-4);
        vec3 sh = normalize(vec3(uSunDir.x, 0.0, uSunDir.z) + vec3(1e-6, 0.0, 0.0));
        float horiz = smoothstep(0.05, 0.35, hl);
        float toSun  = max(dot(vh, sh), 0.0) * horiz;"""
assert s.count(old_a) == 1
s = s.replace(old_a, new_a)
open('/home/user/city_v1.1.286.html', 'w', encoding='utf-8').write(s)
