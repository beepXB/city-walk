#!/usr/bin/env python3
"""v0.1.208: сетка 10 м, база дома по МАКСИМУМУ + цоколь вниз, log depth,
юбка дорог, медведи на рельеф, HUD на F9."""
import json, os, re

SRC = '/home/user/build/city_v0.1.207.html'
OUT = '/home/user/build/city_v0.1.208.html'
html = open(SRC, encoding='utf-8').read()

CITY    = open('/home/user/CITY.json', encoding='utf-8').read()
TERRAIN = open('/home/user/TERRAIN.json', encoding='utf-8').read()
FOREST  = open('/home/user/FOREST.json', encoding='utf-8').read()
SP      = json.load(open('/home/user/spawns.json', encoding='utf-8'))
STATUE  = json.load(open('/home/user/statue.json', encoding='utf-8'))

NL = chr(10)
i = html.index('const CITY = {')
jf = html.index('const FOREST = {', i)
j = html.index('};' + NL, jf) + 3
html = html[:i] + ('const CITY = ' + CITY + ';' + NL +
                   'const TERRAIN = ' + TERRAIN + ';' + NL +
                   'const FOREST = ' + FOREST + ';' + NL) + html[j:]

# ============ 1. LOG DEPTH + near 0.3 ============
html = html.replace(
  "camera = new THREE.PerspectiveCamera(CFG.fov, window.innerWidth / window.innerHeight, 0.2, CFG.fogFar + 60);",
  "camera = new THREE.PerspectiveCamera(CFG.fov, window.innerWidth / window.innerHeight, 0.3, CFG.fogFar + 200);", 1)

html = html.replace(
  "renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });",
  "renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', logarithmicDepthBuffer: true });", 1)

# ============ 2. БАЗА ДОМА ПО МАКСИМУМУ ============
old = """    // база дома = минимум по всем углам, чтобы весь дом стоял на одной отметке
    let bmin = 1e9, bmax = -1e9;
    for (let k = 0; k < n; k++){
      const v = TER.get(b.P[k*2], b.P[k*2+1]);
      if (v < bmin) bmin = v;
      if (v > bmax) bmax = v;
    }
    const baseY = bmin - 0.25;
    b.baseY = baseY; b.topY = baseY + H;"""
new = """    // БАЗА = МАКСИМУМ по углам и серединам рёбер: дом никогда не вкапывается,
    // а разрыв с подгорной стороны закрывает цоколь (юбка вниз).
    let bmax = -1e9, bmin = 1e9;
    for (let k = 0; k < n; k++){
      const k2 = (k + 1) % n;
      const pv = [TER.get(b.P[k*2], b.P[k*2+1]),
                  TER.get((b.P[k*2] + b.P[k2*2]) / 2, (b.P[k*2+1] + b.P[k2*2+1]) / 2)];
      for (const v of pv){
        if (v > bmax) bmax = v;
        if (v < bmin) bmin = v;
      }
    }
    const baseY = bmax + 0.05;
    b.baseY = baseY; b.topY = baseY + H; b.groundLow = bmin;"""
assert old in html
html = html.replace(old, new, 1)

# ============ 3. ЦОКОЛЬ: от базы вниз до минимума ============
old = """    // ---- цоколь: от базы вниз до земли, чтобы не висело над склоном ----
    {
      const gyA = TER.get(s.ax, s.az), gyB = TER.get(s.bx, s.bz);
      const gyLow = Math.min(gyA, gyB);
      if (true){
        const dp = Math.abs(by - gyLow) + 1.2;
        quad(plinth, [s.ax, by - dp, s.az], [s.bx, by - dp, s.bz],
                      [s.bx, by + 0.12, s.bz], [s.ax, by + 0.12, s.az],
             s.nx, 0, s.nz, [0, 0], [L / 2.4, 0], [L / 2.4, dp / 2.4], [0, dp / 2.4]);
      }
    }"""
new = """    // ---- цоколь: ровно от базы вниз до самой низкой точки стены ----
    {
      const gyA = TER.get(s.ax, s.az), gyB = TER.get(s.bx, s.bz);
      const gyLow = Math.min(gyA, gyB) - 0.45;   // запас под землю
      const dp = by - gyLow;
      if (dp > 0.06){
        quad(plinth, [s.ax, gyLow, s.az], [s.bx, gyLow, s.bz],
                      [s.bx, by + 0.14, s.bz], [s.ax, by + 0.14, s.az],
             s.nx, 0, s.nz, [0, 0], [L / 2.4, 0], [L / 2.4, dp / 2.4], [0, dp / 2.4]);
      }
    }"""
assert old in html
html = html.replace(old, new, 1)

