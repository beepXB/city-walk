"""v0.1.282 -> v0.1.283: дождь 12+10·осадки, брызги заново (рябь + пиксельные капли), экранное зерно, равномощный кроссфейд и слои петель, шаги с разбросом, меню звука на 13 ползунков

Перенесено из legacy/tools/make283.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 282
TO = 283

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
    # 1. СКОРОСТЬ ДОЖДЯ: 12 + 10·осадки
    # =====================================================================
    rep("""    const fallV = 4.5 + 4.0 * WEATHER.precip;
    rm.uPhase.value += fallV * dt;
    rm.uLen.value = 0.1 + 0.02 * fallV;""",
    """    // v0.1.283: 4.5+4 было слишком медленно (12 м/с — минимум, 22 — в ливень).
    // Длина штриха пропорциональна скорости: при 12 м/с 0.34 м, при 22 — 0.62 м.
    const fallV = 12.0 + 10.0 * WEATHER.precip;
    rm.uPhase.value += fallV * dt;
    rm.uLen.value = 0.028 * fallV;""", 'rain-speed')

    # =====================================================================
    # 2. БРЫЗГИ: рябь на воде (горизонтальные квады) + капли на земле
    # =====================================================================
    old_start = s.index("const SPL_N = 420;")
    old_end = s.index("function buildStars(){")
    NEW_SPL = r'''const RIPPLE_N = 260, DROPLET_N = 220;
let SPL = null, AMB = null, FOOT_BUS = null, LAKE_PROX = 0, lakeT = 0, lastDrop = 0, noiseB = null;

// v0.1.283: брызги переписаны. Было — точечные спрайты с кольцом, читались как
// мыльные пузыри. Стало два отдельных явления:
//   вода  — плоское кольцо РЯБИ, лежащее в плоскости поверхности (как в GTA3);
//   земля — 3-5 мелких ПИКСЕЛЬНЫХ капель, летящих вверх и падающих под гравитацией.
function buildSplashes(){
  // ---------- рябь на воде ----------
  const n = RIPPLE_N;
  const cen = new Float32Array(n * 4 * 3);
  const cor = new Float32Array(n * 4 * 2);
  const age = new Float32Array(n * 4).fill(1);
  const sed = new Float32Array(n * 4);
  const idx = new Uint16Array(n * 6);
  const C4 = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  for (let i = 0; i < n; i++){
    for (let c = 0; c < 4; c++){
      cor[(i * 4 + c) * 2] = C4[c][0];
      cor[(i * 4 + c) * 2 + 1] = C4[c][1];
      sed[i * 4 + c] = Math.random();
    }
    idx[i * 6] = i * 4;     idx[i * 6 + 1] = i * 4 + 1; idx[i * 6 + 2] = i * 4 + 2;
    idx[i * 6 + 3] = i * 4; idx[i * 6 + 4] = i * 4 + 2; idx[i * 6 + 5] = i * 4 + 3;
  }
  const geoR = new THREE.BufferGeometry();
  geoR.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 4 * 3), 3));
  geoR.setAttribute('aCenter', new THREE.BufferAttribute(cen, 3));
  geoR.setAttribute('aCorner', new THREE.BufferAttribute(cor, 2));
  geoR.setAttribute('aAge', new THREE.BufferAttribute(age, 1));
  geoR.setAttribute('aSeed', new THREE.BufferAttribute(sed, 1));
  geoR.setIndex(new THREE.BufferAttribute(idx, 1));

  const matR = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, depthTest: true, fog: false,
    side: THREE.DoubleSide,
    vertexShader: `
      attribute vec3 aCenter; attribute vec2 aCorner;
      attribute float aAge; attribute float aSeed;
      varying float vAge; varying vec2 vC;
      void main(){
        vAge = aAge; vC = aCorner;
        if (aAge >= 1.0){ gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
        float rad = (0.13 + 0.19 * aSeed) * (0.18 + 0.82 * aAge);
        vec3 p = aCenter + vec3(aCorner.x * rad, 0.0, aCorner.y * rad);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: `
      varying float vAge; varying vec2 vC;
      void main(){
        float d = length(vC);
        // тонкое кольцо у края квада: внутренность почти прозрачна
        float ring = 1.0 - smoothstep(0.0, 0.34, abs(d - 0.82));
        float a = ring * (1.0 - vAge) * 0.9;
        if (a < 0.02) discard;
        gl_FragColor = vec4(vec3(0.88, 0.93, 0.97), a);
      }`
  });
  const rip = new THREE.Mesh(geoR, matR);
  rip.frustumCulled = false;
  rip.renderOrder = 8;
  scene.add(rip);
  const R = { n, geo: geoR, cen, age, sed, mat: matR,
              tt: new Float32Array(n), life: new Float32Array(n).fill(1), next: 0, acc: 0 };

  // ---------- капли на земле ----------
  const m = DROPLET_N;
  const dpos = new Float32Array(m * 3);
  const dage = new Float32Array(m).fill(1);
  const dvel = new Float32Array(m * 3);
  const dgy  = new Float32Array(m);
  const geoD = new THREE.BufferGeometry();
  geoD.setAttribute('position', new THREE.BufferAttribute(dpos, 3));
  geoD.setAttribute('aAge', new THREE.BufferAttribute(dage, 1));
  const matD = new THREE.ShaderMaterial({
    uniforms: { uFocal: { value: 1 } },
    transparent: true, depthWrite: false, depthTest: true, fog: false,
    vertexShader: `
      attribute float aAge;
      uniform float uFocal;
      varying float vA;
      void main(){
        vA = 1.0 - aAge;
        if (aAge >= 1.0){ gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 0.0; return; }
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        // размер в пикселях буфера: 1-2 px, как точки в PS1
        gl_PointSize = clamp(uFocal * 0.035 / max(-mv.z, 0.3), 1.0, 2.5);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      varying float vA;
      void main(){
        // квадрат без сглаживания — пиксель
        if (vA < 0.05) discard;
        gl_FragColor = vec4(vec3(0.84, 0.90, 0.95), vA * 0.85);
      }`
  });
  const drp = new THREE.Points(geoD, matD);
  drp.frustumCulled = false;
  drp.renderOrder = 9;
  scene.add(drp);
  const D = { n: m, geo: geoD, pos: dpos, age: dage, vel: dvel, gy: dgy, mat: matD,
              tt: new Float32Array(m), life: new Float32Array(m).fill(1), next: 0, acc: 0 };

  return { rip: R, drp: D };
}

function updateSplashes(dt){
  if (!SPL) return;
  const R = SPL.rip, D = SPL.drp, pr = WEATHER.precip;
  const hpx = Math.max(1, renderer.domElement.height);
  D.mat.uniforms.uFocal.value = hpx / (2 * Math.tan(CFG.fov * Math.PI / 360));

  for (let i = 0; i < R.n; i++)
    if (R.age[i * 4] < 1){
      R.tt[i] += dt;
      const a = Math.min(1, R.tt[i] / R.life[i]);
      R.age[i * 4] = R.age[i * 4 + 1] = R.age[i * 4 + 2] = R.age[i * 4 + 3] = a;
    }

  for (let i = 0; i < D.n; i++){
    if (D.age[i] >= 1) continue;
    D.tt[i] += dt;
    D.age[i] = Math.min(1, D.tt[i] / D.life[i]);
    D.vel[i * 3 + 1] -= 9.8 * dt;
    D.pos[i * 3]     += D.vel[i * 3] * dt;
    D.pos[i * 3 + 1] += D.vel[i * 3 + 1] * dt;
    D.pos[i * 3 + 2] += D.vel[i * 3 + 2] * dt;
    if (D.pos[i * 3 + 1] <= D.gy[i]) D.age[i] = 1;
  }

  if (pr > 0.02 && world){
    const rate = Math.pow(pr, 1.1);
    R.acc += 170 * rate * dt;
    while (R.acc >= 1){
      R.acc -= 1;
      const i = R.next; R.next = (R.next + 1) % R.n;
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 15;
      const x = player.x + Math.cos(a) * r, z = player.z + Math.sin(a) * r;
      const wl = Water.at(x, z);
      if (wl == null) continue;                 // рябь только на воде
      for (let c = 0; c < 4; c++){
        R.cen[(i * 4 + c) * 3]     = x;
        R.cen[(i * 4 + c) * 3 + 1] = wl + 0.03;
        R.cen[(i * 4 + c) * 3 + 2] = z;
      }
      R.tt[i] = 0; R.life[i] = 0.45 + Math.random() * 0.35;
      R.age[i * 4] = R.age[i * 4 + 1] = R.age[i * 4 + 2] = R.age[i * 4 + 3] = 0;
      if (r < 6) sfxDrop(0.008 + 0.025 * pr);
    }

    D.acc += 320 * rate * dt;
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
    }
  }

  R.geo.attributes.aCenter.needsUpdate = true;
  R.geo.attributes.aAge.needsUpdate = true;
  D.geo.attributes.position.needsUpdate = true;
  D.geo.attributes.aAge.needsUpdate = true;
}

'''
    s = s[:old_start] + NEW_SPL + s[old_end:]

    # =====================================================================
    # 3. ЗЕРНО НА ЭКРАНЕ
    # =====================================================================
    rep('<div id="canvas-container"></div>',
        '<div id="canvas-container"></div>\n  <canvas id="grain"></canvas>', 'grain-el')

    rep('<div id="menu">',
    '''<style>
  /* v0.1.283: экранное зерно при дожде. Маленький canvas растягивается
     с image-rendering:pixelated и накладывается через overlay. */
  #grain{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;
         z-index:5;image-rendering:pixelated;mix-blend-mode:overlay;opacity:0;
         transition:opacity .35s linear}
</style>
  <div id="menu">''', 'grain-css')

    GRAIN_JS = r'''
// ---- v0.1.283: экранное зерно при дожде ----
let GRAIN = null;
function grainInit(){
  const cv = document.getElementById('grain');
  if (!cv) return;
  cv.width = 160; cv.height = 120;
  const ctx = cv.getContext('2d');
  GRAIN = { cv, ctx, img: ctx.createImageData(160, 120), t: 0 };
  updateGrain(0.5);
}
function updateGrain(dt){
  if (!GRAIN) return;
  const c = Settings.cur || {};
  const amt = (typeof c.grain === 'number' ? c.grain : 100) / 100;
  const p = WEATHER.precip;
  // зерно есть только в дождь и растёт с осадками
  const o = p < 0.02 ? 0 : Math.min(0.5, 0.20 * amt * (0.25 + 0.75 * Math.pow(p, 0.7)));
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
    rep("function buildStars(){", GRAIN_JS + "\nfunction buildStars(){", 'grain-js')

    # =====================================================================
    # 4. ЗВУК: громкости, равномощный кроссфейд, слои
    # =====================================================================
    a = s.index("function noiseBuf(){")
    b = s.index("\nfunction burst(o){", a)
    NEW_AUDIO = r'''function noiseBuf(){
  if (noiseB) return noiseB;
  const sr = AC.sampleRate, n = sr * 2;
  noiseB = AC.createBuffer(1, n, sr);
  const d = noiseB.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
  return noiseB;
}

function audioApplyVolumes(){
  if (!AC) return;
  if (MENU_TRACK && MENU_TRACK.master)
    MENU_TRACK.master.gain.value = MENU_TRACK.vol * vol('volMusic') * vol('volMaster');
}

// v0.1.283: петля без щелчка на склейке. Было: линейный кроссфейд 0.25 с, из-за
// него провал громкости посередине — слышно как ритмичную «рвань».
// Стало: равномощный (cos/sin) кроссфейд 0.5 с на длинной петле.
function loopBuf(kind, secs, seed){
  const sr = AC.sampleRate, N = Math.floor(sr * secs), X = Math.floor(sr * 0.5);
  const s = new Float32Array(N + X);
  let b = 0, p = 0, imp = 0, amp = 0, sd = (seed || 1) >>> 0;
  const rnd = () => { sd = (Math.imul(sd, 1664525) + 1013904223) >>> 0; return sd / 4294967296; };
  for (let i = 0; i < N + X; i++){
    const w = rnd() * 2 - 1;
    if (kind === 'brown'){ b = (b + 0.02 * w) / 1.02; s[i] = b; }
    else if (kind === 'water'){ p = 0.985 * p + 0.015 * w; s[i] = p * 3.0 + 0.12 * w; }
    else if (kind === 'drops'){
      if (imp <= 0){ imp = (0.006 + rnd() * 0.030) * sr; amp = 0.2 + rnd() * 0.8; }
      imp -= 1;
      s[i] = w * amp;
      amp *= 0.9994;
    }
    else s[i] = w;
  }
  const buf = AC.createBuffer(1, N, sr);
  const d = buf.getChannelData(0);
  for (let k = 0; k < N; k++){
    if (k < X){
      const t = k / X;
      d[k] = s[k] * Math.cos(t * Math.PI * 0.5) + s[N + k] * Math.sin(t * Math.PI * 0.5);
    } else d[k] = s[k];
  }
  let e = 0;
  for (let k = 0; k < N; k++) e += d[k] * d[k];
  const g = 0.2 / Math.sqrt(e / N + 1e-9);
  for (let k = 0; k < N; k++) d[k] *= g;
  return buf;
}

function ambientInit(){
  const g = (v) => { const x = AC.createGain(); x.gain.value = v; return x; };
  const filt = (type, f, q) => { const x = AC.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = q || 0.7; return x; };
  const src = (kind, secs, seed) => { const x = AC.createBufferSource(); x.buffer = loopBuf(kind, secs, seed); x.loop = true; x.start(); return x; };

  FOOT_BUS = g(1); FOOT_BUS.connect(AC.destination);

  // дождь: три слоя разной длины + отдельный слой капель.
  // Разные длины нужны, чтобы повторы не совпадали по фазе.
  const rainG = g(0);
  const LAY = [[11.3, 1, 900, 7000, 0.50], [17.9, 2, 1400, 5600, 0.36], [23.7, 3, 600, 9000, 0.30]];
  for (const [secs, seed, hp, lp, w] of LAY){
    const x = src('white', secs, seed), h = filt('highpass', hp), l = filt('lowpass', lp), gg = g(w);
    x.connect(h); h.connect(l); l.connect(gg); gg.connect(rainG);
  }
  {
    const x = src('drops', 13.7, 7), h = filt('highpass', 2500), gg = g(0.55);
    x.connect(h); h.connect(gg); gg.connect(rainG);
  }
  rainG.connect(AC.destination);

  // ветер: два слоя бурого шума
  const windG = g(0), windF = filt('lowpass', 400);
  for (const [secs, seed, w] of [[19.3, 11, 0.70], [27.1, 13, 0.40]]){
    const x = src('brown', secs, seed), gg = g(w);
    x.connect(gg); gg.connect(windF);
  }
  windF.connect(windG); windG.connect(AC.destination);

  // шелест листвы
  const rustG = g(0), rustF = filt('bandpass', 3200, 0.7);
  { const x = src('white', 15.1, 17); x.connect(rustF); rustF.connect(rustG); }
  rustG.connect(AC.destination);

  // озеро
  const lakeG = g(0), lakeF = filt('lowpass', 900), lakeDepth = g(0);
  { const x = src('water', 21.7, 19); x.connect(lakeF); lakeF.connect(lakeG); }
  const lfo = AC.createOscillator(); lfo.frequency.value = 0.12;
  lfo.connect(lakeDepth); lakeDepth.connect(lakeG.gain); lfo.start();
  lakeG.connect(AC.destination);

  // медленное «дыхание» дождя — иначе ровный шум звучит мёртво
  const mLFO = AC.createOscillator(); mLFO.frequency.value = 0.043;
  const mG = g(0.055); mLFO.connect(mG); mG.connect(rainG.gain); mLFO.start();

  AMB = { rain: { g: rainG }, wind: { g: windG, f: windF }, rustle: { g: rustG }, lake: { g: lakeG, depth: lakeDepth } };
}

function lakeProxNow(){
  let best = Water.at(player.x, player.z) != null ? 1 : 0;
  for (const [r, w] of [[5, 0.9], [12, 0.6], [25, 0.3]]){
    if (best >= w) continue;
    for (let a = 0; a < 12; a++){
      const ang = a * Math.PI / 6;
      if (Water.at(player.x + Math.cos(ang) * r, player.z + Math.sin(ang) * r) != null){ best = Math.max(best, w); break; }
    }
  }
  return best;
}

function audioUpdate(dt){
  if (!AC || !AMB) return;
  lakeT -= dt;
  if (lakeT <= 0){ lakeT = 0.25; LAKE_PROX = lakeProxNow(); }
  const pr = WEATHER.precip, wK = Math.min(1, WEATHER.windSpeed / 12), t = AC.currentTime;
  const M = vol('volMaster');
  AMB.rain.g.gain.setTargetAtTime(0.26 * Math.sqrt(pr) * vol('volRain') * M, t, 0.35);
  AMB.wind.g.gain.setTargetAtTime((0.03 + 0.2 * wK) * vol('volWind') * M, t, 0.35);
  AMB.wind.f.frequency.setTargetAtTime(300 + 700 * wK, t, 0.5);
  AMB.rustle.g.gain.setTargetAtTime(0.12 * wK * wK * vol('volRustle') * M, t, 0.35);
  const lk = LAKE_PROX * (0.12 + 0.45 * wK) * vol('volLake') * M;
  AMB.lake.g.gain.setTargetAtTime(lk * 0.7, t, 0.3);
  AMB.lake.depth.gain.setTargetAtTime(lk * 0.3, t, 0.3);
}
'''
    s = s[:a] + NEW_AUDIO + s[b:]

    # steps / splash / drop / jump / bite / growl с громкостями
    a = s.index("function playStep(run){")
    b = s.index("\nfunction sfxJump(){", a)
    NEW_STEP = r'''// v0.1.283: шаги переписаны. Было два фиксированных всплеска — каждый шаг
// звучал одинаково, отсюда «комично». Стало: пятка (низкий удар), подошва
// (короткий шорох), плюс разброс высоты ±10% и громкости ±15% на каждый шаг.
function playStep(run){
  if (!AC || player.inWater) return;
  const V = vol(run ? 'volStepRun' : 'volStepWalk') * vol('volMaster');
  if (V <= 0.01) return;
  const pv = 0.90 + Math.random() * 0.20;         // разброс высоты
  const gv = (0.85 + Math.random() * 0.30) * V;   // разброс громкости
  const k = run ? 1.35 : 1.0;
  const sh = run ? 0.70 : 1.0;                    // бег короче и резче

  if (!ROAD_GRID && world && world.city) ROAD_GRID = buildRoadGrid(world.city);
  const surf = (ROAD_GRID && distRoad(ROAD_GRID, player.x, player.z) < 4) ? 'road'
             : (LAKE_PROX >= 0.6 ? 'wet' : 'grass');

  if (surf === 'road'){
    burst({ dur: 0.06 * sh, f0: 150 * pv, f1: 78 * pv, type: 'lowpass', Q: 0.6, gain: 0.11 * gv * k, att: 0.003 });
    burst({ dur: 0.045 * sh, f0: 2400 * pv, f1: 1300 * pv, type: 'bandpass', Q: 1.5, gain: 0.085 * gv * k, att: 0.002, delay: 0.012 });
    burst({ dur: 0.10 * sh, f0: 1100 * pv, f1: 420 * pv, type: 'lowpass', Q: 0.7, gain: 0.05 * gv * k, att: 0.004, delay: 0.018 });
  } else if (surf === 'wet'){
    burst({ dur: 0.10 * sh, f0: 420 * pv, f1: 190 * pv, type: 'bandpass', Q: 1.6, gain: 0.075 * gv * k, att: 0.006 });
    burst({ dur: 0.18 * sh, f0: 900 * pv, f1: 260 * pv, type: 'lowpass', Q: 0.9, gain: 0.09 * gv * k, att: 0.008, delay: 0.008 });
    burst({ dur: 0.06 * sh, f0: 260 * pv, f1: 140 * pv, type: 'lowpass', Q: 0.6, gain: 0.07 * gv * k, att: 0.004, delay: 0.02 });
  } else {
    burst({ dur: 0.15 * sh, f0: 3000 * pv, f1: 1500 * pv, type: 'bandpass', Q: 0.6, gain: 0.055 * gv * k, att: 0.010 });
    burst({ dur: 0.12 * sh, f0: 160 * pv, f1: 70 * pv, type: 'lowpass', Q: 0.5, gain: 0.095 * gv * k, att: 0.004, delay: 0.006 });
    if (Math.random() < 0.35)
      burst({ dur: 0.07 * sh, f0: 2100 * pv, f1: 3400 * pv, type: 'bandpass', Q: 0.8, gain: 0.03 * gv * k, att: 0.006, delay: 0.02 });
  }
}

function sfxSplash(vol_){
  if (!AC) return;
  const now = AC.currentTime;
  if (now - lastSplash < 0.16) return;
  lastSplash = now;
  const V = vol('volSplash') * vol('volMaster');
  if (V <= 0.01) return;
  const v = Math.max(0.02, Math.min(0.3, vol_ || 0.1)) * V;
  burst({ dur: 0.24, f0: 2800, f1: 650, type: 'bandpass', Q: 0.9, gain: v * 1.2, att: 0.003 });
  burst({ dur: 0.18, f0: 240, f1: 110, type: 'lowpass', Q: 0.7, gain: v * 0.8, att: 0.004 });
  for (let k = 0; k < 3; k++){
    const o = AC.createOscillator(), gg = AC.createGain();
    const t = now + 0.03 + k * 0.035 + Math.random() * 0.01;
    o.type = 'sine';
    o.frequency.value = 1500 + Math.random() * 1800;
    gg.gain.setValueAtTime(0.0001, t);
    gg.gain.exponentialRampToValueAtTime(v * 0.22, t + 0.003);
    gg.gain.exponentialRampToValueAtTime(0.0001, t + 0.04);
    o.connect(gg); gg.connect(FOOT_BUS || AC.destination);
    o.start(t); o.stop(t + 0.05);
  }
}

function sfxDrop(vol_){
  if (!AC) return;
  const now = AC.currentTime;
  if (now - lastDrop < 0.05) return;
  lastDrop = now;
  const V = vol('volDrop') * vol('volMaster');
  if (V <= 0.01) return;
  burst({ dur: 0.03, f0: 3400, f1: 2100, type: 'bandpass', Q: 2, gain: Math.min(0.05, vol_) * V, att: 0.002 });
}
'''
    s = s[:a] + NEW_STEP + s[b:]

    # прыжок и укус — громкости
    rep("  g.gain.exponentialRampToValueAtTime(0.36, t + 0.012);",
        "  g.gain.exponentialRampToValueAtTime(0.36 * vol('volJump') * vol('volMaster'), t + 0.012);", 'jump-vol')
    rep("  g.gain.exponentialRampToValueAtTime(0.34, t + 0.02);",
        "  g.gain.exponentialRampToValueAtTime(0.34 * vol('volBite') * vol('volMaster'), t + 0.02);", 'bite-vol')
    rep("  growlBus.gain.setTargetAtTime(Math.max(0, Math.min(0.45, v)), AC.currentTime, 0.18);",
        "  growlBus.gain.setTargetAtTime(Math.max(0, Math.min(0.45, v)) * vol('volGrowl') * vol('volMaster'), AC.currentTime, 0.18);", 'growl-vol')

    # инициализация зерна
    rep("  RAIN = buildRain();\n  SPL = buildSplashes();", "  RAIN = buildRain();\n  SPL = buildSplashes();\n  grainInit();", 'grain-init')

    # вызов зерна в кадре
    rep("  updateSplashes(dt);\n  audioUpdate(dt);", "  updateSplashes(dt);\n  audioUpdate(dt);\n  updateGrain(dt);", 'grain-call')

    # =====================================================================
    # 5. НАСТРОЙКИ ЗВУКА: ползунки на каждый звук
    # =====================================================================
    VOL_KEYS = """volMaster,volMusic,volRain,volWind,volRustle,volLake,volStepWalk,volStepRun,volSplash,volDrop,volJump,volBite,volGrowl"""
    VOL_DEF = ", ".join(f"{k}: 100" for k in VOL_KEYS.split(","))

    EARLY = """// v0.1.283: громкости по звукам. ОБЪЯВЛЕНО ДО Settings: apply() вызывается
