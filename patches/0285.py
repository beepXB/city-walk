"""v0.1.284 -> v0.1.285: шаги (асфальт одним ударом, мокрый берег = земля), шелест с порывами и деревьями, озеро шлепками, дождь подложка/капли, новые громкости

Перенесено из legacy/tools/make285.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 284
TO = 285

s = ''


def apply(text):
    global s
    s = text
    _steps()
    return s


def _steps():
    global s
    def rep(old, new, tag, cnt=1):
        global s
        n = s.count(old)
        assert n == cnt, (tag, n)
        s = s.replace(old, new)

    # =====================================================================
    # 1. ИНДЕКС ДЕРЕВЬЕВ (для шелеста по близости)
    # =====================================================================
    INDEX = r'''// v0.1.285: индекс деревьев для шелеста. Деревья декодируются в buildForest,
// там же складываем их XZ в плоский массив и в сетку 24 м, чтобы близость
// считалась по нескольким ячейкам, а не перебором всех деревьев.
let TREE_PTS = null, TREE_MAP = null;
const TREE_CELL = 24;
function buildTreeIndex(pts){
  TREE_PTS = pts;
  TREE_MAP = new Map();
  for (let i = 0; i < pts.length; i += 2){
    const k = Math.floor(pts[i] / TREE_CELL) + ',' + Math.floor(pts[i + 1] / TREE_CELL);
    let a = TREE_MAP.get(k);
    if (!a){ a = []; TREE_MAP.set(k, a); }
    a.push(i);
  }
}
function treeNear(x, z, r){
  if (!TREE_MAP || !TREE_PTS) return 0;
  const c0x = Math.floor((x - r) / TREE_CELL), c1x = Math.floor((x + r) / TREE_CELL);
  const c0z = Math.floor((z - r) / TREE_CELL), c1z = Math.floor((z + r) / TREE_CELL);
  const r2 = r * r;
  let n = 0;
  for (let cx = c0x; cx <= c1x; cx++){
    for (let cz = c0z; cz <= c1z; cz++){
      const a = TREE_MAP.get(cx + ',' + cz);
      if (!a) continue;
      for (let j = 0; j < a.length; j++){
        const i = a[j];
        const dx = TREE_PTS[i] - x, dz = TREE_PTS[i + 1] - z;
        if (dx * dx + dz * dz <= r2) n++;
      }
    }
  }
  return n;
}

function buildForest(){'''
    rep("function buildForest(){", INDEX, 'tree-index')

    rep("""  let made = 0;
  for (const ch of FOREST.ch){""",
    """  let made = 0;
  const pts = [];
  for (const ch of FOREST.ch){""", 'pts-init')

    rep("""      const z = (ch.minz + dv.getUint16((n + i)*2, true)) * 0.1;""",
    """      const z = (ch.minz + dv.getUint16((n + i)*2, true)) * 0.1;
      pts.push(x, z);""", 'pts-push')

    rep("""  console.log('лес:', made, 'деревьев, чанков', FOREST.ch.length);""",
    """  buildTreeIndex(pts);
  console.log('лес:', made, 'деревьев, чанков', FOREST.ch.length);""", 'pts-build')

    # =====================================================================
    # 2. НОВЫЙ ЗВУК ШАГА: ОДИН УДАР, ДВЕ ВЕТВИ ФИЛЬТРА
    # =====================================================================
    THUD = r'''// v0.1.285: один шумовой всплеск, разведённый на две ветви фильтра и сведённый
// в общую огибающую. Раньше шаг по асфальту собирался из ТРЁХ отдельных burst()
// с задержками 0/12/18 мс; каждый burst — самостоятельный клик с атакой 2 мс,
// поэтому получалось «тук-тук-тук» ножом по дереву, а не шаг.
function thud(o){
  if (!AC) return;
  const t = AC.currentTime, d = o.dur;
  const src = AC.createBufferSource(); src.buffer = noiseBuf();
  const g = AC.createGain();
  const peak = Math.max(0.0002, o.gain);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(peak, t + (o.att || 0.012));
  g.gain.exponentialRampToValueAtTime(0.0001, t + d);
  const fl = AC.createBiquadFilter(); fl.type = 'lowpass';
  fl.frequency.setValueAtTime(o.lf0, t);
  fl.frequency.exponentialRampToValueAtTime(o.lf1, t + d);
  fl.Q.value = o.lq || 0.7;
  const gl = AC.createGain(); gl.gain.value = o.lg || 1.0;
  const fh = AC.createBiquadFilter(); fh.type = 'bandpass';
  fh.frequency.setValueAtTime(o.hf0, t);
  fh.frequency.exponentialRampToValueAtTime(o.hf1, t + d);
  fh.Q.value = o.hq || 0.8;
  const gh = AC.createGain(); gh.gain.value = o.hg || 0.2;
  src.connect(fl); fl.connect(gl); gl.connect(g);
  src.connect(fh); fh.connect(gh); gh.connect(g);
  g.connect(FOOT_BUS || AC.destination);
  src.start(t, Math.random() * 1.5, d + 0.03);
  src.stop(t + d + 0.03);
}

function playStep(run){'''
    rep("function playStep(run){", THUD, 'thud')

    # тело playStep: две поверхности вместо трёх
    old_body = s[s.index("  if (!ROAD_GRID && world && world.city) ROAD_GRID = buildRoadGrid(world.city);\n  const surf = (ROAD_GRID"):s.index("function sfxSplash(vol_){")]
    NEW_BODY = r'''  if (!ROAD_GRID && world && world.city) ROAD_GRID = buildRoadGrid(world.city);
  // v0.1.285: категория «мокрый берег» убрана по просьбе. Её звук признан
  // нормальным для обычной земли, поэтому он и стал землёй.
  const isRoad = ROAD_GRID && distRoad(ROAD_GRID, player.x, player.z) < 4;

  if (isRoad){
    // асфальт: глухой удар с низким телом и еле слышным тиком поверхности
    thud({ dur: 0.11 * sh, att: 0.014,
           lf0: 250 * pv, lf1: 105 * pv, lq: 0.7, lg: 1.0,
           hf0: 2500 * pv, hf1: 1500 * pv, hq: 0.8, hg: 0.14,
           gain: 0.16 * gv * k });
  } else {
    // земля: прежний «мокрый берег» без изменений — его одобрили
    burst({ dur: 0.10 * sh, f0: 420 * pv, f1: 190 * pv, type: 'bandpass', Q: 1.6, gain: 0.075 * gv * k, att: 0.006 });
    burst({ dur: 0.18 * sh, f0: 900 * pv, f1: 260 * pv, type: 'lowpass', Q: 0.9, gain: 0.09 * gv * k, att: 0.008, delay: 0.008 });
    burst({ dur: 0.06 * sh, f0: 260 * pv, f1: 140 * pv, type: 'lowpass', Q: 0.6, gain: 0.07 * gv * k, att: 0.004, delay: 0.02 });
  }
}

'''
    s = s.replace(old_body, NEW_BODY)

    # =====================================================================
    # 3. ШЛЕПОК ВОДЫ (для озера)
    # =====================================================================
    LAP = r'''// v0.1.285: шлепок у кромки. Ровный шум через ФНЧ звучал как второй ветер —
// у настоящей воды слышны именно отдельные всплески, а не подложка.
function sfxLap(v){
  if (!AC || v <= 0.002) return;
  const d = 0.16 + Math.random() * 0.22;
  burst({ dur: d, f0: 520 + Math.random() * 300, f1: 250 + Math.random() * 190,
          type: 'lowpass', Q: 0.8, gain: v, att: 0.012 });
  burst({ dur: d * 0.7, f0: 900 + Math.random() * 900, f1: 1600 + Math.random() * 1200,
          type: 'bandpass', Q: 0.8, gain: v * 0.45, att: 0.008, delay: 0.01 });
}

function sfxDrop(vol_){'''
    rep("function sfxDrop(vol_){", LAP, 'lap-sfx')

    # =====================================================================
    # 4. AMBIENT: ПОДЛОЖКА/КАПЛИ ДОЖДЯ, ДВА СЛОЯ ШЕЛЕСТА
    # =====================================================================
    rep("""  const rainG = g(0), rainMod = g(1);
  const LAY = [[11.3, 1, 900, 7000, 0.50], [17.9, 2, 1400, 5600, 0.36], [23.7, 3, 600, 9000, 0.30]];
  for (const [secs, seed, hp, lp, w] of LAY){
    const x = src('white', secs, seed), h = filt('highpass', hp), l = filt('lowpass', lp), gg = g(w);
    x.connect(h); h.connect(l); l.connect(gg); gg.connect(rainG);
  }
  {
    const x = src('drops', 13.7, 7), h = filt('highpass', 2500), gg = g(0.55);
    x.connect(h); h.connect(gg); gg.connect(rainG);
  }
  rainG.connect(rainMod); rainMod.connect(AC.destination);""",
    """  // v0.1.285: подложка и капли разведены по отдельным узлам. При слабых осадках
  // подложка тише, а капли громче — иначе мелкий дождь звучит как приглушённый ливень.
  const rainG = g(0), rainMod = g(1), rainBed = g(1), rainDrop = g(1);
  const LAY = [[11.3, 1, 900, 7000, 0.50], [17.9, 2, 1400, 5600, 0.36], [23.7, 3, 600, 9000, 0.30]];
  for (const [secs, seed, hp, lp, w] of LAY){
    const x = src('white', secs, seed), h = filt('highpass', hp), l = filt('lowpass', lp), gg = g(w);
    x.connect(h); h.connect(l); l.connect(gg); gg.connect(rainBed);
  }
  rainBed.connect(rainG);
  {
    const x = src('drops', 13.7, 7), h = filt('highpass', 2500), gg = g(1);
    x.connect(h); h.connect(gg); gg.connect(rainDrop);
  }
  rainDrop.connect(rainG);
  rainG.connect(rainMod); rainMod.connect(AC.destination);""", 'rain-split')

    rep("""  // ---- шелест ----
  const rustG = g(0), rustF = filt('bandpass', 3200, 0.7);
  { const x = src('white', 15.1, 17); x.connect(rustF); rustF.connect(rustG); }
  rustG.connect(AC.destination);""",
    """  // ---- шелест: два слоя, каждый со своей громкостью под порыв ----
  const rustG = g(1), rustLayers = [];   // v0.1.285: громкость несут СЛОИ, мастер открыт
  for (const [secs, seed, bp, q, w] of [[15.1, 17, 3000, 0.7, 1.0], [9.7, 23, 2100, 0.9, 0.55]]){
    const lg = g(0);
    const x = src('white', secs, seed), f = filt('bandpass', bp, q);
    x.connect(f); f.connect(lg); lg.connect(rustG);
    rustLayers.push({ g: lg, cur: -1, w });
  }
  rustG.connect(AC.destination);""", 'rust-layers')

    rep("""  // ---- озеро ----
  const lakeG = g(0), lakeMod = g(1), lakeF = filt('lowpass', 900);
  { const x = src('water', 21.7, 19); x.connect(lakeF); lakeF.connect(lakeG); }
  lakeG.connect(lakeMod); lakeMod.connect(AC.destination);""",
    """  // ---- озеро: тихая подложка, основной звук дают шлепки ----
  const lakeG = g(0), lakeMod = g(1), lakeF = filt('lowpass', 520);
  { const x = src('water', 21.7, 19); x.connect(lakeF); lakeF.connect(lakeG); }
  lakeG.connect(lakeMod); lakeMod.connect(AC.destination);""", 'lake-bed')

    rep("""  AMB = {
    rain: { g: rainG, mod: rainMod, cur: -1 },
    wind: { g: windG, f: windF, cur: -1 },
    rustle: { g: rustG, cur: -1 },
    lake: { g: lakeG, mod: lakeMod, cur: -1 },
    dipT: 25 + Math.random() * 30, dipLeft: 0
  };""",
    """  AMB = {
    rain: { g: rainG, mod: rainMod, cur: -1,
            bed: { g: rainBed, cur: -1 }, drop: { g: rainDrop, cur: -1 } },
    wind: { g: windG, f: windF, cur: -1 },
    rustle: { g: rustG, layers: rustLayers, cur: -1,
              gT: 0, gDur: 2.5, gFrom: 0.3, gTo: 0.9, gAmp: 0.6 },
    lake: { g: lakeG, mod: lakeMod, cur: -1, lapAcc: 0 },
    dipT: 25 + Math.random() * 30, dipLeft: 0
  };""", 'amb-obj')

    # =====================================================================
    # 5. audioUpdate: порывы шелеста, шлепки, перекос дождя, шлепки в такт
    # =====================================================================
    # burst лежит МЕЖДУ audioUpdate и playStep, поэтому срез его задевает.
    # Вырезаем его из исходного 284 и возвращаем в конец нового audioUpdate.
    src284 = _load(284)
    _bs = src284.index("function burst(o){")
    _be = src284.index("\n}\n", _bs) + 3
    _burst284 = src284[_bs:_be]
    assert "function burst" in _burst284

    old_upd = s[s.index("  // дождь: ниже 2% осадков — ровно ноль"):s.index("// v0.1.285: один шумовой всплеск")]
    NEW_UPD = r'''  // дождь: ниже 2% осадков — ровно ноль
  const rainT = pr < 0.02 ? 0 : 0.26 * Math.sqrt(pr) * vol('volRain') * M * dip;
  setGain(AMB.rain, 'rain', rainT, t);
  if (pr >= 0.02){
    // v0.1.285: слабый дождь — больше отдельных капель и меньше глухой подложки
    const pw = Math.min(1, pr);
    setGain(AMB.rain.bed,  'bed',  0.50 + 0.50 * pw, t);
    setGain(AMB.rain.drop, 'drop', 1.80 - 1.20 * pw, t);
  }

  // ветер: база убрана, при штиле ровно ноль
  const windT = WEATHER.windSpeed < 0.5 ? 0 : (0.22 * wK) * vol('volWind') * M * dip;
  setGain(AMB.wind, 'wind', windT, t);
  if (AMB.wind.f) AMB.wind.f.frequency.setTargetAtTime(300 + 700 * wK, t, 0.5);

  // ---- шелест: порывы + привязка к деревьям ----
  const R = AMB.rustle;
  const cnt = (world && player) ? treeNear(player.x, player.z, 26) : 0;
  const treeK = Math.min(1, cnt / 6);
  const rustBase = (wK < 0.15 || treeK <= 0) ? 0 : 0.24 * wK * wK * treeK * vol('volRustle') * M * dip;
  if (rustBase > 0){
    // огибающая: плавные нерегулярные всплески 1.4–6.4 с, спад медленнее подъёма
    R.gT += dt;
    if (R.gT >= R.gDur){
      R.gT = 0;
      R.gDur = 1.4 + Math.random() * 5.0;
      R.gFrom = R.gAmp;
      R.gTo = (Math.random() < 0.45) ? 0.06 + Math.random() * 0.22
                                     : 0.55 + Math.random() * 0.45;
    }
    const u = Math.min(1, R.gT / R.gDur);
    const sm = u * u * (3 - 2 * u);
    R.gAmp = R.gFrom + (R.gTo - R.gFrom) * sm;
  } else R.gAmp = 0;
  for (const L of R.layers) setGain(L, 'l', rustBase * R.gAmp * L.w, t);

  // ---- озеро: тихая подложка + нерегулярные шлепки ----
  const lkT = LAKE_PROX < 0.05 ? 0 : LAKE_PROX * (0.12 + 0.45 * wK) * vol('volLake') * M;
  setGain(AMB.lake, 'lake', lkT * 0.30, t);
  if (lkT > 0.004){
    AMB.lake.lapAcc += dt * LAKE_PROX * (0.8 + 2.2 * wK) * 1.6;
    while (AMB.lake.lapAcc >= 1){
      AMB.lake.lapAcc -= 1;
      sfxLap(lkT * (0.35 + Math.random() * 0.65));
    }
  } else AMB.lake.lapAcc = 0;
}

'''
    s = s.replace(old_upd, NEW_UPD + _burst284)

    # =====================================================================
    # 6. СКОРОСТЬ КАПЕЛЬ 16 + 16·осадки
    # =====================================================================
    rep("    const fallV = 12.0 + 10.0 * WEATHER.precip;", "    const fallV = 16.0 + 16.0 * WEATHER.precip;", 'fall')

    # =====================================================================
    # 7. ГРОМКОСТИ ПО УМОЛЧАНИЮ
    # =====================================================================
    old_def = s[s.index("              volMaster: 100, volMusic: 100,"):s.index("              sunReal: true, sunTime: '12:00'")]
    NEW_DEF = """              // v0.1.285: стартовые громкости из подбора пользователя
              // (условия: осадки 5%, ветер 4 м/с)
              volMaster: 100, volMusic: 100, volRain: 35, volWind: 25,
              volRustle: 15, volLake: 30, volStepWalk: 90, volStepRun: 90,
              volSplash: 60, volDrop: 50, volJump: 50, volBite: 55, volGrowl: 80,
"""
    s = s.replace(old_def, NEW_DEF)

    # версия
    rep("const VERSION = 'v0.1.284';", "const VERSION = 'v0.1.285';", 'ver')
    rep("<title>PS1 City Walker — v0.1.284</title>", "<title>PS1 City Walker — v0.1.285</title>", 'title')
    rep("<h3>PS1 City Explorer — v0.1.284</h3>", "<h3>PS1 City Explorer — v0.1.285</h3>", 'h3')