# ============ 4. ЮБКА ДОРОГ ============
old = """  const yAt = (x, z) => useTerrain ? TER.get(x, z) + y : y;
  for (let i = 0; i < n - 1; i++){
    quad(g, [Lx[i][0], yAt(Lx[i][0], Lx[i][1]), Lx[i][1]],
            [Rx[i][0], yAt(Rx[i][0], Rx[i][1]), Rx[i][1]],
            [Rx[i+1][0], yAt(Rx[i+1][0], Rx[i+1][1]), Rx[i+1][1]],
            [Lx[i+1][0], yAt(Lx[i+1][0], Lx[i+1][1]), Lx[i+1][1]], 0, 1, 0,
         [0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);
  }"""
new = """  const yAt = (x, z) => useTerrain ? TER.get(x, z) + y : y;
  const SKIRT = useTerrain ? (0.55 + width * 0.06) : 0;   // толщина дорожной плиты
  for (let i = 0; i < n - 1; i++){
    const l0 = [Lx[i][0], yAt(Lx[i][0], Lx[i][1]), Lx[i][1]];
    const r0 = [Rx[i][0], yAt(Rx[i][0], Rx[i][1]), Rx[i][1]];
    const r1 = [Rx[i+1][0], yAt(Rx[i+1][0], Rx[i+1][1]), Rx[i+1][1]];
    const l1 = [Lx[i+1][0], yAt(Lx[i+1][0], Lx[i+1][1]), Lx[i+1][1]];
    quad(g, l0, r0, r1, l1, 0, 1, 0,
         [0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);
    // юбка: вертикальные полосы вниз по обоим краям, чтобы не было просвета снизу
    if (SKIRT > 0){
      const dk = 0.85;   // тёмная полоса
      // левый край
      quad(g, [l0[0], l0[1] - SKIRT, l0[2]], [l0[0], l0[1], l0[2]],
              [l1[0], l1[1], l1[2]], [l1[0], l1[1] - SKIRT, l1[2]],
             -(r0[2]-l0[2]) || -1, 0, (r0[0]-l0[0]) || 1,
             [0, dk], [0, 0], [1, 0], [1, dk]);
      // правый край
      quad(g, [r0[0], r0[1], r0[2]], [r0[0], r0[1] - SKIRT, r0[2]],
              [r1[0], r1[1] - SKIRT, r1[2]], [r1[0], r1[1], r1[2]],
              (r0[2]-l0[2]) || 1, 0, -(r0[0]-l0[0]) || -1,
             [0, 0], [0, dk], [1, dk], [1, 0]);
    }
  }"""
assert old in html
html = html.replace(old, new, 1)

# ============ 5. МЕДВЕДИ НА РЕЛЬЕФ ============
html = html.replace("    obj.position.set(x, 0, z);",
                    "    obj.position.set(x, TER.get(x, z), z);", 1)

html = html.replace("    b.obj.position.set(b.x, Math.abs(Math.sin(b.phase)) * 0.055, b.z);",
                    "    b.obj.position.set(b.x, TER.get(b.x, b.z) + Math.abs(Math.sin(b.phase)) * 0.055, b.z);", 1)

html = html.replace("    const bp = { x: b.x + mx * sp * dt, z: b.z + mz * sp * dt, y: 0 };",
                    "    const bp = { x: b.x + mx * sp * dt, z: b.z + mz * sp * dt, y: TER.get(b.x, b.z) };", 1)

html = html.replace("    if (Math.hypot(dx, dz) < BEAR_CFG.bite && player.y < 1.2){ die(); return; }",
                    "    if (Math.hypot(dx, dz) < BEAR_CFG.bite && Math.abs(player.y - TER.get(player.x, player.z)) < 1.2){ die(); return; }", 1)