// раньше аудио-блока и обращается к этим значениям (иначе TDZ).
// 100 = как было до этой версии, диапазон 0..200.
const AUDIO_V = {};
function vol(k){
  const v = AUDIO_V[k];
  return (typeof v === 'number') ? v : 1;
}

const Settings = {"""
    rep("const Settings = {\n  DEFAULTS: {", EARLY + "\n  DEFAULTS: {", 'early-vol')

    rep("  DEFAULTS: { scale: 3, snap: true, dither: 50, levels: 31, far: 360, fov: 72, gamma: 1, bright: 1,",
        f"  DEFAULTS: {{ scale: 3, snap: true, dither: 50, levels: 31, far: 360, fov: 72, gamma: 1, bright: 1, grain: 100,\n              {VOL_DEF},", 'defaults')

    # применение громкостей в apply()
    rep("    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';",
    """    // v0.1.283: громкости по звукам
    for (const k of SOUND_VOL_KEYS) AUDIO_V[k] = (typeof c[k] === 'number' ? c[k] : 100) / 100;
    // apply() вызывается раньше, чем объявлен MENU_TRACK, поэтому громкость
    // музыки трогаем только когда аудио уже поднято
    try { audioApplyVolumes(); } catch(e){}
    if (GRAIN) updateGrain(0.5);
    const eg2 = $('v-grain'); if (eg2) eg2.textContent = (c.grain || 0) + '%';
    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';""", 'apply-vol')

    # список ключей + построение UI
    SOUND_UI = r'''
// v0.1.283: задел под отдельные громкости. 100% — как было до этой версии.
const SOUND_VOL_KEYS = ['volMaster','volMusic','volRain','volWind','volRustle','volLake',
                        'volStepWalk','volStepRun','volSplash','volDrop','volJump','volBite','volGrowl'];
const SOUND_VOL_UI = [
  ['volMaster',   'Общая громкость',        'всё сразу'],
  ['volMusic',    'Музыка меню',            'только меню'],
  ['volRain',     'Дождь',                  'шум дождя'],
  ['volWind',     'Ветер',                  'гул ветра'],
  ['volRustle',   'Шелест листвы',          'при сильном ветре'],
  ['volLake',     'Плеск озера',            'у воды'],
  ['volStepWalk', 'Шаги: ходьба',           'дорога, трава, мокрый берег'],
  ['volStepRun',  'Шаги: бег',              'Shift'],
  ['volSplash',   'Брызги (шаг по воде)',   'мелководье'],
  ['volDrop',     'Капли',                  'удары капель рядом'],
  ['volJump',     'Прыжок',                 ''],
  ['volBite',     'Укус',                   'смерть'],
  ['volGrowl',    'Рычание медведя',        '']
];

function dbOf(pct){
  const v = Math.max(1, pct) / 100;
  const d = 20 * Math.log10(v);
  return (d >= 0 ? '+' : '') + d.toFixed(1) + ' дБ';
}

function buildSoundUI(){
  const host = $('snd-rows');
  if (!host) return;
  host.innerHTML = '';
  for (const [key, title, note] of SOUND_VOL_UI){
    const row = document.createElement('div');
    row.className = 'row';
    row.innerHTML = '<label>' + title + (note ? ' <span style="opacity:.5">(' + note + ')</span>' : '') + '</label>' +
                    '<input type="range" min="0" max="200" step="5" id="s-' + key + '">' +
                    '<span class="val" id="v-' + key + '"></span>';
    host.appendChild(row);
    const inp = row.querySelector('input'), out = row.querySelector('.val');
    const upd = () => {
      const v = parseInt(inp.value, 10);
      out.textContent = v + '% (' + dbOf(v) + ')';
      if (Settings.cur) Settings.cur[key] = v;
      Settings.apply(); Settings.save();
    };
    inp.addEventListener('input', upd);
    inp._sync = () => {
      const c = Settings.cur || {};
      inp.value = (typeof c[key] === 'number') ? c[key] : 100;
      out.textContent = inp.value + '% (' + dbOf(parseInt(inp.value, 10)) + ')';
    };
    inp._sync();
  }
  // кнопки прослушивания одиночных звуков
  const bar = document.createElement('div');
  bar.className = 'presets';
  bar.innerHTML = '<button class="btn" data-snd="step">ШАГ</button>' +
                  '<button class="btn" data-snd="splash">БРЫЗГИ</button>' +
                  '<button class="btn" data-snd="jump">ПРЫЖОК</button>' +
                  '<button class="btn" data-snd="bite">УКУС</button>';
  host.appendChild(bar);
  bar.querySelectorAll('[data-snd]').forEach(b => b.addEventListener('click', e => {
    e.stopPropagation();
    if (!AC){ audioInit(); }
    if (!AC) return;
    const k = b.dataset.snd;
    if (k === 'step') playStep(false);
    if (k === 'splash') sfxSplash(0.12);
    if (k === 'jump') sfxJump();
    if (k === 'bite') sfxBite();
  }));
}

function syncSoundUI(){
  for (const [key] of SOUND_VOL_UI){
    const el = $('s-' + key);
    if (el && el._sync) el._sync();
  }
}
'''
    rep("function openSettings(){",
        SOUND_UI + "\nfunction openSettings(){", 'sound-ui')

    rep("function openSettings(){ panelShow('pn-set'); Settings.syncUI(); }",
        "function openSettings(){ panelShow('pn-set'); Settings.syncUI(); buildSoundUI(); syncSoundUI(); }", 'open-settings')

    # HTML: вкладка и панель
    rep('<div class="tab" data-tab="game">ИГРА</div>',
        '<div class="tab" data-tab="game">ИГРА</div>\n        <div class="tab" data-tab="snd">ЗВУК</div>', 'tab')

    rep('      <button class="btn back" id="btn-back-set">НАЗАД</button>',
    '''      <div class="pane" id="pane-snd">
        <p class="note">Громкость каждого звука отдельно. 100% — исходный уровень,
          200% — вдвое громче, 0 — выключено. В скобках реальная прибавка в дБ.</p>
        <div class="sec">ГРОМКОСТЬ ЗВУКОВ</div>
        <div id="snd-rows"></div>
      </div>

      <button class="btn back" id="btn-back-set">НАЗАД</button>''', 'pane')

    # зерно в графике
    rep("      </div><!-- /pane-gfx -->",
    '''        <div class="row"><label>Зерно на экране (дождь)</label>
          <input type="range" id="s-grain" min="0" max="200" step="10"><span class="val" id="v-grain"></span></div>
      </div><!-- /pane-gfx -->''', 'grain-row')

    rep("  bind('s-dither', 'dither', v => parseInt(v, 10));",
        "  bind('s-dither', 'dither', v => parseInt(v, 10));\n  bind('s-grain',  'grain',  v => parseInt(v, 10));", 'bind-grain')

    rep("    set('s-gamma', c.gamma); set('s-bright', c.bright);",
        "    set('s-gamma', c.gamma); set('s-bright', c.bright);\n    set('s-grain', typeof c.grain === 'number' ? c.grain : 100);\n    syncSoundUI();", 'sync-grain')

    # версия
    rep("const VERSION = 'v0.1.282';", "const VERSION = 'v0.1.283';", 'ver')
    rep("<title>PS1 City Walker — v0.1.282</title>", "<title>PS1 City Walker — v0.1.283</title>", 'title')
    rep("<h3>PS1 City Explorer — v0.1.282</h3>", "<h3>PS1 City Explorer — v0.1.283</h3>", 'h3')
