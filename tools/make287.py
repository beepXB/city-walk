import re, subprocess

SRC = '/home/user/city_v1.1.286.html'
DST = '/home/user/city_v1.1.287.html'
s = open(SRC, encoding='utf-8').read()

def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, (tag, n)
    s = s.replace(old, new)

def rx(pattern, new, tag, flags=re.S):
    global s
    s, n = re.subn(pattern, new, s, count=1, flags=flags)
    assert n == 1, (tag, n)

# ===================== ЗВУК: ВОЛНЫ ОЗЕРА =====================
a = s.index("function lakeWave(v){")
b = s.index("function sfxDrop(vol_){", a)
s = s[:a] + """// v1.1.287: волна озера. Буфер шума делается на всю длину волны: прежний 2-секундный
// буфер обрывался посреди накатa, и обрыв слышался как одинокий глухой удар.
// Без удара: подъём фильтра вверх, затем откат вниз, огибающая плавная.
function lakeWave(v){
  if (!AC || v <= 0.002) return;
  const t = AC.currentTime, A = 1.6, D = 5.0 + Math.random() * 3.0;
  const n = Math.ceil(AC.sampleRate * (D + 0.2));
  const nb = AC.createBuffer(1, n, AC.sampleRate), nd = nb.getChannelData(0);
  for (let i = 0; i < n; i++) nd[i] = Math.random() * 2 - 1;
  const src = AC.createBufferSource(); src.buffer = nb;
  const hp = AC.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 90;
  const lp = AC.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.5;
  lp.frequency.setValueAtTime(380, t);
  lp.frequency.linearRampToValueAtTime(620, t + A);
  lp.frequency.exponentialRampToValueAtTime(160, t + D);
  const g = AC.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(v, t + A);
  g.gain.exponentialRampToValueAtTime(0.0001, t + D);
  src.connect(hp); hp.connect(lp); lp.connect(g); g.connect(FOOT_BUS || AC.destination);
  src.start(t); src.stop(t + D + 0.1);
}

""" + s[b:]

rep("  setGain(AMB.lake, 'lake', lkT * 0.25, t);", "  setGain(AMB.lake, 'lake', 0, t);", 'lake-bed-off')

# ===================== ЗВУК: ШЕЛЕСТ — ЖЁСТКИЕ ПОРОГИ =====================
rep("  const treeK = Math.min(1, cnt / 6);", "  const treeK = Math.min(1, Math.max(0, (cnt - 4) / 14));", 'tree-k')
rx(r"R\.gDur = 1\.4 \+ Math\.random\(\) \* 5\.0;\s*R\.gFrom = R\.gAmp;\s*R\.gTo = \(Math\.random\(\) < 0\.45\)[^;]*;",
   "R.gDur = 2.0 + Math.random() * 5.0;\n      R.gFrom = R.gAmp;\n      R.gTo = (Math.random() < 0.55) ? Math.random() * 0.04 : 0.6 + Math.random() * 0.4;",
   'rust-env')
rep("gT: 0, gDur: 2.5, gFrom: 0.3, gTo: 0.9, gAmp: 0.6", "gT: 0, gDur: 2.5, gFrom: 0, gTo: 0, gAmp: 0", 'rust-init')

# ===================== ЗВУК: ДОЖДЬ — КАПЛИ МЯГЧЕ =====================
rep("let b = 0, p = 0, imp = 0, amp = 0, sd = (seed || 1) >>> 0;",
    "let b = 0, p = 0, imp = 0, amp = 0, dp = 0, sd = (seed || 1) >>> 0;", 'drops-state')
rep("      s[i] = w * amp;\n      amp *= 0.9994;",
    "      dp = 0.8 * dp + 0.2 * w;\n      s[i] = dp * amp;\n      amp *= 0.9994;", 'drops-gen')
rep("const x = src('drops', 13.7, 7), h = filt('highpass', 2500), gg = g(1);",
    "const x = src('drops', 13.7, 7), h = filt('lowpass', 1400), gg = g(1);", 'drops-filter')

# ===================== ЗВУК: ШАГИ — ТОЛЬКО ЦЕНТР, ПЛИТКА И ПАРКОВКА =====================
rep("hf0: 1200 * pv, hf1: 700 * pv, hq: 1.2, hg: 0.12,", "hf0: 1200 * pv, hf1: 700 * pv, hq: 1.2, hg: 0.0,", 'ground-tick')
rep("function buildRoadGrid(city){", "function buildRoadGrid(city, pred = (c) => c <= 4){", 'grid-sig')
rep("    if (r.cls > 4) continue;", "    if (!pred(r.cls)) continue;", 'grid-pred')
rep("let bearTimer = 6, FUR_MAT = null, DARK_MAT = null, ROAD_GRID = null;",
    "let bearTimer = 6, FUR_MAT = null, DARK_MAT = null, ROAD_GRID = null, PAVE_GRID = null;", 'pave-grid-decl')
