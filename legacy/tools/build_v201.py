#!/usr/bin/env python3
"""Собирает city_v0.1.201.html из city_v6.html (движок дословно) + новые данные."""
import json, os, base64, re

SRC='/tmp/cw2/1.0/city_v6.html'
OUT='/home/user/build/city_v0.1.201.html'
html=open(SRC,encoding='utf-8').read()
CITY=open('/tmp/CITY.json',encoding='utf-8').read()
SP=json.load(open('/tmp/spawns.json',encoding='utf-8'))

# ---------- 1. заменить const CITY ----------
i=html.index('const CITY = {')
j=html.index('};\n', i)+3
html = html[:i] + 'const CITY = ' + CITY + ';\n' + html[j:]

# ---------- 2. decodeCity: добавить w ----------
old_dec = """    f: C.f.map(e => ({ kind: e[0], P: dec(e[1]) })),
    t: C.t.map(e => ({ P: dec(e) }))"""
new_dec = """    f: C.f.map(e => ({ kind: e[0], P: dec(e[1]) })),
    t: C.t.map(e => ({ P: dec(e) })),
    w: (C.w || []).map(P => dec(P))"""
assert old_dec in html
html = html.replace(old_dec, new_dec)

# ---------- 3. текстура озера ----------
lake_tex = """
// ---- озеро: вода в том же PS1-стиле, что и остальные поверхности ----
function makeLake(){
  const c = wrapCanvas(64, 64), rng = mulberry32(777);
  const B = [46, 78, 96];
  c.R(0, 0, 64, 64, L(B, 0));
  // горизонтальные полосы ряби со сдвигом фазы
  for (let y = 0; y < 64; y += 3){
    const ph = Math.sin(y * 0.21) * 5;
    for (let x = 0; x < 64; x += 8){
      const k = Math.sin((x + ph) * 0.16 + y * 0.4) * 9 + Math.sin(y * 0.13) * 4;
      c.R(x, y, 8, 2, L(B, k + (rng() - 0.5) * 7));
    }
  }
  // редкие пиксельные блики
  for (let i = 0; i < 120; i++){
    const x = (rng() * 64) | 0, y = (rng() * 64) | 0;
    c.R(x, y, 1 + ((rng() * 4) | 0), 1, L(B, 26 + rng() * 24));
  }
  // тёмные провалы глубины
  for (let i = 0; i < 26; i++) c.R(rng() * 64, rng() * 64, 3 + rng() * 10, 1, L(B, -12));
  grain(c, 10, rng);
  return makeTex(c.cv);
}
"""
anchor = "// ---- окна ----"
assert anchor in html
html = html.replace(anchor, lake_tex + "\n" + anchor, 1)

# ---------- 4. текстура в инициализации ----------
old_tex = "pitch: makePitch(), rubber: makeRubber(), gravel: makeGravel(), fence0: makeFence(0), fence1: makeFence(1)"
new_tex = "pitch: makePitch(), rubber: makeRubber(), gravel: makeGravel(), fence0: makeFence(0), fence1: makeFence(1),\n    lake: makeLake()"
assert old_tex in html
html = html.replace(old_tex, new_tex)

# ---------- 5. меш воды в buildCity ----------
old_msh = "  buildStatue();\n  buildTaiga();"
new_msh = """  // ---- озеро ----
  const wg = newG();
  if (world.water){
    world.water.forEach(P => {
      const tri = triangulate(P);
      for (let q = 0; q < tri.length; q++){
        const k = tri[q], x = P[k*2], z = P[k*2+1];
        wg.p.push(x, 0.010, z); wg.n.push(0, 1, 0); wg.uv.push(x / 9, z / 9);
      }
    });
  }
  meshFrom(wg, makeMat(T.lake, 2, true));

  buildStatue();
  buildTaiga();"""
assert old_msh in html
html = html.replace(old_msh, new_msh)

