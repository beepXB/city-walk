#!/usr/bin/env python3
"""v0.1.205: сетка 20 м, коллизии на абсолютных высотах, цоколи домов,
заборы по склону, деревья по склону."""
import json, os, re

SRC = '/home/user/build/city_v0.1.204.html'
OUT = '/home/user/build/city_v0.1.205.html'
html = open(SRC, encoding='utf-8').read()

CITY    = open('/home/user/CITY.json', encoding='utf-8').read()
TERRAIN = open('/home/user/TERRAIN.json', encoding='utf-8').read()
FOREST  = open('/home/user/FOREST.json', encoding='utf-8').read()
SP      = json.load(open('/home/user/spawns.json', encoding='utf-8'))
STATUE  = json.load(open('/home/user/statue.json', encoding='utf-8'))

# ============ 1. данные ============
i = html.index('const CITY = {')
NL = chr(10)
jf = html.index('const FOREST = {', i)
j = html.index('};' + NL, jf) + 3
html = html[:i] + ('const CITY = ' + CITY + ';' + NL +
                   'const TERRAIN = ' + TERRAIN + ';' + NL +
                   'const FOREST = ' + FOREST + ';' + NL) + html[j:]

# ============ 2. TER: новая сетка (n=NX, m=NZ) ============
old_ter = html[html.index('let WATER_Y = 0;'):html.index('const CELL = 25;')]
new_ter = '''let WATER_Y = 0;
const TER = {
  get(x, z){
    const NX = TERRAIN.n, NZ = TERRAIN.m;
    let fx = (x - TERRAIN.x0) / TERRAIN.dx;
    let fz = (z - TERRAIN.z0) / TERRAIN.dz;
    if (!(fx >= 0)) fx = 0; if (fx > NX-1.001) fx = NX-1.001;
    if (!(fz >= 0)) fz = 0; if (fz > NZ-1.001) fz = NZ-1.001;
    const ix = fx | 0, iz = fz | 0, tx = fx - ix, tz = fz - iz;
    const H = TERRAIN.h, base = TERRAIN.base, sc = TERRAIN.scale;
    const o0 = iz*NX + ix, o1 = o0 + NX;
    const h00 = H[o0]/sc + base, h10 = H[o0+1]/sc + base;
    const h01 = H[o1]/sc + base, h11 = H[o1+1]/sc + base;
    return h00*(1-tx)*(1-tz) + h10*tx*(1-tz) + h01*(1-tx)*tz + h11*tx*tz;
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
  // минимум по узлам вокруг точки — для цоколя стены
  minAt(x, z, r){
    let mn = 1e9;
    mn = Math.min(mn, this.get(x-r, z-r), this.get(x+r, z-r), this.get(x-r, z+r), this.get(x+r, z+r), this.get(x, z));
    return mn;
  }
};
'''
html = html.replace(old_ter, new_ter, 1)

# ============ 3. КОЛЛИЗИИ: stride 7 -> 8, абсолютные y0/y1 ============
html = html.replace("""function collide(world, p, r){
  const S = world.segs;
  for (let it = 0; it < 3; it++){
    const list = world.grid.get(cellKey(Math.floor(p.x / CELL), Math.floor(p.z / CELL)));
    if (!list) return;
    let hit = false;
    for (let q = 0; q < list.length; q++){
      const o = list[q] * 7;
      if (p.y >= S[o+4] - 0.05) continue;""",
"""function collide(world, p, r){
  const S = world.segs;
  for (let it = 0; it < 3; it++){
    const list = world.grid.get(cellKey(Math.floor(p.x / CELL), Math.floor(p.z / CELL)));
    if (!list) return;
    let hit = false;
    for (let q = 0; q < list.length; q++){
      const o = list[q] * 8;
      const y0 = S[o+4], y1 = S[o+5];
      if (p.y >= y1 - 0.05 || p.y < y0 - 0.6) continue;""", 1)

html = html.replace("""        if (d < 1e-5){ ox = S[o+5]; oz = S[o+6]; } else { ox /= d; oz /= d; }""",
"""        if (d < 1e-5){ ox = S[o+6]; oz = S[o+7]; } else { ox /= d; oz /= d; }""", 1)

