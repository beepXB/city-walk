#!/usr/bin/env python3
"""Сборка v1.1.204: фиксированное начало, рельеф, лес спрайтами, озеро Городское."""
import json, os, re

SRC = '/home/user/build/city_v1.1.203.html'
OUT = '/home/user/build/city_v1.1.204.html'
html = open(SRC, encoding='utf-8').read()

CITY    = open('/home/user/CITY.json', encoding='utf-8').read()
TERRAIN = open('/home/user/TERRAIN.json', encoding='utf-8').read()
FOREST  = open('/home/user/FOREST.json', encoding='utf-8').read()
SP      = json.load(open('/home/user/spawns.json', encoding='utf-8'))
STATUE  = json.load(open('/home/user/statue.json', encoding='utf-8'))

# ============ 1. заменить const CITY ============
i = html.index('const CITY = {')
j = html.index('};\n', i) + 3
html = html[:i] + 'const CITY = ' + CITY + ';\nconst TERRAIN = ' + TERRAIN + ';\nconst FOREST = ' + FOREST + ';\n' + html[j:]

# ============ 2. рельеф: выборка высоты ============
terrain_js = '''
// ===================== РЕЛЬЕФ =====================
// TERRAIN: {x0,z0,dx,dz,n,base,scale,h:[]}  h = квантованные (м-100)*10
let WATER_Y = 0;   // уровень воды озера
const TER = {
  get(x, z){
    const n = TERRAIN.n;
    let fx = (x - TERRAIN.x0) / TERRAIN.dx;
    let fz = (z - TERRAIN.z0) / TERRAIN.dz;
    if (fx < 0) fx = 0; if (fx > n-1.001) fx = n-1.001;
    if (fz < 0) fz = 0; if (fz > n-1.001) fz = n-1.001;
    const x0 = fx | 0, z0 = fz | 0, tx = fx - x0, tz = fz - z0;
    const H = TERRAIN.h, base = TERRAIN.base, sc = TERRAIN.scale;
    const h00 = H[z0*n + x0] / sc + base;
    const h10 = H[z0*n + x0+1] / sc + base;
    const h01 = H[(z0+1)*n + x0] / sc + base;
    const h11 = H[(z0+1)*n + x0+1] / sc + base;
    return (h00*(1-tx)*(1-tz) + h10*tx*(1-tz) + h01*(1-tx)*tz + h11*tx*tz);
  },
  // минимум по прямоугольнику — для посадки домов
  minRect(x0, z0, x1, z1){
    const n = TERRAIN.n, H = TERRAIN.h, base = TERRAIN.base, sc = TERRAIN.scale;
    const fx0 = Math.max(0, Math.min(n-1, Math.floor((x0 - TERRAIN.x0)/TERRAIN.dx)));
    const fx1 = Math.max(0, Math.min(n-1, Math.ceil ((x1 - TERRAIN.x0)/TERRAIN.dx)));
    const fz0 = Math.max(0, Math.min(n-1, Math.floor((z0 - TERRAIN.z0)/TERRAIN.dz)));
    const fz1 = Math.max(0, Math.min(n-1, Math.ceil ((z1 - TERRAIN.z0)/TERRAIN.dz)));
    let mn = 1e9;
    for (let i = fz0; i <= fz1; i++) for (let j = fx0; j <= fx1; j++){
      const v = H[i*n + j] / sc + base;
      if (v < mn) mn = v;
    }
    return mn === 1e9 ? this.get((x0+x1)/2, (z0+z1)/2) : mn;
  }
};
'''
anchor = 'const CELL = 25;'
assert anchor in html
html = html.replace(anchor, terrain_js + '\n' + anchor, 1)

# ============ 3. meshFrom: принимать готовую геометрию + frustumCulled ============
old_mf = """function meshFrom(g, mat){
  if (!g.p.length) return null;"""
new_mf = """function meshFrom(g, mat, cull){
  if (!g || !g.p || !g.p.length) return null;"""
assert old_mf in html
html = html.replace(old_mf, new_mf, 1)
html = html.replace("""  const m = new THREE.Mesh(geo, mat);
  m.frustumCulled = false;
  scene.add(m);
  return m;""",
"""  const m = new THREE.Mesh(geo, mat);
  m.frustumCulled = !!cull;
  if (cull) geo.computeBoundingSphere();
  scene.add(m);
  return m;""", 1)