# ---------- 6. world.water в buildWorld ----------
old_w = "  const world = { segs, nSeg: nAll, nBuildSeg: nSeg, facades, roofs, green, walks, groups, areas, fences, roofT, roofGrid, places, city,"
new_w = "  const world = { water: city.w || [], segs, nSeg: nAll, nBuildSeg: nSeg, facades, roofs, green, walks, groups, areas, fences, roofT, roofGrid, places, city,"
assert old_w in html
html = html.replace(old_w, new_w)

# ---------- 7. звук всплеска ----------
splash = """
// ---- всплеск: шумовой бурст через полосовой фильтр ----
let lastSplash = 0;
function sfxSplash(vol){
  if (!AC) return;
  const now = AC.currentTime;
  if (now - lastSplash < 0.16) return;
  lastSplash = now;
  const dur = 0.26, sr = AC.sampleRate, n = (sr * dur) | 0;
  const buf = AC.createBuffer(1, n, sr);
  const d = buf.getChannelData(0);
  for (let i = 0; i < n; i++){
    const t = i / n;
    d[i] = (Math.random() * 2 - 1) * Math.pow(1 - t, 2.1);
  }
  const src = AC.createBufferSource(); src.buffer = buf;
  const bp = AC.createBiquadFilter(); bp.type = 'bandpass';
  bp.frequency.setValueAtTime(1500, now);
  bp.frequency.exponentialRampToValueAtTime(420, now + dur);
  bp.Q.value = 0.85;
  const g = AC.createGain();
  const v = Math.max(0.02, Math.min(0.22, vol || 0.1));
  g.gain.value = v;
  src.connect(bp); bp.connect(g); g.connect(AC.destination);
  src.start(now); src.stop(now + dur);
}
"""
anchor2 = "function sfxJump(){"
assert anchor2 in html
html = html.replace(anchor2, splash + "\n" + anchor2, 1)

# ---------- 8. мелководье: заходим на 1 м, дальше отталкивает ----------
wade = """
// ---- мелководье: пускаем на WADE_DEPTH метров внутрь, дальше мягко отталкиваем ----
const WADE_DEPTH = 1.0;
function nearestOnEdge(P, x, z){
  let best = null;
  const n = P.length / 2;
  for (let i = 0, j = n - 1; i < n; j = i++){
    const ax = P[j*2], az = P[j*2+1], bx = P[i*2], bz = P[i*2+1];
    const dx = bx - ax, dz = bz - az, l2 = dx*dx + dz*dz;
    let t = l2 > 0 ? ((x - ax) * dx + (z - az) * dz) / l2 : 0;
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    const qx = ax + dx * t, qz = az + dz * t;
    const d = Math.hypot(x - qx, z - qz);
    if (!best || d < best.d) best = { d, qx, qz };
  }
  return best;
}
function waterState(x, z){
  const W = world && world.water;
  if (!W || !W.length) return null;
  for (const P of W){
    if (!pip(P, x, z)) continue;
    const e = nearestOnEdge(P, x, z);
    return { depth: e.d, qx: e.qx, qz: e.qz };
  }
  return null;
}
function wadeStep(p){
  const w = waterState(p.x, p.z);
  if (!w) { p.inWater = false; return; }
  p.inWater = true;
  p.waterDepth = w.depth;
  if (w.depth > WADE_DEPTH){
    // отталкиваем назад к кромке, оставляя ровно WADE_DEPTH
    const dx = p.x - w.qx, dz = p.z - w.qz;
    const len = Math.hypot(dx, dz) || 1;
    const k = (w.depth - WADE_DEPTH);
    p.x -= dx / len * k;
    p.z -= dz / len * k;
    p.vx *= 0.35; p.vz *= 0.35;
    p.waterDepth = WADE_DEPTH;
  }
}
"""
anchor3 = "function physics(h, act){"
assert anchor3 in html
html = html.replace(anchor3, wade + "\n" + anchor3, 1)

# вызов wadeStep в физике после collide/statue
old_col = """  collide(world, p, CFG.radius);
  statueCollide(p, CFG.radius);"""
new_col = """  collide(world, p, CFG.radius);
  statueCollide(p, CFG.radius);
  wadeStep(p);"""
assert old_col in html
html = html.replace(old_col, new_col)

