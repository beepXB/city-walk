#!/usr/bin/env python3
"""v1.1.207: деревья (парение+породы), дороги по рельефу, быстрый F9."""
import json, os, re

SRC = '/home/user/build/city_v1.1.206.html'
OUT = '/home/user/build/city_v1.1.207.html'
html = open(SRC, encoding='utf-8').read()

CITY    = open('/home/user/CITY.json', encoding='utf-8').read()
TERRAIN = open('/home/user/TERRAIN.json', encoding='utf-8').read()
FOREST  = open('/home/user/FOREST.json', encoding='utf-8').read()
SP      = json.load(open('/home/user/spawns.json', encoding='utf-8'))

NL = chr(10)
i = html.index('const CITY = {')
jf = html.index('const FOREST = {', i)
j = html.index('};' + NL, jf) + 3
html = html[:i] + ('const CITY = ' + CITY + ';' + NL +
                   'const TERRAIN = ' + TERRAIN + ';' + NL +
                   'const FOREST = ' + FOREST + ';' + NL) + html[j:]

# ============ 1. АТЛАС: ствол до нижнего края тайла ============
html = html.replace(
  "    px(ox + S/2 - 2, oy + h - 13, 4, 13, '#3a2c20');",
  "    // ствол тянем до низа тайла: иначе нижние 4-6 px пустые и дерево парит\n"
  "    px(ox + S/2 - 2, oy + h - 13, 4, S - h + 13, '#3a2c20');", 1)

html = html.replace(
  "    px(tx - 2, oy + h*0.40, 4, h*0.60, '#e8e6df');",
  "    px(tx - 2, oy + h*0.40, 4, S - h*0.40, '#e8e6df');", 1)

# ============ 2. ДЕРЕВЬЯ: сэмплировать высоту у основания точнее ============
html = html.replace("""        const y1 = TER.get(x1, z1) - 0.5;
        const y2 = TER.get(x2, z2) - 0.5;""",
"""        // ствол теперь до края тайла, запас 0.35 м чтобы гарантированно ушёл в землю
        const y1 = TER.get(x1, z1) - 0.35;
        const y2 = TER.get(x2, z2) - 0.35;""", 1)

# ============ 3. ДОРОГИ: подразбить ленту, чтобы шла по рельефу ============
old_rib = """function ribbon(g, P, width, y, uSpan, vTile, useTerrain){
  const n = P.length / 2; if (n < 2) return;"""
new_rib = """// пересэмплирование: вставляем точки каждые ~3 м, иначе длинный квад
// пересекает несколько треугольников рельефа и проваливается в середине
function resample(P, step){
  const n = P.length / 2; if (n < 2) return P;
  const out = [];
  for (let i = 0; i < n - 1; i++){
    const ax = P[i*2], az = P[i*2+1], bx = P[i*2+2], bz = P[i*2+3];
    const L = Math.hypot(bx - ax, bz - az);
    const k = Math.max(1, Math.ceil(L / step));
    for (let q = 0; q < k; q++){
      const t = q / k;
      out.push(ax + (bx - ax) * t, az + (bz - az) * t);
    }
  }
  out.push(P[(n-1)*2], P[(n-1)*2+1]);
  return out;
}

function ribbon(g, P, width, y, uSpan, vTile, useTerrain){
  if (useTerrain) P = resample(P, 3.0);
  const n = P.length / 2; if (n < 2) return;"""
assert old_rib in html
html = html.replace(old_rib, new_rib, 1)