# ============ 4. фасады и дома на рельефе ============
# в секции 3 фасады строятся по s.h (высота стены). Добавляем базу рельефа.
old_f1 = """  for (const s of segList){
    const L = Math.hypot(s.bx - s.ax, s.bz - s.az);
    if (L < 0.05) continue;"""
new_f1 = """  for (const s of segList){
    const L = Math.hypot(s.bx - s.ax, s.bz - s.az);
    if (L < 0.05) continue;
    // цоколь: рельеф в середине стены
    s.y0 = TER.get((s.ax + s.bx) / 2, (s.az + s.bz) / 2) - 0.35;"""
assert old_f1 in html
html = html.replace(old_f1, new_f1, 1)

old_f2 = """    for (let f = 0; f < nF; f++){
      const y0 = f * bh, y1 = (f + 1) * bh;
      const vb = (f === 0) ? E : 0.5 + E, vt = (f === 0) ? 0.5 - E : 1 - E;
      quad(g, [s.ax, y0, s.az], [s.bx, y0, s.bz], [s.bx, y1, s.bz], [s.ax, y1, s.az], s.nx, 0, s.nz,
           [0, vb], [uMax, vb], [uMax, vt], [0, vt]);
    }"""
new_f2 = """    const by = s.y0 || 0;
    for (let f = 0; f < nF; f++){
      const y0 = by + f * bh, y1 = by + (f + 1) * bh;
      const vb = (f === 0) ? E : 0.5 + E, vt = (f === 0) ? 0.5 - E : 1 - E;
      quad(g, [s.ax, y0, s.az], [s.bx, y0, s.bz], [s.bx, y1, s.bz], [s.ax, y1, s.az], s.nx, 0, s.nz,
           [0, vb], [uMax, vb], [uMax, vt], [0, vt]);
    }"""
assert old_f2 in html
html = html.replace(old_f2, new_f2, 1)

# ============ 5. дороги по рельефу ============
old_rib = """function ribbon(g, P, width, y, uSpan, vTile){"""
new_rib = """function ribbon(g, P, width, y, uSpan, vTile, useTerrain){"""
assert old_rib in html
html = html.replace(old_rib, new_rib, 1)

old_rib2 = """  for (let i = 0; i < n - 1; i++){
    quad(g, [Lx[i][0], y, Lx[i][1]], [Rx[i][0], y, Rx[i][1]], [Rx[i+1][0], y, Rx[i+1][1]], [Lx[i+1][0], y, Lx[i+1][1]], 0, 1, 0,
         [0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);
  }"""
new_rib2 = """  const yAt = (x, z) => useTerrain ? TER.get(x, z) + y : y;
  for (let i = 0; i < n - 1; i++){
    quad(g, [Lx[i][0], yAt(Lx[i][0], Lx[i][1]), Lx[i][1]],
            [Rx[i][0], yAt(Rx[i][0], Rx[i][1]), Rx[i][1]],
            [Rx[i+1][0], yAt(Rx[i+1][0], Rx[i+1][1]), Rx[i+1][1]],
            [Lx[i+1][0], yAt(Lx[i+1][0], Lx[i+1][1]), Lx[i+1][1]], 0, 1, 0,
         [0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);
  }"""
assert old_rib2 in html
html = html.replace(old_rib2, new_rib2, 1)

# дороги/тротуары — с рельефом
html = html.replace("""    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2);
    else if (grp === 'zebra') ribbon(groups[grp], r.P, width, y, 1, 3);
    else ribbon(groups[grp], r.P, width, y, 1, 8);""",
"""    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2, true);
    else if (grp === 'zebra') ribbon(groups[grp], r.P, width, y, 1, 3, true);
    else ribbon(groups[grp], r.P, width, y, 1, 8, true);""", 1)
html = html.replace("city.t.forEach(r => ribbon(groups.rail, r.P, 3.2, 0.022, 1, 6.4));",
                    "city.t.forEach(r => ribbon(groups.rail, r.P, 3.2, 0.022, 1, 6.4, true));", 1)