# ============ 6. HUD НА F9 ============
start = html.index('function dbgToggle(){')
end   = html.index('function buildStatue(){')
new_hud = r'''
// ===================== HUD (F9) =====================
let HUD = { on:false, fps:0, frames:0, acc:0, ms:0 };

function hudToggle(){
  HUD.on = !HUD.on;
  hudDraw();
}

function hudRay(){
  // луч из центра экрана: что в прицеле
  if (!world) return null;
  const rc = new THREE.Raycaster();
  rc.setFromCamera(new THREE.Vector2(0, 0), camera);
  rc.far = 150;
  const hits = rc.intersectObjects(scene.children.filter(o => o.isMesh), false);
  if (!hits.length) return null;
  const h = hits[0];
  const p = h.point;

  // земля?
  const gy = TER.get(p.x, p.z);
  if (Math.abs(p.y - gy) < 0.35){
    return { kind: 'земля', y: gy.toFixed(1) + ' м' };
  }

  // здание?
  let bi = -1;
  world.city.b.forEach((b, idx) => { if (bi < 0 && pip(b.P, p.x, p.z)) bi = idx; });
  if (bi >= 0){
    const b = world.city.b[bi];
    const names = world.city.names;
    const nm = (b.name >= 0 && names) ? names[b.name] : '—';
    let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;
    for (let q=0;q<b.P.length;q+=2){ x0=Math.min(x0,b.P[q]); x1=Math.max(x1,b.P[q]);
      z0=Math.min(z0,b.P[q+1]); z1=Math.max(z1,b.P[q+1]); }
    const CAT = ['жилой','общежитие','частный','гараж/сарай','промышленный','школа','детсад',
                 'больница','торговля','общественное','прочее'];
    return {
      kind: 'здание',
      cat: CAT[b.cat] || '?',
      lv: b.lv + ' эт.',
      h: (b.lv * CFG.floorH).toFixed(1) + ' м',
      base: (b.baseY !== undefined ? b.baseY.toFixed(1) : '?') + ' м',
      size: Math.round(x1-x0) + '×' + Math.round(z1-z0) + ' м',
      verts: (b.P.length/2) + ' верш.',
      name: nm
    };
  }

  // дорога?
  let ri = -1, rdist = 1e9;
  world.city.r.forEach((r) => {
    for (let q = 0; q + 3 < r.P.length; q += 2){
      const ax=r.P[q],az=r.P[q+1],bx=r.P[q+2],bz=r.P[q+3];
      const dx=bx-ax,dz=bz-az,l2=dx*dx+dz*dz;
      let t = l2>0 ? ((p.x-ax)*dx+(p.z-az)*dz)/l2 : 0;
      t = t<0?0:t>1?1:t;
      const d = Math.hypot(p.x-(ax+dx*t), p.z-(az+dz*t));
      if (d < rdist){ rdist = d; ri = 0; }
    }
  });

  return { kind: 'объект', y: p.y.toFixed(1) + ' м', x: p.x.toFixed(0), z: p.z.toFixed(0) };
}

function hudDraw(){
  let el = document.getElementById('hudpanel');
  if (!el){
    el = document.createElement('div');
    el.id = 'hudpanel';
    el.style.cssText = 'position:fixed;left:12px;top:12px;z-index:60;' +
      'background:rgba(6,10,14,.82);border:1px solid #2b6;color:#cfe;padding:9px 13px;' +
      'font:12px/1.55 ui-monospace,Consolas,monospace;white-space:pre;border-radius:4px;' +
      'pointer-events:none;display:none';
    document.body.appendChild(el);
  }
  if (!HUD.on){ el.style.display = 'none'; return; }
  el.style.display = 'block';

  const lines = [];
  lines.push('FPS  ' + HUD.fps.toFixed(0) + '   кадр ' + HUD.ms.toFixed(1) + ' мс');
  lines.push('');
  lines.push('X ' + player.x.toFixed(1) + '   Z ' + player.z.toFixed(1) + '   Y ' + player.y.toFixed(1));
  lines.push('земля ' + TER.get(player.x, player.z).toFixed(1) + ' м   шаг сетки ' + TERRAIN.dx + ' м');
  lines.push('');
  lines.push('отсчёт: OX ' + 10411933 + ' OY ' + 7608072.5);
  lines.push('  = lat 56.248638  lon 93.531986');
  lines.push('  из меша k26.glb, узел Cube');
  lines.push('');
  lines.push('до ДК    ' + Math.hypot(player.x - 112, player.z + 210).toFixed(0) + ' м');
  lines.push('до озера ' + Math.hypot(player.x + 660, player.z - 900).toFixed(0) + ' м');

  const t = hudRay();
  lines.push('');
  if (t){
    if (t.kind === 'здание'){
      lines.push('В ПРИЦЕЛЕ: ЗДАНИЕ');
      lines.push('  тип    ' + t.cat);
      lines.push('  этажи  ' + t.lv + '   высота ' + t.h);
      lines.push('  цоколь ' + t.base);
      lines.push('  размер ' + t.size + '   ' + t.verts);
      lines.push('  имя    ' + t.name);
    } else {
      lines.push('В ПРИЦЕЛЕ: ' + t.kind + '   Y ' + t.y);
    }
  } else {
    lines.push('В ПРИЦЕЛЕ: ничего (небо)');
  }
  el.textContent = lines.join('\n');
}

// счётчик кадров
let hudT = 0;
function hudTick(dt){
  HUD.frames++; HUD.acc += dt;
  if (HUD.acc >= 0.25){
    HUD.fps = HUD.frames / HUD.acc;
    HUD.ms = HUD.acc / HUD.frames * 1000;
    HUD.frames = 0; HUD.acc = 0;
    if (HUD.on) hudDraw();
  }
}

'''
html = html[:start] + new_hud + html[end:]

