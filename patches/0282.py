"""v0.1.281 -> v0.1.282: дождь (mulberry32, высота 80 м, спавн от камеры−50, скорость от осадков), брызги пулом, процедурные звуки (дождь, ветер, шелест, озеро, шаги, брызги)

Перенесено из legacy/tools/make282.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 281
TO = 282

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

    # ===================== ДОЖДЬ: генератор, высота, скорость =====================
    rep("""  const N = 18000, BOX = 110, H = 35;
  const seed = 77771;
  let sd = seed;
  const rnd = () => (sd = (sd * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;""",
    """  const N = 36000, BOX = 110, H = 80;
  let rs = 77771;
  const rnd = () => {
    rs |= 0; rs = rs + 0x6D2B79F5 | 0;
    let t = Math.imul(rs ^ rs >>> 15, 1 | rs);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };""", 'rng')

    rep("    const bx = (Math.pow(rnd(), 1.7) * 2 - 1) * 0.5 * BOX;", "    const bx = (rnd() * 2 - 1) * 0.5 * BOX;", 'bx')
    rep("    const bz = (Math.pow(rnd(), 1.7) * 2 - 1) * 0.5 * BOX;", "    const bz = (rnd() * 2 - 1) * 0.5 * BOX;", 'bz')

    rep("""      uH:     { value: H },""",
    """      uH:     { value: H },
      uPhase: { value: 0 },
      uLen:   { value: 0.25 },""", 'uniforms')

    rep("uniform float uTime, uBox, uH, uAmt, uPxRad;", "uniform float uTime, uBox, uH, uAmt, uPxRad, uPhase, uLen;", 'uni-decl')
    rep("mod(aBase.y - uTime * 30.0, uH)", "mod(aBase.y - uPhase, uH)", 'fall')
    rep("float wy = uCam.y - 2.0 + fall;", "float wy = uCam.y - 50.0 + fall;", 'wy')
    rep("float lMet = 0.55;", "float lMet = uLen;", 'lmet')

    rep("    rm.uTime.value += dt;",
    """    rm.uTime.value += dt;
    const fallV = 4.5 + 4.0 * WEATHER.precip;
    rm.uPhase.value += fallV * dt;
    rm.uLen.value = 0.1 + 0.02 * fallV;""", 'rain-anim')

    # ===================== БРЫЗГИ ОТ КАПЕЛЬ =====================
    SPLASH_BLOCK = r'''const SPL_N = 420;
let SPL = null, AMB = null, FOOT_BUS = null, LAKE_PROX = 0, lakeT = 0, lastDrop = 0, noiseB = null;

function buildSplashes(){
  const n = SPL_N;
  const pos = new Float32Array(n * 3), age = new Float32Array(n).fill(1);
  const seed = new Float32Array(n), tt = new Float32Array(n), life = new Float32Array(n).fill(1);
  for (let i = 0; i < n; i++) seed[i] = Math.random();
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('aAge', new THREE.BufferAttribute(age, 1));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
  const mat = new THREE.ShaderMaterial({
    uniforms: { uFocal: { value: 1 } },
    transparent: true, depthWrite: false, depthTest: true, fog: false,
    vertexShader: `
      attribute float aAge; attribute float aSeed;
      uniform float uFocal;
      varying float vA; varying float vAge;
      void main(){
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vAge = aAge;
        if (aAge >= 1.0){ gl_PointSize = 0.0; gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
        float w = (0.28 + 0.22 * aSeed) * (0.5 + 0.9 * aAge);
        gl_PointSize = w * uFocal / max(-mv.z, 0.1);
        gl_Position = projectionMatrix * mv;
        vA = 1.0 - aAge;
      }`,
    fragmentShader: `
      varying float vA; varying float vAge;
      void main(){
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float r = 0.45 + 0.5 * vAge;
        float ring = smoothstep(0.22, 0.0, abs(d - r));
        float core = (1.0 - smoothstep(0.0, 0.5, d)) * (1.0 - vAge) * 0.35;
        float a = (ring * 0.85 + core) * vA;
        if (a < 0.02) discard;
        gl_FragColor = vec4(vec3(0.86, 0.91, 0.95), a);
      }`
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 7;
  scene.add(pts);
  return { mat, geo, n, pos, age, tt, life, next: 0, acc: 0 };
}

function updateSplashes(dt){
  if (!SPL) return;
  const S = SPL, pr = WEATHER.precip;
  const hpx = Math.max(1, renderer.domElement.height);
  S.mat.uniforms.uFocal.value = hpx / (2 * Math.tan(CFG.fov * Math.PI / 360));
  for (let i = 0; i < S.n; i++){
    if (S.age[i] < 1){ S.tt[i] += dt; S.age[i] = Math.min(1, S.tt[i] / S.life[i]); }
  }
  if (pr > 0.02 && world){
    S.acc += 420 * Math.pow(pr, 1.2) * dt;
    while (S.acc >= 1){
      S.acc -= 1;
      const i = S.next; S.next = (S.next + 1) % S.n;
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * 14;
      const x = player.x + Math.cos(a) * r, z = player.z + Math.sin(a) * r;
      const wl = Water.at(x, z);
      S.pos[i * 3] = x;
      S.pos[i * 3 + 1] = (wl != null ? wl : TER.get(x, z)) + 0.03;
      S.pos[i * 3 + 2] = z;
      S.tt[i] = 0; S.life[i] = 0.3 + Math.random() * 0.2; S.age[i] = 0;
      if (r < 6) sfxDrop(0.01 + 0.03 * pr);
    }
  }
  S.geo.attributes.position.needsUpdate = true;
  S.geo.attributes.aAge.needsUpdate = true;
}

'''
    rep("function buildStars(){", SPLASH_BLOCK + "function buildStars(){", 'splash-block')
    rep("  RAIN = buildRain();", "  RAIN = buildRain();\n  SPL = buildSplashes();", 'splash-init')

    # ===================== ЗВУК: процедурный, без файлов =====================
    AUDIO_BLOCK = r'''function noiseBuf(){
  if (noiseB) return noiseB;
  const sr = AC.sampleRate, n = sr * 2;
  noiseB = AC.createBuffer(1, n, sr);
  const d = noiseB.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
  return noiseB;
}

function loopBuf(kind, secs){
  const sr = AC.sampleRate, N = (sr * secs) | 0, X = (sr * 0.25) | 0;
  const s = new Float32Array(N + X);
  let b = 0, p = 0;
  for (let i = 0; i < N + X; i++){
    const w = Math.random() * 2 - 1;
    if (kind === 'brown'){ b = (b + 0.02 * w) / 1.02; s[i] = b; }
    else if (kind === 'water'){ p = 0.97 * p + 0.03 * w; s[i] = p + 0.15 * w; }
    else s[i] = w;
  }
  const buf = AC.createBuffer(1, N, sr);
  const d = buf.getChannelData(0);
  for (let k = 0; k < N; k++){
    if (k < X){ const t = k / X; d[k] = s[k] * t + s[N + k] * (1 - t); }
    else d[k] = s[k];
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
  const mk = (kind, secs) => { const s = AC.createBufferSource(); s.buffer = loopBuf(kind, secs); s.loop = true; s.start(); return s; };

  FOOT_BUS = g(1); FOOT_BUS.connect(AC.destination);

  const rainS = mk('white', 4), rainHP = filt('highpass', 700), rainLP = filt('lowpass', 6500), rainG = g(0);
  rainS.connect(rainHP); rainHP.connect(rainLP); rainLP.connect(rainG); rainG.connect(AC.destination);

  const windS = mk('brown', 6), windF = filt('lowpass', 400), windG = g(0);
  windS.connect(windF); windF.connect(windG); windG.connect(AC.destination);

  const rustS = mk('white', 3), rustF = filt('bandpass', 3200, 0.7), rustG = g(0);
  rustS.connect(rustF); rustF.connect(rustG); rustG.connect(AC.destination);

  const lakeS = mk('water', 6), lakeF = filt('lowpass', 900), lakeG = g(0), lakeDepth = g(0);
  const lfo = AC.createOscillator(); lfo.frequency.value = 0.12;
  lfo.connect(lakeDepth); lakeDepth.connect(lakeG.gain); lfo.start();
  lakeS.connect(lakeF); lakeF.connect(lakeG); lakeG.connect(AC.destination);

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
  AMB.rain.g.gain.setTargetAtTime(0.26 * Math.sqrt(pr), t, 0.35);
  AMB.wind.g.gain.setTargetAtTime(0.03 + 0.2 * wK, t, 0.35);
  AMB.wind.f.frequency.setTargetAtTime(300 + 700 * wK, t, 0.5);
  AMB.rustle.g.gain.setTargetAtTime(0.12 * wK * wK, t, 0.35);
  const lk = LAKE_PROX * (0.12 + 0.45 * wK);
  AMB.lake.g.gain.setTargetAtTime(lk * 0.7, t, 0.3);
  AMB.lake.depth.gain.setTargetAtTime(lk * 0.3, t, 0.3);
}

function burst(o){
  if (!AC) return;
  const t = AC.currentTime + (o.delay || 0), d = o.dur;
  const s = AC.createBufferSource();
  s.buffer = noiseBuf();
  const f = AC.createBiquadFilter();
  f.type = o.type;
  f.frequency.setValueAtTime(o.f0, t);
  if (o.f1) f.frequency.exponentialRampToValueAtTime(o.f1, t + d);
  f.Q.value = o.Q || 0.7;
  const g = AC.createGain();
  const peak = Math.max(0.0002, o.gain);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(peak, t + (o.att || 0.004));
  g.gain.exponentialRampToValueAtTime(0.0001, t + d);
  s.connect(f); f.connect(g); g.connect(FOOT_BUS || AC.destination);
  s.start(t, Math.random() * 1.5, d + 0.02);
  s.stop(t + d + 0.02);
}

function playStep(run){
  if (!AC || player.inWater) return;
  const k = run ? 1.4 : 1.0;
  if (!ROAD_GRID && world && world.city) ROAD_GRID = buildRoadGrid(world.city);
  if (ROAD_GRID && distRoad(ROAD_GRID, player.x, player.z) < 4){
    burst({ dur: 0.05, f0: 2600, f1: 1400, type: 'bandpass', Q: 1.4, gain: 0.10 * k, att: 0.002 });
    burst({ dur: 0.09, f0: 1200, f1: 500, type: 'lowpass', Q: 0.7, gain: 0.05 * k, att: 0.003 });
  } else if (LAKE_PROX >= 0.6){
    burst({ dur: 0.16, f0: 800, f1: 300, type: 'lowpass', Q: 0.8, gain: 0.10 * k, att: 0.01 });
  } else {
    burst({ dur: 0.13, f0: 700, f1: 350, type: 'bandpass', Q: 0.6, gain: 0.08 * k, att: 0.008 });
    burst({ dur: 0.12, f0: 110, f1: 55, type: 'lowpass', Q: 0.5, gain: 0.10 * k, att: 0.005 });
  }
}

function sfxSplash(vol){
  if (!AC) return;
  const now = AC.currentTime;
  if (now - lastSplash < 0.16) return;
  lastSplash = now;
  const v = Math.max(0.02, Math.min(0.3, vol || 0.1));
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

function sfxDrop(vol){
  if (!AC) return;
  const now = AC.currentTime;
  if (now - lastDrop < 0.05) return;
  lastDrop = now;
  burst({ dur: 0.03, f0: 3400, f1: 2100, type: 'bandpass', Q: 2, gain: Math.min(0.05, vol), att: 0.002 });
}
'''
    a = s.index("function sfxSplash(vol){")
    b = s.index("\nfunction sfxJump(){", a)
    s = s[:a] + AUDIO_BLOCK + s[b:]

    rep("  o1.start(); o2.start(); lfo.start();\n}", "  o1.start(); o2.start(); lfo.start();\n  ambientInit();\n}", 'audio-init')

    # ===================== ВЫЗОВЫ В КАДРЕ =====================
    rep("    if (player.onGround) bobT += spd * dt * 1.5;",
    """    if (player.onGround){
      const prevB = bobT;
      bobT += spd * dt * 1.5;
      if (spd > 0.5 && Math.floor(bobT / Math.PI) !== Math.floor(prevB / Math.PI)) playStep((K.ShiftLeft || K.ShiftRight) && spd > 7.5);
    }""", 'steps')

    rep("  sky.position.copy(camera.position);", "  updateSplashes(dt);\n  audioUpdate(dt);\n  sky.position.copy(camera.position);", 'frame-calls')

    # ===================== ВЕРСИЯ =====================
    rep("const VERSION = 'v0.1.281';", "const VERSION = 'v0.1.282';", 'ver')
    rep("<title>PS1 City Walker — v0.1.281</title>", "<title>PS1 City Walker — v0.1.282</title>", 'title')
    rep("<h3>PS1 City Explorer — v0.1.281</h3>", "<h3>PS1 City Explorer — v0.1.282</h3>", 'h3')