rep("  const isRoad = ROAD_GRID && distRoad(ROAD_GRID, player.x, player.z) < 4;\n",
    "  const isRoad = ROAD_GRID && distRoad(ROAD_GRID, player.x, player.z) < 4;\n"
    "  if (!PAVE_GRID && world && world.city) PAVE_GRID = buildRoadGrid(world.city, (c) => c >= 5 && c !== 7);\n"
    "  const isPave = !isRoad && PAVE_GRID && distRoad(PAVE_GRID, player.x, player.z) < 4;\n", 'pave-detect')
rep("  if (isRoad){",
    "  if (isPave){\n"
    "    // плитка и площадки: звонче и суше асфальта, с хлопком подошвы\n"
    "    thud({ dur: 0.10 * sh, att: 0.006, lf0: 260 * pv, lf1: 150 * pv, lq: 0.9, lg: 1.0,\n"
    "           hf0: 2200 * pv, hf1: 1600 * pv, hq: 2.0, hg: 0.35, gain: 0.17 * gv * k });\n"
    "  } else if (isRoad){", 'pave-branch')

# ===================== ДОРОГИ: ИЕРАРХИЯ, ТОЛЩИНА =====================
rx(r"const ROAD_DEF = \{.*?\n\};",
   """const ROAD_DEF = {
  // v1.1.287: иерархия сверху вниз: асфальт большой > асфальт дворовый > площадки/парковки > плитка > лесная тропинка
  0: ['road', 12, 0.098], 1: ['road', 10, 0.096], 2: ['road', 8, 0.094], 3: ['alley', 6.5, 0.090], 4: ['alley', 4.5, 0.088],
  5: ['pave', 5, 0.084], 6: ['pave', 1.8, 0.080], 7: ['trail', 1.4, 0.076], 8: ['pave', 1.6, 0.082], 9: ['pave', 2.5, 0.084], 10: ['zebra', 3, 0.100]
};""", 'road-def')
rep("function ribbon(g, P, width, y, uSpan, vTile, useTerrain){",
    "function ribbon(g, P, width, y, uSpan, vTile, useTerrain, skirt){", 'ribbon-sig')
rep("  const SKIRT = useTerrain ? (0.55 + width * 0.06) : 0;",
    "  const SKIRT = useTerrain ? (skirt !== undefined ? skirt : 0.55 + width * 0.06) : 0;", 'ribbon-skirt')
rep("    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2, true);",
    "    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2, true, grp === 'trail' ? 0.05 : 0.12);", 'ribbon-call')

# ===================== НОЧЬ =====================
rep("vl = vOverride;", "vl = vOverride * mix(0.12, 1.0, uDayMix);", 'tree-night')
rep("float lit = 0.55 + 0.55 * dl;", "float lit = 0.55 + 0.55 * dl * smoothstep(0.35, 0.9, uDayMix);", 'house-lit')
rep("  float camt = 0.32 * smoothstep(1.0, 3.5, vDep) * (1.0 - smoothstep(70.0, 210.0, vDepth));",
    "  float camt = 0.32 * smoothstep(1.0, 3.5, vDep) * (1.0 - smoothstep(70.0, 210.0, vDepth)) * mix(0.12, 1.0, uDayMix);", 'caustic-night')
rep("  vec3 foamCol = vec3(0.90, 0.93, 0.95) * (0.72 + 0.28 * dif);",
    "  vec3 foamCol = vec3(0.90, 0.93, 0.95) * (0.72 + 0.28 * dif) * mix(0.25, 1.0, uDayMix);", 'foam-night')
rep("  blk *= 1.0 - smoothstep(80.0, 220.0, vDepth);",
    "  blk *= (1.0 - smoothstep(80.0, 220.0, vDepth)) * (1.0 - smoothstep(350.0, 500.0, vDepth));", 'foam-dist')
rep("  vec3 foamCol = vec3(0.90, 0.93, 0.95);\n  c = mix(c, foamCol, clamp(foam * 1.15, 0.0, 1.0));",
    "  vec3 foamCol = vec3(0.90, 0.93, 0.95) * mix(0.25, 1.0, uDayMix);\n  float ffade = 1.0 - smoothstep(350.0, 500.0, vDepth);\n  c = mix(c, foamCol, clamp(foam * 1.15 * ffade, 0.0, 1.0));", 'shore-foam')
rep("  a = max(a, foam * 0.9);", "  a = max(a, foam * 0.9 * ffade);", 'shore-alpha')

# ===================== ВЕРСИЯ =====================
rep("const VERSION = 'v1.1.286';", "const VERSION = 'v1.1.287';", 'ver')
rep("<title>PS1 City Walker — v1.1.286</title>", "<title>PS1 City Walker — v1.1.287</title>", 'title')
rep("<h3>PS1 City Explorer — v1.1.286</h3>", "<h3>PS1 City Explorer — v1.1.287</h3>", 'h3')

open(DST, 'w', encoding='utf-8').write(s)
print('байт:', len(s.encode()))
for k, blk in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", s, flags=re.S)):
    fn = f'/tmp/t287_{k}.js'
    open(fn, 'w', encoding='utf-8').write(blk)
    r = subprocess.run(['node', '--check', fn], capture_output=True, text=True)
    print('script', k, 'OK' if r.returncode == 0 else 'FAIL ' + r.stderr[:400])