# отмостка
html = html.replace("""    const c0 = [s.ax - d[0]*sA, y, s.az - d[1]*sA], c1 = [s.bx + d[0]*sB, y, s.bz + d[1]*sB];
    const c2 = [c1[0] + s.nx*W, y, c1[2] + s.nz*W], c3 = [c0[0] + s.nx*W, y, c0[2] + s.nz*W];""",
"""    const c0 = [s.ax - d[0]*sA, y, s.az - d[1]*sA], c1 = [s.bx + d[0]*sB, y, s.bz + d[1]*sB];
    const c2 = [c1[0] + s.nx*W, y, c1[2] + s.nz*W], c3 = [c0[0] + s.nx*W, y, c0[2] + s.nz*W];
    c0[1] = TER.get(c0[0], c0[2]) + y; c1[1] = TER.get(c1[0], c1[2]) + y;
    c2[1] = TER.get(c2[0], c2[2]) + y; c3[1] = TER.get(c3[0], c3[2]) + y;""", 1)

# площадки
html = html.replace("""      const i = tri[q], x = a.P[i*2], z = a.P[i*2+1];
      g.p.push(x, y, z); g.n.push(0, 1, 0); g.uv.push(x / 8, z / 8);""",
"""      const i = tri[q], x = a.P[i*2], z = a.P[i*2+1];
      g.p.push(x, TER.get(x, z) + y, z); g.n.push(0, 1, 0); g.uv.push(x / 8, z / 8);""", 1)

# заборы
html = html.replace("""      quad(fences[f.kind], [ax, 0, az], [bx, 0, bz], [bx, h, bz], [ax, h, az], nx, 0, nz, [0, 0], [L / tile, 0], [L / tile, 1], [0, 1]);""",
"""      const fy = TER.get((ax+bx)/2, (az+bz)/2);
      quad(fences[f.kind], [ax, fy, az], [bx, fy, bz], [bx, fy+h, bz], [ax, fy+h, az], nx, 0, nz, [0, 0], [L / tile, 0], [L / tile, 1], [0, 1]);""", 1)

# базовая земля — сетка по рельефу вместо одного квада
old_ground = """  const R = 6000, gg = newG();
  quad(gg, [-R, -0.02, -R], [R, -0.02, -R], [R, -0.02, R], [-R, -0.02, R], 0, 1, 0,
       [-R / 8, -R / 8], [R / 8, -R / 8], [R / 8, R / 8], [-R / 8, R / 8]);
  meshFrom(gg, makeMat(textures.yard, 6, true));"""
new_ground = """  // земля: сетка по рельефу (шаг 40 м), с запасом за границы
  const R = 6000, GS = 40, gg = newG();
  for (let x = -R; x < R; x += GS){
    for (let z = -R; z < R; z += GS){
      const x1 = x + GS, z1 = z + GS;
      const h00 = TER.get(x, z) - 0.02, h10 = TER.get(x1, z) - 0.02;
      const h01 = TER.get(x, z1) - 0.02, h11 = TER.get(x1, z1) - 0.02;
      quad(gg, [x, h00, z], [x1, h10, z], [x1, h11, z1], [x, h01, z1], 0, 1, 0,
           [x/8, z/8], [x1/8, z/8], [x1/8, z1/8], [x/8, z1/8]);
    }
  }
  meshFrom(gg, makeMat(textures.yard, 6, true));"""
assert old_ground in html
html = html.replace(old_ground, new_ground, 1)

# ============ 6. крыши на рельефе ============
html = html.replace("""    const H = b.lv * CFG.floorH;
    const tri = triangulate(b.P);""",
"""    const H = b.lv * CFG.floorH;
    let bx0=1e9,bx1=-1e9,bz0=1e9,bz1=-1e9;
    for (let q=0;q<b.P.length;q+=2){
      bx0=Math.min(bx0,b.P[q]); bx1=Math.max(bx1,b.P[q]);
      bz0=Math.min(bz0,b.P[q+1]); bz1=Math.max(bz1,b.P[q+1]);
    }
    const base = TER.minRect(bx0,bz0,bx1,bz1) - 0.35 + CFG.floorH;
    const tri = triangulate(b.P);""", 1)

html = html.replace("""        g.p.push(b.P[p*2], H, b.P[p*2+1]);
        g.n.push(0, 1, 0);
        g.uv.push(b.P[p*2] / 8, b.P[p*2+1] / 8);""",
"""        g.p.push(b.P[p*2], base + H - CFG.floorH, b.P[p*2+1]);
        g.n.push(0, 1, 0);
        g.uv.push(b.P[p*2] / 8, b.P[p*2+1] / 8);""", 1)