html = html.replace("    if (e.code === 'F9'){ e.preventDefault(); dbgToggle(); return; }",
                    "    if (e.code === 'F9'){ e.preventDefault(); hudToggle(); return; }", 1)
html = html.replace("V — снап вершин | 1/2/3 — резкость | F9 — отладка",
                    "V — снап вершин | 1/2/3 — резкость | F9 — HUD", 1)

# вызов hudTick из цикла
html = html.replace(
  "  const dt = Math.min(0.05, (now - prevTime) / 1000); prevTime = now;",
  "  const dt = Math.min(0.05, (now - prevTime) / 1000); prevTime = now;\n  hudTick(dt);", 1)

# ============ 8b. ЗЕМЛЯ: LOD — вблизи по сетке, вдали крупнее ============
_g0 = html.index('  const GS = TERRAIN.dx;')
_g1 = html.index('meshFrom(gg, makeMat(textures.yard, 6, true));', _g0)
_g1 = html.index(';', _g1) + 1
html = html[:_g0] + """  // земля: LOD по расстоянию. Вблизи шаг = сетка рельефа, вдали крупнее.
  // Иначе 475k узлов -> 1.9 млн вершин и браузер падает.
  const GX0 = TERRAIN.x0, GZ0 = TERRAIN.z0;
  const GX1 = TERRAIN.x0 + (TERRAIN.n - 1) * TERRAIN.dx;
  const GZ1 = TERRAIN.z0 + (TERRAIN.m - 1) * TERRAIN.dz;
  const pieces = [
    { x0: -260,  x1: 300,  z0: -520,  z1: 2400, step: TERRAIN.dx },
    { x0: -1600, x1: 1000, z0: -1400, z1: 3000, step: TERRAIN.dx*2 },
    { x0: GX0,   x1: GX1,  z0: GZ0,   z1: GZ1,  step: TERRAIN.dx*4 }
  ];
  pieces.forEach((pc, pi) => {
    const gg = newG();
    const st = pc.step;
    for (let x = pc.x0; x < pc.x1 - 0.01; x += st){
      for (let z = pc.z0; z < pc.z1 - 0.01; z += st){
        if (pi > 0){
          const pv = pieces[pi-1];
          if (x >= pv.x0 - 0.01 && x < pv.x1 - 0.01 && z >= pv.z0 - 0.01 && z < pv.z1 - 0.01) continue;
        }
        const x1 = x + st, z1 = z + st;
        const h00 = TER.get(x, z), h10 = TER.get(x1, z);
        const h01 = TER.get(x, z1), h11 = TER.get(x1, z1);
        quad(gg, [x, h00, z], [x1, h10, z], [x1, h11, z1], [x, h01, z1], 0, 1, 0,
             [x/8, z/8], [x1/8, z/8], [x1/8, z1/8], [x/8, z1/8]);
      }
    }
    if (gg.p.length) meshFrom(gg, makeMat(textures.yard, 6 + pi, true));
  });""" + html[_g1:]

# ============ 7. спавны ============
m = re.search(r"SPAWNS = \{.*?\n\};", html, re.S)
html = html[:m.start()] + """SPAWNS = {
  old:  { x: %(ox).1f, z: %(oz).1f, yaw: %(oyaw).4f, label: 'улица Ленина' },
  len:  { x: %(lx).1f, z: %(lz).1f, yaw: %(lyaw).4f, label: 'улица 60 лет ВЛКСМ, 24' },
  lake: { x: %(kx).1f, z: %(kz).1f, yaw: %(kyaw).4f, label: 'берег озера Городское' }
};""" % {'ox':SP['old']['x'],'oz':SP['old']['z'],'oyaw':SP['old']['yaw'],
         'lx':SP['len']['x'],'lz':SP['len']['z'],'lyaw':SP['len']['yaw'],
         'kx':SP['lake']['x'],'kz':SP['lake']['z'],'kyaw':SP['lake']['yaw']} + html[m.end():]

old_st = re.search(r"const STATUE = \{[^}]*\};\s*//[^\n]*\nconst STATUE_BOX = \{[^}]*\};", html)
if old_st:
    html = html[:old_st.start()] + (
      "const STATUE = { x: %.1f, z: %.1f, scale: 4 };\n"
      "const STATUE_BOX = { x: %.1f, z: %.1f, hx: 3.2, hz: 3.2, h: 4.8 };"
    ) % (STATUE['x'], STATUE['z'], STATUE['x'], STATUE['z']) + html[old_st.end():]

html = html.replace('v0.1.207', 'v0.1.208')
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6, 2), 'MB')
