#!/usr/bin/env python3
"""v1.1.206: TER.get по треугольникам меша + лес с отступом + отладка."""
import json, os, re

SRC = '/home/user/build/city_v1.1.205.html'
OUT = '/home/user/build/city_v1.1.206.html'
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

# ============ 1. TER.get ПО ТРЕУГОЛЬНИКАМ ============
old_ter_start = html.index('let WATER_Y = 0;')
old_ter_end   = html.index('const CELL = 25;')
new_ter = '''let WATER_Y = 0;
// Интерполяция ПО ТЕМ ЖЕ ТРЕУГОЛЬНИКАМ, что и меш земли.
// quad(p0,p1,p2,p3) -> треугольники (p0,p1,p2) и (p0,p2,p3),
// то есть диагональ 00-11. Внутри треугольника — плоскость.
const TER = {
  get(x, z){
    const NX = TERRAIN.n, NZ = TERRAIN.m, dx = TERRAIN.dx, dz = TERRAIN.dz;
    let fx = (x - TERRAIN.x0) / dx;
    let fz = (z - TERRAIN.z0) / dz;
    if (!(fx >= 0)) fx = 0; else if (fx > NX-1.001) fx = NX-1.001;
    if (!(fz >= 0)) fz = 0; else if (fz > NZ-1.001) fz = NZ-1.001;
    const ix = fx | 0, iz = fz | 0, tx = fx - ix, tz = fz - iz;
    const H = TERRAIN.h, base = TERRAIN.base, sc = TERRAIN.scale;
    const o0 = iz*NX + ix, o1 = o0 + NX;
    const h00 = H[o0]/sc + base;       // (ix,   iz)
    const h10 = H[o0+1]/sc + base;     // (ix+1, iz)
    const h01 = H[o1]/sc + base;       // (ix,   iz+1)
    const h11 = H[o1+1]/sc + base;     // (ix+1, iz+1)
    // диагональ 00-11: треугольник A = (00,10,11), B = (00,11,01)
    if (tx >= tz){
      // A: h = h00 + tx*(h10-h00) + tz*(h11-h10)
      return h00 + tx*(h10 - h00) + tz*(h11 - h10);
    } else {
      // B: h = h00 + tz*(h01-h00) + tx*(h11-h01)
      return h00 + tz*(h01 - h00) + tx*(h11 - h01);
    }
  },
  minRect(x0, z0, x1, z1){
    const NX = TERRAIN.n, NZ = TERRAIN.m;
    const H = TERRAIN.h, base = TERRAIN.base, sc = TERRAIN.scale;
    const fx0 = Math.max(0, Math.min(NX-1, Math.floor((x0 - TERRAIN.x0)/TERRAIN.dx)));
    const fx1 = Math.max(0, Math.min(NX-1, Math. ceil((x1 - TERRAIN.x0)/TERRAIN.dx)));
    const fz0 = Math.max(0, Math.min(NZ-1, Math.floor((z0 - TERRAIN.z0)/TERRAIN.dz)));
    const fz1 = Math.max(0, Math.min(NZ-1, Math. ceil((z1 - TERRAIN.z0)/TERRAIN.dz)));
    let mn = 1e9;
    for (let i = fz0; i <= fz1; i++){
      const row = i*NX;
      for (let j = fx0; j <= fx1; j++){
        const v = H[row + j]/sc + base;
        if (v < mn) mn = v;
      }
    }
    return mn === 1e9 ? this.get((x0+x1)/2, (z0+z1)/2) : mn;
  },
  minAt(x, z, r){
    return Math.min(this.get(x-r, z-r), this.get(x+r, z-r),
                    this.get(x-r, z+r), this.get(x+r, z+r), this.get(x, z));
  }
};
'''
html = html[:old_ter_start] + new_ter + html[old_ter_end:]

# ============ 2. земля: снять -0.06, рисовать ровно по TER ============
html = html.replace("""      const h00 = TER.get(x, z) - 0.06, h10 = TER.get(x1, z) - 0.06;
      const h01 = TER.get(x, z1) - 0.06, h11 = TER.get(x1, z1) - 0.06;""",
"""      const h00 = TER.get(x, z), h10 = TER.get(x1, z);
      const h01 = TER.get(x, z1), h11 = TER.get(x1, z1);""", 1)


# ============ 2b. ЛЕС: little-endian ============
old_bf = """      const x = (ch.minx + dv.getUint16(i*2)) * 0.1;
      const z = (ch.minz + dv.getUint16((n + i)*2)) * 0.1;"""