# ============ 7. озеро на уровне воды ============
html = html.replace("""        wg.p.push(x, 0.010, z); wg.n.push(0, 1, 0); wg.uv.push(x / 9, z / 9);""",
"""        wg.p.push(x, WATER_Y, z); wg.n.push(0, 1, 0); wg.uv.push(x / 9, z / 9);""", 1)

# вычислить уровень воды до построения меша
html = html.replace("""  // ---- озеро ----
  const wg = newG();""",
"""  // ---- озеро ----
  if (city.w && city.w.length){
    // уровень воды = минимум по кромке озера (берег), не по дну
    let mn = 1e9, sum = 0, cnt = 0;
    for (const P of city.w)
      for (let q = 0; q < P.length; q += 2){
        const v = TER.get(P[q], P[q+1]);
        if (v < mn) mn = v;
        sum += v; cnt++;
      }
    // берег чуть выше дна; ставим воду на минимум кромки, чтобы не торчала
    WATER_Y = mn - 0.15;
    console.log('уровень воды:', WATER_Y.toFixed(1), '| кромка min', mn.toFixed(1), 'сред', (sum/cnt).toFixed(1));
  }
  const wg = newG();""", 1)

# ============ 8. лес: спрайты по чанкам ============
forest_js = r"""
// ===================== ЛЕС (спрайты) =====================
// атлас 4x3: ряд 0 сосна, ряд 1 лиственница, ряд 2 берёза
function makeTreeAtlas(){
  const S = 64, W = S*4, H = S*3;
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
  const c = cv.getContext('2d');
  c.clearRect(0, 0, W, H);
  const rng = mulberry32(90210);
  const px = (x, y, w, h, col, a) => {
    c.globalAlpha = a === undefined ? 1 : a;
    c.fillStyle = col; c.fillRect(x|0, y|0, w, h); c.globalAlpha = 1;
  };
  function conifer(ox, oy, baseCol, darkCol, tipCol, h, wid){
    px(ox + S/2 - 2, oy + h - 13, 4, 13, '#3a2c20');
    const top = oy + 3, tiers = 7;
    for (let i = 0; i < tiers; i++){
      const t = i / tiers;
      const y = top + t * (h - 18);
      const w = wid * (0.26 + 0.74 * t);
      for (let k = 0; k < 4; k++){
        const seg = w * (1 - 0.20*k);
        px(ox + S/2 - seg/2 + (rng()-0.5)*2, y + k*2, seg, 4, k < 2 ? darkCol : baseCol);
      }
      px(ox + S/2 - w*0.16, y, w*0.18, 2, tipCol);
    }
    px(ox + S/2 - 1, oy + 1, 3, 5, tipCol);
  }
  function birch(ox, oy, h){
    const tx = ox + S/2;
    px(tx - 2, oy + h*0.40, 4, h*0.60, '#e8e6df');
    for (let i = 0; i < 6; i++)
      px(tx - 2 + rng()*3, oy + h*0.44 + rng()*h*0.5, 2 + rng()*2, 1, '#26241f');
    const ccy = oy + h*0.28;
    for (let i = 0; i < 60; i++){
      const a = rng()*Math.PI*2, r = Math.pow(rng(),0.6)*(S*0.31);
      const x = tx + Math.cos(a)*r, y = ccy + Math.sin(a)*r*0.72;
      const g = rng();
      px(x, y, 2 + rng()*3, 2 + rng()*2, g < 0.30 ? '#4f6b34' : (g < 0.72 ? '#69854a' : '#87a862'));
    }
    for (let i = 0; i < 4; i++){
      const a = -Math.PI/2 + (rng()-0.5)*2.0;
      for (let k = 0; k < S*0.13; k += 2) px(tx + Math.cos(a)*k, ccy + Math.sin(a)*k, 2, 1, '#5d4a34', 0.8);
    }
  }
  conifer(0*S, 0, '#2f4a2c', '#1e3320', '#4a6b3f', S-4, S*0.60);
  conifer(1*S, 0, '#354f30', '#22371f', '#517344', S-2, S*0.53);
  conifer(2*S, 0, '#2b4529', '#1a2e1c', '#42603a', S-8, S*0.66);
  conifer(3*S, 0, '#31502e', '#1f3421', '#4c7040', S-6, S*0.56);
  conifer(0*S, S, '#4a6134', '#33471f', '#6d8a4a', S-6, S*0.50);
  conifer(1*S, S, '#516a38', '#3a5024', '#789652', S-4, S*0.56);
  conifer(2*S, S, '#455c30', '#2e421c', '#668247', S-8, S*0.48);
  conifer(3*S, S, '#4d6636', '#364a20', '#729050', S-5, S*0.53);
  birch(0*S, 2*S, S-6); birch(1*S, 2*S, S-2);
  birch(2*S, 2*S, S-10); birch(3*S, 2*S, S-4);
  const g2 = c.createLinearGradient(0, 0, 0, H);
  g2.addColorStop(0, 'rgba(0,0,0,0)'); g2.addColorStop(1, 'rgba(0,0,0,0.20)');
  c.globalCompositeOperation = 'source-atop';
  c.fillStyle = g2; c.fillRect(0, 0, W, H);
  c.globalCompositeOperation = 'source-over';
  const t = new THREE.CanvasTexture(cv);
  t.magFilter = THREE.NearestFilter;
  t.minFilter = THREE.NearestMipmapNearestFilter;
  t.anisotropy = 1;
  return t;
}

// шейдер для спрайтов: без атрибута normal, освещение постоянное
const VS_TREE = `
uniform vec2 uSnap;
varying vec2 vUv; varying float vLight; varying float vDepth;
void main(){
  vUv = uv;
  vLight = 0.86;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vDepth = -mv.z;
  vec4 clip = projectionMatrix * mv;
  gl_Position = clip;
}`;

function buildForest(){
  const tex = makeTreeAtlas();
  const mat = new THREE.ShaderMaterial({
    uniforms: Object.assign({ map: { value: tex } }, shared),
    vertexShader: VS_TREE, fragmentShader: FS, side: THREE.DoubleSide
  });
  let made = 0;
  for (const ch of FOREST.ch){
    const bin = atob(ch.d);
    const n = ch.n;
    const dv = new DataView(new ArrayBuffer(bin.length));
    for (let i = 0; i < bin.length; i++) dv.setUint8(i, bin.charCodeAt(i));
    const rnd = mulberry32(ch.cx * 7919 + ch.cz * 104729);

    // 2 плоскости x 2 треугольника x 3 вершины = 12 вершин на дерево
    const NV = n * 12;
    const P = new Float32Array(NV * 3);
    const U = new Float32Array(NV * 2);
    let o = 0, uo = 0;

    for (let i = 0; i < n; i++){
      const x = (ch.minx + dv.getUint16(i*2)) * 0.1;
      const z = (ch.minz + dv.getUint16((n + i)*2)) * 0.1;
      const species = dv.getUint8(n*4 + i);
      const y = TER.get(x, z) - 0.3;
      const sc = 0.85 + rnd() * 0.55;
      const h = (species === 2 ? 10.5 : 15.0) * sc;
      const w = h * (species === 2 ? 0.66 : 0.48);
      const rot = rnd() * Math.PI;
      const col = (rnd() * 4) | 0;
      const u0 = col / 4, u1 = (col + 1) / 4;
      const v1 = 1 - species / 3, v0 = 1 - (species + 1) / 3;
      const hw = w / 2;

      for (let k = 0; k < 2; k++){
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
        P[o++]=x1; P[o++]=y+h;  P[o++]=z1;
        U[uo++]=u0; U[uo++]=v0;  U[uo++]=u1; U[uo++]=v0;  U[uo++]=u1; U[uo++]=v1;
        U[uo++]=u0; U[uo++]=v0;  U[uo++]=u1; U[uo++]=v1;  U[uo++]=u0; U[uo++]=v1;
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(P, 3));
    geo.setAttribute('uv',       new THREE.BufferAttribute(U, 2));
    geo.computeBoundingSphere();
    const m = new THREE.Mesh(geo, mat);
    m.frustumCulled = true;
    scene.add(m);
    made += n;
  }
  console.log('лес:', made, 'деревьев, чанков', FOREST.ch.length);
}
"""
anchor_taiga = 'function buildTaiga(){'
assert anchor_taiga in html
html = html.replace(anchor_taiga, forest_js + '\n' + anchor_taiga, 1)