# ============ 4. F9: переписать — быстро и с отчётом на экране ============
start = html.index('function dbgToggle(){')
end   = html.index('function buildStatue(){')
new_dbg = r'''
function dbgToggle(){
  if (!world) return;
  if (DBG.on) dbgOff(); else dbgOn();
}

// Быстрая отладка: считает выборку, показывает отчёт прямо на экране
function dbgOn(){
  if (DBG.on) return;
  DBG.on = true;
  const t0 = performance.now();
  const g = new THREE.Group();

  // --- 1. сверка TER.get с вершинами меша земли ---
  let groundMesh = null, bestCount = 0;
  scene.children.forEach(o => {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes.position) return;
    const c = o.geometry.attributes.position.count;
    if (c > bestCount && o.material && o.material.uniforms &&
        o.material.uniforms.map && o.material.uniforms.map.value === textures.yard){
      groundMesh = o; bestCount = c;
    }
  });
  let maxErr = 0, sumErr = 0, nCheck = 0;
  if (groundMesh){
    const pos = groundMesh.geometry.attributes.position;
    const step = Math.max(1, Math.floor(pos.count / 3000));
    for (let q = 0; q < pos.count; q += step){
      const x = pos.getX(q), yy = pos.getY(q), z = pos.getZ(q);
      const e = Math.abs(yy - TER.get(x, z));
      if (e > maxErr) maxErr = e;
      sumErr += e; nCheck++;
    }
  }

  // --- 2. деревья: выборка 5%, маркеры только для найденных ---
  let treeBad = 0, treeTot = 0;
  const badPts = [];
  const SAMPLE = 20;
  for (const ch of FOREST.ch){
    const bin = atob(ch.d), n = ch.n;
    const dv = new DataView(new ArrayBuffer(bin.length));
    for (let q = 0; q < bin.length; q++) dv.setUint8(q, bin.charCodeAt(q));
    for (let k = 0; k < n; k += SAMPLE){
      const x = (ch.minx + dv.getUint16(k*2, true)) * 0.1;
      const z = (ch.minz + dv.getUint16((n + k)*2, true)) * 0.1;
      treeTot++;
      if (insideBuilding(world, x, z)){
        treeBad++;
        if (badPts.length < 400) badPts.push([x, z]);
      }
    }
  }
  if (badPts.length){
    const bg = newG();
    badPts.forEach(([x, z]) => {
      const yy = TER.get(x, z) + 2.5, s = 2.0;
      quad(bg, [x-s, yy, z-s], [x+s, yy, z-s], [x+s, yy, z+s], [x-s, yy, z+s], 0,1,0,
           [0,0],[1,0],[1,1],[0,1]);
    });
    const m = meshFrom(bg, solidMat('#ff2020'));
    if (m) g.add(m);
  }

  // --- 3. дома, чья база сильно выше/ниже кольца ---
  let padBad = 0;
  const pg = newG();
  world.city.b.forEach(b => {
    if (!(b.lv > 0)) return;
    let sx = 0, sz = 0, nn = b.P.length/2;
    for (let q = 0; q < b.P.length; q += 2){ sx += b.P[q]; sz += b.P[q+1]; }
    sx /= nn; sz /= nn;
    // высота земли в центре против средней по кольцу 30 м
    const hc = TER.get(sx, sz);
    let sum = 0;
    for (let a2 = 0; a2 < 8; a2++){
      const ang = a2 / 8 * Math.PI * 2;
      sum += TER.get(sx + Math.cos(ang)*30, sz + Math.sin(ang)*30);
    }
    const d = hc - sum / 8;
    if (Math.abs(d) > 2.0){
      padBad++;
      const yy = hc + 1.0, s = 3.0;
      quad(pg, [sx-s, yy, sz-s], [sx+s, yy, sz-s], [sx+s, yy, sz+s], [sx-s, yy, sz+s], 0,1,0,
           [0,0],[1,0],[1,1],[0,1]);
    }
  });
  const m2 = meshFrom(pg, solidMat('#ffd000'));
  if (m2) g.add(m2);

  scene.add(g);
  DBG.group = g;
  const ms = Math.round(performance.now() - t0);
  DBG.report = {
    ms,
    ground: nCheck ? (+maxErr.toFixed(4)) : 'n/a',
    treesBad: treeBad,
    treesSampled: treeTot,
    padsBad: padBad,
  };

  const r = DBG.report;
  dbgPrint(
    'РЕЛЬЕФ, отладка (F9 закрыть)' + '\n' +
    'совпадение TER и меша: ' + (nCheck ? r.ground + ' м' : 'меш не найден') + '\n' +
    'деревьев в домах: ' + r.treesBad + ' из ' + r.treesSampled + ' (выборка 5%)' + '\n' +
    'домов с перепадом >2 м: ' + r.padsBad + ' из ' + world.city.b.length + '\n' +
    'красные = дерево в доме, жёлтые = дом на склоне' + '\n' +
    '(посчитано за ' + ms + ' мс)'
  );
}

function dbgOff(){
  DBG.on = false;
  if (DBG.group){ scene.remove(DBG.group); DBG.group = null; }
  dbgPrint('');
}

// панель отчёта в левом нижнем углу
function dbgPrint(txt){
  let el = document.getElementById('dbgpanel');
  if (!el){
    el = document.createElement('div');
    el.id = 'dbgpanel';
    el.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:60;' +
      'background:rgba(6,10,14,.88);border:1px solid #2b6;color:#cfe;padding:8px 12px;' +
      'font:12px/1.5 ui-monospace,Consolas,monospace;white-space:pre;border-radius:4px;' +
      'pointer-events:none;display:none';
    document.body.appendChild(el);
  }
  if (!txt){ el.style.display = 'none'; return; }
  el.textContent = txt; el.style.display = 'block';
}

'''
html = html[:start] + new_dbg + html[end:]

# ============ 5. спавны ============
m = re.search(r"SPAWNS = \{.*?\n\};", html, re.S)
html = html[:m.start()] + """SPAWNS = {
  old:  { x: %(ox).1f, z: %(oz).1f, yaw: %(oyaw).4f, label: 'улица Ленина' },
  len:  { x: %(lx).1f, z: %(lz).1f, yaw: %(lyaw).4f, label: 'улица 60 лет ВЛКСМ, 24' },
  lake: { x: %(kx).1f, z: %(kz).1f, yaw: %(kyaw).4f, label: 'берег озера Городское' }
};""" % {'ox':SP['old']['x'],'oz':SP['old']['z'],'oyaw':SP['old']['yaw'],
         'lx':SP['len']['x'],'lz':SP['len']['z'],'lyaw':SP['len']['yaw'],
         'kx':SP['lake']['x'],'kz':SP['lake']['z'],'kyaw':SP['lake']['yaw']} + html[m.end():]

html = html.replace('v1.1.206', 'v1.1.207')
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6, 2), 'MB')