new_bf = """      // little-endian: Python пишет uint16 в порядке LE, а DataView по умолчанию BE
      const x = (ch.minx + dv.getUint16(i*2, true)) * 0.1;
      const z = (ch.minz + dv.getUint16((n + i)*2, true)) * 0.1;"""
assert old_bf in html, 'не нашёл чтение в buildForest'
html = html.replace(old_bf, new_bf, 1)

# ============ 3. игрок: снять заглубление (было gy, теперь ровно TER) ============
old_phys = """  p.vy -= CFG.gravity * h; p.y += p.vy * h;
  const gy = TER.get(p.x, p.z);
  if (p.y <= gy){ p.y = gy; p.vy = 0; p.onGround = true; } else p.onGround = false;"""
new_phys = """  p.vy -= CFG.gravity * h; p.y += p.vy * h;
  const gy = TER.get(p.x, p.z);
  if (p.y <= gy + 0.02){ p.y = gy; p.vy = 0; p.onGround = true; } else p.onGround = false;"""
assert old_phys in html
html = html.replace(old_phys, new_phys, 1)

# ============ 4. дороги: опустить к земле (были подняты на 0.07-0.11) ============
html = html.replace("""  0: ['road', 12, 0.105], 1: ['road', 10, 0.100], 2: ['road', 8, 0.095], 3: ['alley', 6.5, 0.090], 4: ['alley', 4.5, 0.085],
  5: ['pave', 5, 0.080], 6: ['pave', 1.8, 0.075], 7: ['trail', 1.4, 0.070], 8: ['pave', 1.6, 0.078], 9: ['pave', 2.5, 0.080], 10: ['zebra', 3, 0.110]""",
"""  0: ['road', 12, 0.030], 1: ['road', 10, 0.028], 2: ['road', 8, 0.026], 3: ['alley', 6.5, 0.024], 4: ['alley', 4.5, 0.022],
  5: ['pave', 5, 0.020], 6: ['pave', 1.8, 0.018], 7: ['trail', 1.4, 0.016], 8: ['pave', 1.6, 0.019], 9: ['pave', 2.5, 0.020], 10: ['zebra', 3, 0.032]""", 1)

# ============ 5. меш земли: не отбрасывать в -0.06, но слегка ниже чтобы дорога легла ============
# (уже сделано в п.2: ровно TER)