# вызов леса вместо старой тайги
html = html.replace("""  buildStatue();
  buildTaiga();""", """  buildStatue();
  buildForest();""", 1)

# ============ 9. статуя на рельефе ============
html = html.replace("""    if (m){ m.position.set(STATUE.x, 0, STATUE.z); m.scale.setScalar(STATUE.scale); }""",
"""    if (m){ m.position.set(STATUE.x, TER.get(STATUE.x, STATUE.z) - 0.4, STATUE.z); m.scale.setScalar(STATUE.scale); }""", 1)

# ============ 10. физика: земля по рельефу ============
html = html.replace("""  p.vy -= CFG.gravity * h; p.y += p.vy * h;
  if (p.y <= 0){ p.y = 0; p.vy = 0; p.onGround = true; } else p.onGround = false;""",
"""  p.vy -= CFG.gravity * h; p.y += p.vy * h;
  const gy = TER.get(p.x, p.z);
  if (p.y <= gy){ p.y = gy; p.vy = 0; p.onGround = true; } else p.onGround = false;""", 1)

# ============ 11. вода на уровне ============
# WATER_Y = средний уровень озера. Найдём минимум рельефа вокруг озера.
# проще: уровень берём из первой точки озера
html = html.replace("""      const tri = triangulate(P);
      for (let q = 0; q < tri.length; q++){
        const k = tri[q], x = P[k*2], z = P[k*2+1];""",
"""      const tri = triangulate(P);
      for (let q = 0; q < tri.length; q++){
        const k = tri[q], x = P[k*2], z = P[k*2+1];""", 1)

