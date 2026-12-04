"""v0.1.283 -> v0.1.284: фикс звука (sin/cos в кроссфейде, рампы, LFO на отдельный узел, глушение в 0), редкие затухания, зерно 640x360, брызги шире и по 2-3 капли, штрих дождя 0.42 м

Перенесено из legacy/tools/make284.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 283
TO = 284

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
    # 1. ДОЖДЬ: ФИКСИРОВАННАЯ ДЛИНА ШТРИХА
    # =====================================================================
    rep("""    const fallV = 12.0 + 10.0 * WEATHER.precip;
    rm.uPhase.value += fallV * dt;
    rm.uLen.value = 0.028 * fallV;""",
    """    const fallV = 12.0 + 10.0 * WEATHER.precip;
    rm.uPhase.value += fallV * dt;
    // v0.1.284: длина штриха ФИКСИРОВАНА. Пропорциональная скорость давала
    // «сосульки» в ливень. 0.42 м — между прежними 0.34 и 0.62.
    rm.uLen.value = 0.42;""", 'rain-len')

    # =====================================================================
    # 2. ЗЕРНО: ВЫШЕ РАЗРЕШЕНИЕ, 100% = ТЕКУЩИЙ ВИД ПРИ ПОЛНОМ ДОЖДЕ
    # =====================================================================
    old_grain = s[s.index("let GRAIN = null;"):s.index("function buildStars(){")]
    NEW_GRAIN = r'''let GRAIN = null;
const GRAIN_W = 640, GRAIN_H = 360;
function grainInit(){
  const cv = document.getElementById('grain');
  if (!cv) return;
  // v0.1.284: было 160x120 — на весь экран это давало огромные квадраты.
  // 640x360 при 1600x900 даёт увеличение 2.5x, зерно читается как шум, а не как плитка.
  cv.width = GRAIN_W; cv.height = GRAIN_H;
  const ctx = cv.getContext('2d');
  GRAIN = { cv, ctx, img: ctx.createImageData(GRAIN_W, GRAIN_H), t: 0, last: -1 };
  updateGrain(0.5);
}
function updateGrain(dt){
  if (!GRAIN) return;
  const c = Settings.cur || {};
  const amt = (typeof c.grain === 'number' ? c.grain : 100) / 100;
  const p = WEATHER.precip;
  // v0.1.284: шкала перенормирована. Раньше максимум был 0.20 непрозрачности,
  // и «100%» на ползунке означало всего пятую часть. Теперь 0.20 = 100% при
  // полном дожде, а ползунок масштабирует уже от этой базы.
  const o = p < 0.02 ? 0 : Math.min(0.60, 0.20 * amt * Math.pow(p, 0.55));
  GRAIN.cv.style.opacity = o.toFixed(3);
  if (o <= 0) return;
  GRAIN.t -= dt;
  if (GRAIN.t > 0) return;
  GRAIN.t = 1 / 15;
  const d = GRAIN.img.data;
  for (let i = 0; i < d.length; i += 4){
    const v = 96 + Math.random() * 128;
    d[i] = d[i + 1] = d[i + 2] = v;
    d[i + 3] = 255;
  }
  GRAIN.ctx.putImageData(GRAIN.img, 0, 0);
}
'''
    s = s.replace(old_grain, NEW_GRAIN)

    # =====================================================================
    # 3. БРЫЗГИ: ШИРЕ РАДИУС, 2-3 КАПЛИ НА КЛАСТЕР
    # =====================================================================
    rep("const RIPPLE_N = 260, DROPLET_N = 220;", "const RIPPLE_N = 300, DROPLET_N = 420;", 'spl-n')

    rep("""      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 15;
      const x = player.x + Math.cos(a) * r, z = player.z + Math.sin(a) * r;
      const wl = Water.at(x, z);""",
    """      // v0.1.284: радиус 15 -> 24 м
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 24;
      const x = player.x + Math.cos(a) * r, z = player.z + Math.sin(a) * r;
      const wl = Water.at(x, z);""", 'rip-r')

    rep("""    D.acc += 320 * rate * dt;
    while (D.acc >= 1){
      D.acc -= 1;
      const i = D.next; D.next = (D.next + 1) % D.n;
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 11;
      const x = player.x + Math.cos(a) * r, z = player.z + Math.sin(a) * r;
      if (Water.at(x, z) != null) continue;     // капли только на суше
      const gy = TER.get(x, z);
      D.pos[i * 3] = x; D.pos[i * 3 + 1] = gy + 0.02; D.pos[i * 3 + 2] = z;
      D.gy[i] = gy;
      D.vel[i * 3] = (Math.random() - 0.5) * 0.5;
      D.vel[i * 3 + 1] = 0.6 + Math.random() * 0.9;
      D.vel[i * 3 + 2] = (Math.random() - 0.5) * 0.5;
      D.tt[i] = 0; D.life[i] = 0.30 + Math.random() * 0.25; D.age[i] = 0;
    }""",
    """    // v0.1.284: радиус 11 -> 19 м, и на каждый удар не одна капля, а 2-3
    D.acc += 150 * rate * dt;
    while (D.acc >= 1){
      D.acc -= 1;
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 19;
      const bx = player.x + Math.cos(a) * r, bz = player.z + Math.sin(a) * r;
      if (Water.at(bx, bz) != null) continue;   // капли только на суше
      const cnt = 2 + (Math.random() < 0.5 ? 1 : 0);
      for (let j = 0; j < cnt; j++){
        const i = D.next; D.next = (D.next + 1) % D.n;
        const sx = bx + (Math.random() - 0.5) * 0.16;
        const sz = bz + (Math.random() - 0.5) * 0.16;
        const gy = TER.get(sx, sz);
        D.pos[i * 3] = sx; D.pos[i * 3 + 1] = gy + 0.02; D.pos[i * 3 + 2] = sz;
        D.gy[i] = gy;
        D.vel[i * 3] = (Math.random() - 0.5) * 0.7;
        D.vel[i * 3 + 1] = 0.5 + Math.random() * 1.1;
        D.vel[i * 3 + 2] = (Math.random() - 0.5) * 0.7;
        D.tt[i] = 0; D.life[i] = 0.28 + Math.random() * 0.26; D.age[i] = 0;
      }
    }""", 'drop-cluster')

    # =====================================================================
    # 4. ЗВУК: КРОССФЕЙД (sin/cos БЫЛИ ПЕРЕПУТАНЫ), РАМПЫ, ГЛУШЕНИЕ
    # =====================================================================
    rep("""  for (let k = 0; k < N; k++){
    if (k < X){
      const t = k / X;
      d[k] = s[k] * Math.cos(t * Math.PI * 0.5) + s[N + k] * Math.sin(t * Math.PI * 0.5);
    } else d[k] = s[k];
  }""",
    """  // v0.1.284: ГЛАВНАЯ ПРИЧИНА ЩЕЛЧКА НА СТЫКЕ. sin и cos стояли наоборот.
  //
  // Было: d[0] = s[0] (cos(0)=1), d[N-1] = s[N-1]. При зацикливании после
  // d[N-1] идёт d[0], то есть стык s[N-1] -> s[0] — РАЗРЫВ сигнала.
  //
  // Стало: в начале буфера нарастает s[N+k] и гаснет s[k]. Тогда
  // d[0] = s[N], а d[N-1] = s[N-1], и стык s[N-1] -> s[N] НЕПРЕРЫВЕН
  // (это соседние сэмплы одного и того же шума).
  for (let k = 0; k < N; k++){
    if (k < X){
      const t = k / X;
      d[k] = s[k] * Math.sin(t * Math.PI * 0.5) + s[N + k] * Math.cos(t * Math.PI * 0.5);
    } else d[k] = s[k];
  }""", 'xface')

    # ambientInit: LFO на отдельный узел, убрать конфликт за параметр
    old_amb = s[s.index("function ambientInit(){"):s.index("function lakeProxNow(){")]
    NEW_AMB = r'''function ambientInit(){
  const g = (v) => { const x = AC.createGain(); x.gain.value = v; return x; };
  const filt = (type, f, q) => { const x = AC.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = q || 0.7; return x; };
  const src = (kind, secs, seed) => { const x = AC.createBufferSource(); x.buffer = loopBuf(kind, secs, seed); x.loop = true; x.start(); return x; };

  FOOT_BUS = g(1); FOOT_BUS.connect(AC.destination);

  // ---- дождь ----
  // v0.1.284: LFO больше не пишет в тот же AudioParam, что и audioUpdate.
  // Раньше два источника спорили за rainG.gain: setTargetAtTime каждый кадр
  // плюс сигнал LFO — отсюда «дышит и не выключается».
  // Теперь цепочка: слои -> rainG (управляет audioUpdate) -> rainMod (управляет LFO) -> выход.
  const rainG = g(0), rainMod = g(1);
  const LAY = [[11.3, 1, 900, 7000, 0.50], [17.9, 2, 1400, 5600, 0.36], [23.7, 3, 600, 9000, 0.30]];
  for (const [secs, seed, hp, lp, w] of LAY){
    const x = src('white', secs, seed), h = filt('highpass', hp), l = filt('lowpass', lp), gg = g(w);
    x.connect(h); h.connect(l); l.connect(gg); gg.connect(rainG);
  }
  {
    const x = src('drops', 13.7, 7), h = filt('highpass', 2500), gg = g(0.55);
    x.connect(h); h.connect(gg); gg.connect(rainG);
  }
  rainG.connect(rainMod); rainMod.connect(AC.destination);

  // ---- ветер ----
  const windG = g(0), windF = filt('lowpass', 400);
  for (const [secs, seed, w] of [[19.3, 11, 0.70], [27.1, 13, 0.40]]){
    const x = src('brown', secs, seed), gg = g(w);
    x.connect(gg); gg.connect(windF);
  }
  windF.connect(windG); windG.connect(AC.destination);

  // ---- шелест ----
  const rustG = g(0), rustF = filt('bandpass', 3200, 0.7);
  { const x = src('white', 15.1, 17); x.connect(rustF); rustF.connect(rustG); }
  rustG.connect(AC.destination);

  // ---- озеро ----
  const lakeG = g(0), lakeMod = g(1), lakeF = filt('lowpass', 900);
  { const x = src('water', 21.7, 19); x.connect(lakeF); lakeF.connect(lakeG); }
  lakeG.connect(lakeMod); lakeMod.connect(AC.destination);

  const lfo = AC.createOscillator(); lfo.frequency.value = 0.12;
  const lfoAmt = g(0.35); lfo.connect(lfoAmt); lfoAmt.connect(lakeMod.gain); lfo.start();

  // «дыхание» дождя — в отдельный узел, не в rainG.gain
  const mLFO = AC.createOscillator(); mLFO.frequency.value = 0.043;
  const mAmp = g(0.16); mLFO.connect(mAmp); mAmp.connect(rainMod.gain); mLFO.start();

  AMB = {
    rain: { g: rainG, mod: rainMod, cur: -1 },
    wind: { g: windG, f: windF, cur: -1 },
    rustle: { g: rustG, cur: -1 },
    lake: { g: lakeG, mod: lakeMod, cur: -1 },
    dipT: 25 + Math.random() * 30, dipLeft: 0
  };
}

'''
    s = s.replace(old_amb, NEW_AMB)

    # audioUpdate: линейные рампы + жёсткое глушение
    # ВАЖНО: в 283 между audioUpdate и шагами лежит ещё burst() — его надо сохранить
    _burst = s[s.index("function burst(o){"):s.index("\n}\n", s.index("function burst(o){")) + 3]
    old_upd = s[s.index("function audioUpdate(dt){"):s.index("// v0.1.283: шаги переписаны")]
    assert "function burst" in old_upd
    NEW_UPD = r'''// v0.1.283: плавное изменение без «залипания» на нуле.
// v0.1.284: setTargetAtTime вызывался КАЖДЫЙ КАДР, то есть создавал тысячи
// событий в timeline параметра и никогда не доходил до цели. Заменено на
// linearRampToValueAtTime, и только когда цель реально изменилась.
// Ниже 2% громкость ставится ровно в 0 — слой физически замолкает.
function setGain(node, key, target, t){
  if (node.cur !== undefined && Math.abs(node.cur - target) < 0.0008) return;
  node.cur = target;
  const p = node.g.gain;
  p.cancelScheduledValues(t);
  p.setValueAtTime(p.value, t);
  p.linearRampToValueAtTime(target, t + 0.35);
}

function audioUpdate(dt){
  if (!AC || !AMB) return;
  lakeT -= dt;
  if (lakeT <= 0){ lakeT = 0.25; LAKE_PROX = lakeProxNow(); }
  const pr = WEATHER.precip, wK = Math.min(1, WEATHER.windSpeed / 12), t = AC.currentTime;
  const M = vol('volMaster');

  // редкое случайное затухание: раз в 25-55 с, на 1.5-4 с, до -35%
  if (AMB.dipLeft > 0){ AMB.dipLeft -= dt; }
  else if (AMB.dipT > 0){ AMB.dipT -= dt; }
  else { AMB.dipLeft = 1.5 + Math.random() * 2.5; AMB.dipT = 25 + Math.random() * 30; }
  const dip = AMB.dipLeft > 0 ? 0.65 : 1.0;

  // дождь: ниже 2% осадков — ровно ноль
  const rainT = pr < 0.02 ? 0 : 0.26 * Math.sqrt(pr) * vol('volRain') * M * dip;
  setGain(AMB.rain, 'rain', rainT, t);

  // ветер: база 0.03 УБРАНА, при штиле ровно ноль
  const windT = WEATHER.windSpeed < 0.5 ? 0 : (0.22 * wK) * vol('volWind') * M * dip;
  setGain(AMB.wind, 'wind', windT, t);
  if (AMB.wind.f) AMB.wind.f.frequency.setTargetAtTime(300 + 700 * wK, t, 0.5);

  const rustT = (wK < 0.15) ? 0 : 0.12 * wK * wK * vol('volRustle') * M;
  setGain(AMB.rustle, 'rustle', rustT, t);

  const lkT = LAKE_PROX < 0.05 ? 0 : LAKE_PROX * (0.12 + 0.45 * wK) * vol('volLake') * M;
  setGain(AMB.lake, 'lake', lkT, t);
}

'''
    s = s.replace(old_upd, NEW_UPD + _burst)

    # версия
    rep("const VERSION = 'v0.1.283';", "const VERSION = 'v0.1.284';", 'ver')
    rep("<title>PS1 City Walker — v0.1.283</title>", "<title>PS1 City Walker — v0.1.284</title>", 'title')
    rep("<h3>PS1 City Explorer — v0.1.283</h3>", "<h3>PS1 City Explorer — v0.1.284</h3>", 'h3')