# ============ 6. ОТЛАДОЧНЫЙ ВИД СВЕРХУ ============
dbg = r'''
// ===================== ОТЛАДКА =====================
// F9 — вид сверху с маркерами проблем. Только для разработки.
let DBG = { on:false, group:null, report:null };

function dbgToggle(){
  if (!world){ return; }
  if (DBG.on){ dbgOff(); return; }
  dbgOn();
}

function dbgOn(){
  if (DBG.on) return;
  DBG.on = true;
  const g = new THREE.Group();

  // --- 1. сверка TER.get с реальным мешем земли ---
  // ищем меш земли по материалу yard (первый большой меш)
  let groundMesh = null, bestCount = 0;
  scene.children.forEach(o => {
    if (!o.isMesh || !o.geometry) return;
    const c = o.geometry.attributes.position.count;
    if (c > bestCount && o.material && o.material.uniforms &&
        o.material.uniforms.map && o.material.uniforms.map.value === textures.yard){
      groundMesh = o; bestCount = c;
    }
  });

  let maxErr = 0, sumErr = 0, nCheck = 0;
  if (groundMesh){
    const pos = groundMesh.geometry.attributes.position;
    const step = Math.max(1, Math.floor(pos.count / 4000));
    for (let i = 0; i < pos.count; i += step){
      const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
      const t = TER.get(x, z);
      const e = Math.abs(y - t);
      if (e > maxErr) maxErr = e;
      sumErr += e; nCheck++;
    }
  }

  // --- 2. деревья внутри запрета ---
  let treeBad = 0, treeTotal = 0;
  const badPts = [];
  // берём из FOREST напрямую
  const CH = FOREST.chunkSize;
  for (const ch of FOREST.ch){
    const bin = atob(ch.d), n = ch.n;
    const dv = new DataView(new ArrayBuffer(bin.length));
    for (let q = 0; q < bin.length; q++) dv.setUint8(q, bin.charCodeAt(q));
    const rnd = mulberry32(ch.cx * 7919 + ch.cz * 104729);
    for (let k = 0; k < n; k++){
      const x = (ch.minx + dv.getUint16(k*2, true)) * 0.1;
      const z = (ch.minz + dv.getUint16((n + k)*2, true)) * 0.1;
      const sp = dv.getUint8(n*4 + k);
      const sc = 0.85 + rnd() * 0.55;
      const h = (sp === 2 ? 10.5 : 15.0) * sc;
      const w = h * (sp === 2 ? 0.66 : 0.48);
      rnd(); rnd(); rnd();   // rot, col
      treeTotal++;
      if (insideBuilding(world, x, z) || (world.water.length && (function(){
        for (const P of world.water) if (pip(P, x, z)) return true;
        return false;
      })())){
        treeBad++;
        if (badPts.length < 900) badPts.push([x, z]);
      }
      // проверка парения: основание против земли
      if (k % 37 === 0){
        const gy = TER.get(x, z);
        if (Math.abs(gy - TER.get(x, z)) > 5) {}
      }
    }
  }
  // отметки деревьев в запрете
  if (badPts.length){
    const bg = newG();
    badPts.forEach(([x, z]) => {
      const y = TER.get(x, z) + 1.5;
      const s = 1.4;
      quad(bg, [x-s, y, z-s], [x+s, y, z-s], [x+s, y, z+s], [x-s, y, z+s], 0,1,0,
           [0,0],[1,0],[1,1],[0,1]);
      quad(bg, [x-s, y, z-s], [x+s, y, z-s], [x+s, y, z+s], [x-s, y, z+s], 0,1,0,
           [0,0],[1,0],[1,1],[0,1]);
    });
    const m = meshFrom(bg, solidMat('#ff2020'));
    if (m) g.add(m);
  }

  // --- 3. площадки выше соседей ---
  let padBad = 0;
  const pg = newG();
  if (world.city){
    world.city.b.forEach(b => {
      if (!(b.lv > 0) || b.baseY === undefined) return;
      let sx = 0, sz = 0, nn = b.P.length/2;
      for (let q = 0; q < b.P.length; q += 2){ sx += b.P[q]; sz += b.P[q+1]; }
      sx /= nn; sz /= nn;
      // средняя высота кольца 25 м
      let sum = 0, cnt = 0;
      for (let a = 0; a < 8; a++){
        const ang = a / 8 * Math.PI * 2;
        const v = TER.get(sx + Math.cos(ang)*25, sz + Math.sin(ang)*25);
        sum += v; cnt++;
      }
      const ring = sum / cnt;
      const d = b.baseY - ring;
      if (Math.abs(d) > 1.5){
        padBad++;
        const y = b.baseY + 0.6;
        const s = 2.2;
        quad(pg, [sx-s, y, sz-s], [sx+s, y, sz-s], [sx+s, y, sz+s], [sx-s, y, sz+s], 0,1,0,
             [0,0],[1,0],[1,1],[0,1]);
      }
    });
    const m = meshFrom(pg, solidMat('#ffd000'));
    if (m) g.add(m);
  }

  scene.add(g);
  DBG.group = g;
  DBG.report = {
    groundCheck: nCheck,
    groundMaxErr: +maxErr.toFixed(4),
    groundAvgErr: +(sumErr / Math.max(1, nCheck)).toFixed(4),
    treesTotal: treeTotal,
    treesBad: treeBad,
    padsBad: padBad,
    padsTotal: world.city ? world.city.b.length : 0
  };
  console.log('=== ОТЛАДКА ===');
  console.log(JSON.stringify(DBG.report, null, 1));
  console.log('красный = дерево в доме/воде, жёлтый = площадка выше соседей > 1.5 м');
}

function dbgOff(){
  DBG.on = false;
  if (DBG.group){ scene.remove(DBG.group); DBG.group = null; }
  toast('отладка выкл');
}
'''
anchor = 'function buildStatue(){'
assert anchor in html
html = html.replace(anchor, dbg + '\n' + anchor, 1)

# клавиша F9
html = html.replace("""    if (e.code === 'KeyB' && gameStarted && !dead){""",
"""    if (e.code === 'F9'){ e.preventDefault(); dbgToggle(); return; }
    if (e.code === 'KeyB' && gameStarted && !dead){""", 1)

# подсказка
html = html.replace("V — снап вершин | 1/2/3 — резкость",
                    "V — снап вершин | 1/2/3 — резкость | F9 — отладка")

# ============ 7. спавны / статуя ============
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

html = html.replace('v1.1.205', 'v1.1.206')
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6, 2), 'MB')