# ---------- 9. звук шагов по воде в анимации ----------
old_bob = """    const spd = Math.hypot(player.vx, player.vz);
    if (player.onGround) bobT += spd * dt * 1.5;"""
new_bob = """    const spd = Math.hypot(player.vx, player.vz);
    if (player.onGround) bobT += spd * dt * 1.5;
    // всплеск при ходьбе по мелководью
    if (player.inWater && spd > 0.6 && player.onGround){
      splashT += dt * Math.min(2.6, spd / 2.2);
      if (splashT > 0.42){ splashT = 0; sfxSplash(0.045 + Math.min(0.09, spd * 0.012)); }
    } else splashT = 0;"""
assert old_bob in html
html = html.replace(old_bob, new_bob)

# переменная splashT
import re as _re
html = _re.sub(r"let locked = false, prevTime = [^;]*;",
               "let locked = false, prevTime = performance.now(), bobT = 0, lastPlace = 0, splashT = 0;", html, count=1)

# ---------- 10. меню спавна ----------
menu_html = """
  <div id="menu">
    <h1>ЖЕЛЕЗНОГОРСК</h1>
    <p class="sub">PS1 City Walker</p>
    <div class="pick" data-spawn="old">
      <span class="t">Старый город</span>
      <span class="d">улица Ленина</span>
    </div>
    <div class="pick" data-spawn="len">
      <span class="t">Ленинградский</span>
      <span class="d">улица 60 лет ВЛКСМ</span>
    </div>
    <p class="hint">Esc — сменить локацию</p>
  </div>
  <div id="warn">Осторожно, по городу бродят медведи</div>
"""
html = html.replace('  <div id="place"></div>', menu_html + '  <div id="place"></div>')

menu_css = """
  #menu {
    position:absolute; inset:0; z-index:40; display:none; flex-direction:column;
    align-items:center; justify-content:center; background:rgba(4,10,14,.93);
    color:#0ff; font-family:monospace; user-select:none;
  }
  #menu.on { display:flex; }
  #menu h1 { font-size:34px; letter-spacing:7px; margin:0 0 4px; color:#0ff; text-shadow:0 0 22px rgba(0,255,255,.45); }
  #menu .sub { margin:0 0 34px; font-size:12px; letter-spacing:3px; color:#3a8a92; }
  #menu .pick {
    width:330px; padding:14px 20px; margin:7px 0; border:1px solid #0a5f66;
    background:rgba(0,40,46,.5); cursor:pointer; transition:background .12s, border-color .12s;
  }
  #menu .pick:hover { background:rgba(0,110,120,.55); border-color:#0ff; }
  #menu .pick .t { display:block; font-size:17px; letter-spacing:2px; }
  #menu .pick .d { display:block; font-size:12px; color:#4e9aa2; margin-top:3px; }
  #menu .hint { margin-top:28px; font-size:11px; color:#2e6f76; letter-spacing:1px; }
  #warn {
    position:absolute; left:50%; top:56px; transform:translateX(-50%); z-index:12;
    color:#ff6b4a; background:rgba(0,0,0,.82); border:1px solid #8a2a18;
    padding:10px 20px; font-size:14px; letter-spacing:1px; display:none;
    text-shadow:0 0 14px rgba(255,80,40,.5); pointer-events:none;
  }
"""
html = html.replace("  @keyframes deathin", menu_css + "  @keyframes deathin")