html = html.replace("""function buildGrid(S, n){
  const grid = new Map();
  for (let i = 0; i < n; i++){
    const o = i * 7;""",
"""function buildGrid(S, n){
  const grid = new Map();
  for (let i = 0; i < n; i++){
    const o = i * 8;""", 1)

html = html.replace("""function clearance(world, px, pz){
  const S = world.segs; let best = 1e9;
  for (let i = 0; i < world.nSeg; i++){
    const o = i * 7, ax = S[o], az = S[o+1], dx = S[o+2] - ax, dz = S[o+3] - az;""",
"""function clearance(world, px, pz){
  const S = world.segs; let best = 1e9;
  for (let i = 0; i < world.nSeg; i++){
    const o = i * 8, ax = S[o], az = S[o+1], dx = S[o+2] - ax, dz = S[o+3] - az;""", 1)

# ============ 4. здания: база по минимуму, сегменты с y0 ============
html = html.replace("""    const H = b.lv * cfg.floorH;
    for (let i = 0; i < n; i++){
      const j = (i + 1) % n;
      const ax = b.P[i*2], az = b.P[i*2+1], bx = b.P[j*2], bz = b.P[j*2+1];
      const L = Math.hypot(bx - ax, bz - az); if (L < 0.3) continue;
      const nx = -(bz - az) / L, nz = (bx - ax) / L;
      const ka = Math.round(ax * 20) + '_' + Math.round(az * 20);
      const kb = Math.round(bx * 20) + '_' + Math.round(bz * 20);
      if (ka === kb) continue;
      segList.push({ ax, az, bx, bz, h: H, nx, nz, ka, kb });""",
"""    const H = b.lv * cfg.floorH;
    // база дома = минимум по всем углам, чтобы весь дом стоял на одной отметке
    let bmin = 1e9, bmax = -1e9;
    for (let k = 0; k < n; k++){
      const v = TER.get(b.P[k*2], b.P[k*2+1]);
      if (v < bmin) bmin = v;
      if (v > bmax) bmax = v;
    }
    const baseY = bmin - 0.25;
    b.baseY = baseY; b.topY = baseY + H;
    for (let i = 0; i < n; i++){
      const j = (i + 1) % n;
      const ax = b.P[i*2], az = b.P[i*2+1], bx = b.P[j*2], bz = b.P[j*2+1];
      const L = Math.hypot(bx - ax, bz - az); if (L < 0.3) continue;
      const nx = -(bz - az) / L, nz = (bx - ax) / L;
      const ka = Math.round(ax * 20) + '_' + Math.round(az * 20);
      const kb = Math.round(bx * 20) + '_' + Math.round(bz * 20);
      if (ka === kb) continue;
      segList.push({ ax, az, bx, bz, h: H, y0: baseY, nx, nz, ka, kb });""", 1)

# ============ 5. фасады: от baseY, цоколь вниз ============
html = html.replace("function newG(){ return { p: [], n: [], uv: [] }; }",
                    "let plinth = null;\nfunction newG(){ return { p: [], n: [], uv: [] }; }", 1)
html = html.replace("  const city = decodeCity(CITY, CFG.worldScale);",
                    "  plinth = newG();\n  const city = decodeCity(CITY, CFG.worldScale);", 1)
html = html.replace("""    // цоколь: рельеф в середине стены
    s.y0 = TER.get((s.ax + s.bx) / 2, (s.az + s.bz) / 2) - 0.35;
    const bi = buildingAt""",
"""    if (s.y0 === undefined) s.y0 = TER.get((s.ax + s.bx) / 2, (s.az + s.bz) / 2) - 0.3;
    const bi = buildingAt""", 1)

# цоколь: отдельная геометрия вниз до рельефа
html = html.replace("""    const by = s.y0 || 0;
    for (let f = 0; f < nF; f++){""",
"""    const by = s.y0 || 0;
    // ---- цоколь: от базы вниз до земли, чтобы не висело над склоном ----
    {
      const gyA = TER.get(s.ax, s.az), gyB = TER.get(s.bx, s.bz);
      const gyLow = Math.min(gyA, gyB);
      if (true){
        const dp = Math.abs(by - gyLow) + 1.2;
        quad(plinth, [s.ax, by - dp, s.az], [s.bx, by - dp, s.bz],
                      [s.bx, by + 0.12, s.bz], [s.ax, by + 0.12, s.az],
             s.nx, 0, s.nz, [0, 0], [L / 2.4, 0], [L / 2.4, dp / 2.4], [0, dp / 2.4]);
      }
    }
    for (let f = 0; f < nF; f++){""", 1)