# ============ 12. спавны ============
m = re.search(r"SPAWNS = \{.*?\n\};", html, re.S)
assert m
new_spawns = """SPAWNS = {
  old:  { x: %(ox).1f, z: %(oz).1f, yaw: %(oyaw).4f, label: 'улица Ленина' },
  len:  { x: %(lx).1f, z: %(lz).1f, yaw: %(lyaw).4f, label: 'улица 60 лет ВЛКСМ, 24' },
  lake: { x: %(kx).1f, z: %(kz).1f, yaw: %(kyaw).4f, label: 'берег озера Городское' }
};""" % {
  'ox': SP['old']['x'], 'oz': SP['old']['z'], 'oyaw': SP['old']['yaw'],
  'lx': SP['len']['x'], 'lz': SP['len']['z'], 'lyaw': SP['len']['yaw'],
  'kx': SP['lake']['x'], 'kz': SP['lake']['z'], 'kyaw': SP['lake']['yaw'],
}
html = html[:m.start()] + new_spawns + html[m.end():]

# respawn: ставить на рельеф
html = html.replace("""  Object.assign(player, { x: s.x, z: s.z, y: 0, vx: 0, vy: 0, vz: 0, yaw: s.yaw, pitch: 0, onGround: true });""",
"""  const gy = TER.get(s.x, s.z);
  Object.assign(player, { x: s.x, z: s.z, y: gy, vx: 0, vy: 0, vz: 0, yaw: s.yaw, pitch: 0, onGround: true });""", 1)

# STATUE константы
old_st = re.search(r"const STATUE = \{[^}]*\};\s*//[^\n]*\nconst STATUE_BOX = \{[^}]*\};", html)
assert old_st
html = html[:old_st.start()] + (
  "const STATUE = { x: %.1f, z: %.1f, scale: 4 };   // перед ДК, ул. Ленина 23\n"
  "const STATUE_BOX = { x: %.1f, z: %.1f, hx: 3.2, hz: 3.2, h: 4.8 };"
) % (STATUE['x'], STATUE['z'], STATUE['x'], STATUE['z']) + html[old_st.end():]

# меню: третья кнопка
html = html.replace("""    <div class="pick" data-spawn="len">
      <span class="t">Ленинградский</span>
      <span class="d">улица 60 лет ВЛКСМ, 24</span>
    </div>""",
"""    <div class="pick" data-spawn="len">
      <span class="t">Ленинградский</span>
      <span class="d">улица 60 лет ВЛКСМ, 24</span>
    </div>
    <div class="pick" data-spawn="lake">
      <span class="t">Берег озера</span>
      <span class="d">озеро Городское</span>
    </div>""", 1)

# версия
html = html.replace('v1.1.203', 'v1.1.204')

os.makedirs('/home/user/build', exist_ok=True)
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6, 2), 'MB')