menu_js = """
// ---- меню выбора локации ----
const SPAWNS = {
  old: { x: %(ox)s, z: %(oz)s, yaw: %(oyaw)s, label: 'улица Ленина' },
  len: { x: %(lx)s, z: %(lz)s, yaw: %(lyaw)s, label: 'улица 60 лет ВЛКСМ' }
};
let currentSpawn = 'old';
let gameStarted = false;

function showMenu(){
  $('menu').classList.add('on');
  $('place').style.display = 'none';
  if (document.pointerLockElement) document.exitPointerLock();
}
function hideMenu(){ $('menu').classList.remove('on'); }

function startAt(key){
  const s = SPAWNS[key];
  if (!s) return;
  currentSpawn = key;
  world.spawn = { x: s.x, z: s.z, yaw: s.yaw };
  respawn();
  hideMenu();
  audioInit();
  if (AC && AC.state === 'suspended') AC.resume();
  const dom = renderer.domElement;
  if (!locked) dom.requestPointerLock();
  if (!gameStarted){
    gameStarted = true;
    setTimeout(() => {
      const w = $('warn');
      w.style.display = 'block';
      setTimeout(() => { w.style.display = 'none'; }, 4200);
    }, 2400);
  }
}
document.querySelectorAll('#menu .pick').forEach(el => {
  el.addEventListener('click', e => { e.stopPropagation(); startAt(el.dataset.spawn); });
});
""" % {'ox':SP['old']['x'], 'oz':SP['old']['z'], 'oyaw':SP['old']['yaw'],
       'lx':SP['len']['x'], 'lz':SP['len']['z'], 'lyaw':SP['len']['yaw']}

anchor4 = "function respawn(){"
assert anchor4 in html
html = html.replace(anchor4, menu_js + "\n" + anchor4, 1)

# respawn: не затирать выбранный спавн (уже через world.spawn)
# Esc -> меню
old_pl = """  document.addEventListener('pointerlockchange', () => {
    locked = document.pointerLockElement === dom;
    $('instructions').style.display = (locked || dead) ? 'none' : 'block';
  });"""
new_pl = """  document.addEventListener('pointerlockchange', () => {
    locked = document.pointerLockElement === dom;
    if (!locked && gameStarted && !dead) showMenu();
    $('instructions').style.display = (locked || dead) ? 'none' : 'block';
  });"""
assert old_pl in html
html = html.replace(old_pl, new_pl)

# клик по канвасу при открытом меню не должен лочиться
old_click = """  dom.addEventListener('click', () => {
    audioInit(); if (AC && AC.state === 'suspended') AC.resume();
    if (world && !locked) dom.requestPointerLock();
  });"""
new_click = """  dom.addEventListener('click', () => {
    if ($('menu').classList.contains('on')) return;
    audioInit(); if (AC && AC.state === 'suspended') AC.resume();
    if (world && !locked && gameStarted) dom.requestPointerLock();
  });"""
assert old_click in html
html = html.replace(old_click, new_click)

# boot: после сборки показать меню вместо respawn
old_boot = """  respawn();
  $('status').textContent = 'Готово. Кликните по экрану.';
  $('loadbox').style.display = 'none';"""
new_boot = """  respawn();
  $('status').textContent = 'Готово.';
  $('loadbox').style.display = 'none';
  showMenu();"""
assert old_boot in html
html = html.replace(old_boot, new_boot)

# instructions спрятать до старта
html = html.replace("    <p>R — вернуться на старт | Esc — отпустить мышь</p>",
                    "    <p>R — вернуться на старт | Esc — сменить локацию</p>")

# ---------- 11. вшить k26.glb ----------
glb64 = base64.b64encode(open('/tmp/cw2/1.0/k26.glb','rb').read()).decode()
old_url = "  modelUrl:    'k26.glb',"
assert old_url in html
html = html.replace(old_url, "  modelUrl:    'data:model/gltf-binary;base64," + glb64 + "',")

# заголовок и комментарий
html = html.replace('<title>PS1 City Walker — v5</title>', '<title>PS1 City Walker — v0.1.201</title>')
html = html.replace('<h3>PS1 City Explorer — v5</h3>', '<h3>PS1 City Explorer — v0.1.201</h3>')
html = html.replace("""Данные города из OSM (full_map_export.json): здания по типам, дороги, площадки, заборы, рельсы, названия.
   Координаты — дециметры в системе модели k26.glb. */""",
"""Данные города из OSM (map/map.osm, bbox 56.2195–56.2718 N, 93.4622–93.5721 E):
   2190 зданий, 3042 дороги, 291 площадка, 222 забора, 14 рельсов, 3 полигона воды, 343 названия.
   Координаты — дециметры Web Mercator от центра bbox. */""")

os.makedirs('/home/user/build',exist_ok=True)
open(OUT,'w',encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6,2),'MB')