html = html.replace("""  const facades = {}; STYLE_IDS.forEach(id => facades[id] = newG());""",
"""  const facades = {}; STYLE_IDS.forEach(id => facades[id] = newG());""", 1)

html = html.replace("""  const world = { cityGrid, water: city.w || [], segs,""",
"""  const world = { plinth, cityGrid, water: city.w || [], segs,""", 1)

# ============ 6. segs: stride 8 с абсолютными высотами ============
html = html.replace("""  const nSeg = segList.length, nAll = nSeg + extra.length, segs = new Float32Array(nAll * 7);
  segList.forEach((s, i) => { segs.set([s.ax, s.az, s.bx, s.bz, s.h, s.nx, s.nz], i * 7); });
  extra.forEach((e, i) => segs.set(e, (nSeg + i) * 7));""",
"""  const nSeg = segList.length, nAll = nSeg + extra.length, segs = new Float32Array(nAll * 8);
  segList.forEach((s, i) => {
    const y0 = (s.y0 !== undefined) ? s.y0 : 0;
    segs.set([s.ax, s.az, s.bx, s.bz, y0, y0 + (s.h || 3), s.nx, s.nz], i * 8);
  });
  extra.forEach((e, i) => segs.set(e, (nSeg + i) * 8));""", 1)

# ============ 7. крыши на baseY ============
html = html.replace("""    const H = b.lv * CFG.floorH;
    let bx0=1e9,bx1=-1e9,bz0=1e9,bz1=-1e9;
    for (let q=0;q<b.P.length;q+=2){
      bx0=Math.min(bx0,b.P[q]); bx1=Math.max(bx1,b.P[q]);
      bz0=Math.min(bz0,b.P[q+1]); bz1=Math.max(bz1,b.P[q+1]);
    }
    const base = TER.minRect(bx0,bz0,bx1,bz1) - 0.35 + CFG.floorH;
    const tri = triangulate(b.P);""",
"""    const H = b.lv * CFG.floorH;
    const base = (b.baseY !== undefined ? b.baseY : TER.minRect(
      Math.min.apply(null, Array.from(b.P.filter((_,k)=>k%2===0))),
      Math.min.apply(null, Array.from(b.P.filter((_,k)=>k%2===1))),
      Math.max.apply(null, Array.from(b.P.filter((_,k)=>k%2===0))),
      Math.max.apply(null, Array.from(b.P.filter((_,k)=>k%2===1)))
    ) - 0.25) + H;
    const tri = triangulate(b.P);""", 1)

html = html.replace("""        g.p.push(b.P[p*2], base + H - CFG.floorH, b.P[p*2+1]);""",
"""        g.p.push(b.P[p*2], base, b.P[p*2+1]);""", 1)

# ============ 8. ЗЕМЛЯ: по границам сетки рельефа ============
html = html.replace("""  const R = 6000, GS = 40, gg = newG();
  for (let x = -R; x < R; x += GS){
    for (let z = -R; z < R; z += GS){""",
"""  const GS = TERRAIN.dx;
  const GX1 = TERRAIN.x0 + (TERRAIN.n - 1) * TERRAIN.dx;
  const GZ1 = TERRAIN.z0 + (TERRAIN.m - 1) * TERRAIN.dz;
  const gg = newG();
  for (let x = TERRAIN.x0; x < GX1; x += GS){
    for (let z = TERRAIN.z0; z < GZ1; z += GS){""", 1)
html = html.replace("""      const h00 = TER.get(x, z) - 0.02, h10 = TER.get(x1, z) - 0.02;
      const h01 = TER.get(x, z1) - 0.02, h11 = TER.get(x1, z1) - 0.02;""",
"""      const h00 = TER.get(x, z) - 0.06, h10 = TER.get(x1, z) - 0.06;
      const h01 = TER.get(x, z1) - 0.06, h11 = TER.get(x1, z1) - 0.06;""", 1)

# ============ 9. дороги: поднять над землёй ============
html = html.replace("""const ROAD_DEF = {
  0: ['road', 12, 0.019], 1: ['road', 10, 0.018], 2: ['road', 8, 0.017], 3: ['alley', 6.5, 0.015], 4: ['alley', 4.5, 0.014],
  5: ['pave', 5, 0.026], 6: ['pave', 1.8, 0.026], 7: ['trail', 1.4, 0.025], 8: ['pave', 1.6, 0.027], 9: ['pave', 2.5, 0.026], 10: ['zebra', 3, 0.030]
};""",
"""const ROAD_DEF = {
  0: ['road', 12, 0.105], 1: ['road', 10, 0.100], 2: ['road', 8, 0.095], 3: ['alley', 6.5, 0.090], 4: ['alley', 4.5, 0.085],
  5: ['pave', 5, 0.080], 6: ['pave', 1.8, 0.075], 7: ['trail', 1.4, 0.070], 8: ['pave', 1.6, 0.078], 9: ['pave', 2.5, 0.080], 10: ['zebra', 3, 0.110]
};""", 1)

# ============ 10. ЗАБОРЫ: высота в каждой вершине ============
html = html.replace("""      const nx = -(bz - az) / L, nz = (bx - ax) / L;
      const fy = TER.get((ax+bx)/2, (az+bz)/2);
      quad(fences[f.kind], [ax, fy, az], [bx, fy, bz], [bx, fy+h, bz], [ax, fy+h, az], nx, 0, nz, [0, 0], [L / tile, 0], [L / tile, 1], [0, 1]);
      extra.push([ax, az, bx, bz, h, nx, nz]);""",
"""      const nx = -(bz - az) / L, nz = (bx - ax) / L;
      const ay = TER.get(ax, az) - 0.15, by2 = TER.get(bx, bz) - 0.15;
      quad(fences[f.kind], [ax, ay, az], [bx, by2, bz], [bx, by2 + h, bz], [ax, ay + h, az], nx, 0, nz, [0, 0], [L / tile, 0], [L / tile, 1], [0, 1]);
      const fy0 = Math.min(ay, by2);
      extra.push([ax, az, bx, bz, fy0, fy0 + h + Math.abs(ay - by2), nx, nz]);""", 1)

# ============ 11. ЗАБОР: низ закрыть полосой вниз ============
html = html.replace("""      const ay = TER.get(ax, az) - 0.15, by2 = TER.get(bx, bz) - 0.15;""",
"""      const ay = TER.get(ax, az) - 0.15, by2 = TER.get(bx, bz) - 0.15;
      const lowG = Math.min(ay, by2) - 0.5;
      quad(fences[f.kind], [ax, lowG, az], [bx, lowG, bz], [bx, by2, bz], [ax, ay, az], nx, 0, nz,
           [0, 0], [L / tile, 0], [L / tile, 0.35], [0, 0.35]);""", 1)

# ============ 12. ДЕРЕВЬЯ: вершины по склону, база ниже ============
html = html.replace("""      const y = TER.get(x, z) - 0.3;
      const sc = 0.85 + rnd() * 0.55;""",
"""      const sc = 0.85 + rnd() * 0.55;""", 1)

html = html.replace("""      for (let k = 0; k < 2; k++){
        const a = rot + k * Math.PI / 2;
        const ca = Math.cos(a), sa = Math.sin(a);
        const x1 = x - ca*hw, z1 = z - sa*hw;
        const x2 = x + ca*hw, z2 = z + sa*hw;
        // 6 вершин: (x1,y)(x2,y)(x2,y+h) (x1,y)(x2,y+h)(x1,y+h)
        P[o++]=x1; P[o++]=y;    P[o++]=z1;
        P[o++]=x2; P[o++]=y;    P[o++]=z2;
        P[o++]=x2; P[o++]=y+h;  P[o++]=z2;
        P[o++]=x1; P[o++]=y;    P[o++]=z1;
        P[o++]=x2; P[o++]=y+h;  P[o++]=z2;
        P[o++]=x1; P[o++]=y+h;  P[o++]=z1;""",
"""      for (let k = 0; k < 2; k++){
        const a = rot + k * Math.PI / 2;
        const ca = Math.cos(a), sa = Math.sin(a);
        const x1 = x - ca*hw, z1 = z - sa*hw;
        const x2 = x + ca*hw, z2 = z + sa*hw;
        // каждая нижняя вершина — на своей высоте рельефа (иначе парит на склоне)
        const y1 = TER.get(x1, z1) - 0.5;
        const y2 = TER.get(x2, z2) - 0.5;
        const t1 = y1 + h, t2 = y2 + h;
        P[o++]=x1; P[o++]=y1; P[o++]=z1;
        P[o++]=x2; P[o++]=y2; P[o++]=z2;
        P[o++]=x2; P[o++]=t2; P[o++]=z2;
        P[o++]=x1; P[o++]=y1; P[o++]=z1;
        P[o++]=x2; P[o++]=t2; P[o++]=z2;
        P[o++]=x1; P[o++]=t1; P[o++]=z1;""", 1)

# ============ 13. меш цоколя ============
html = html.replace("""  buildStatue();
  buildForest();""",
"""  // цоколи домов
  meshFrom(plinth, makeMat(textures.plinth || textures.facade.br0, 2, true));

  buildStatue();
  buildForest();""", 1)

# текстура цоколя
plinth_tex = '''
// ---- цоколь: бетон с потёками и тёмными окнами подвала ----
function makePlinth(){
  const c = wrapCanvas(32, 32), rng = mulberry32(4242);
  const B = [92, 90, 86];
  c.R(0, 0, 32, 32, L(B, 0));
  // горизонтальные швы панелей
  for (let y = 0; y < 32; y += 8) c.R(0, y, 32, 1, L(B, -30));
  // потёки
  for (let i = 0; i < 22; i++){
    const x = (rng()*32)|0, hgt = 6 + (rng()*22)|0;
    c.R(x, 0, 1, hgt, L(B, -18 - rng()*16));
  }
  // тёмные пятна сырости
  for (let i = 0; i < 30; i++) c.R(rng()*32, rng()*32, 1 + rng()*4, 1 + rng()*3, L(B, -22));
  // окна подвала
  for (let i = 0; i < 3; i++) c.R(3 + i*10, 18, 5, 4, '#101214');
  grain(c, 14, rng);
  return makeTex(c.cv);
}
'''
anchor = '// ---- окна ----'
assert anchor in html
html = html.replace(anchor, plinth_tex + '\n' + anchor, 1)

html = html.replace("""    lake: makeLake()""", """    lake: makeLake(), plinth: makePlinth()""", 1)

# ============ 14. спавны, статуя ============
m = re.search(r"SPAWNS = \{.*?\n\};", html, re.S)
html = html[:m.start()] + """SPAWNS = {
  old:  { x: %(ox).1f, z: %(oz).1f, yaw: %(oyaw).4f, label: 'улица Ленина' },
  len:  { x: %(lx).1f, z: %(lz).1f, yaw: %(lyaw).4f, label: 'улица 60 лет ВЛКСМ, 24' },
  lake: { x: %(kx).1f, z: %(kz).1f, yaw: %(kyaw).4f, label: 'берег озера Городское' }
};""" % {'ox':SP['old']['x'],'oz':SP['old']['z'],'oyaw':SP['old']['yaw'],
         'lx':SP['len']['x'],'lz':SP['len']['z'],'lyaw':SP['len']['yaw'],
         'kx':SP['lake']['x'],'kz':SP['lake']['z'],'kyaw':SP['lake']['yaw']} + html[m.end():]

old_st = re.search(r"const STATUE = \{[^}]*\};\s*//[^\n]*\nconst STATUE_BOX = \{[^}]*\};", html)
html = html[:old_st.start()] + (
  "const STATUE = { x: %.1f, z: %.1f, scale: 4 };\n"
  "const STATUE_BOX = { x: %.1f, z: %.1f, hx: 3.2, hz: 3.2, h: 4.8 };"
) % (STATUE['x'], STATUE['z'], STATUE['x'], STATUE['z']) + html[old_st.end():]

html = html.replace('v0.1.204', 'v0.1.205')
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6, 2), 'MB')
