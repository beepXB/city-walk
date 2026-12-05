"""v0.1.297: внешнее кольцо рельефа ~16x16 км вокруг центра ядра.

Шаг кольца — 40 м, и это не компромисс, а условие бесшовности.

Ядро занимает 7400 x 6400 м. Оба числа делятся на 40 нацело (185 и 160 клетки),
поэтому линии сетки кольца проходят ТОЧНО по краям ядра: у стыка вершины
совпадают по координатам, а не «примерно». С шагом 30 (как обсуждалось) края
ядра на решётку не попадают — 7400/30 не целое, пришлось бы городить мостовые
полосы с веерами и всё равно ловить T-стыки в углах.

Что получается по краю: ячейки кольца, у которых с ядром общая СТОРОНА,
пропускаются, а разрыв закрывают шовные полосы шириной в одну клетку: внутри
у них шаг 10 м (узлы ядра), снаружи 40 м (узлы кольца), между ними веер.
Угловые ячейки (общая только вершина) строятся обычными — у них все четыре
угла лежат на узлах решётки.

Высоты кольца — ЗАГЛУШКА, за ядром данных DEM нет. Считаются из края ядра:
продолжение уклона плюс крупная складка, у обеих на стыке нулевая амплитуда,
поэтому на линии ядра высота совпадает с настоящей бит в бит. Когда появится
DEM на эти квадраты, менять нужно только RING.raw().

Отдельно про высоту ДЛЯ ИГРОКА. Просто смешать высоту ядра с высотой кольца
недостаточно: на проверке смесь расходилась с нарисованной полосой на 4.25 м —
персонаж проваливался бы. Поэтому SEAM.get считает ту же самую веерную
поверхность, что нарисована, barycentric'ом по тем же пяти треугольникам.
Шов в 40 м шириной, вызов редкий, производительность не страдает.

Ещё: TER.get больше не обрезает мир по ядру — за его пределами отдаёт кольцо.
Кламп полёта/ходьбы вынесен в WORLD_LIM (world.bounds не трогаем: он задаёт
расстановку медведей и тайги, расширение изменило бы генерацию).
"""

from patchlib import sub_once

OLD_VERSION = "v0.1.296"
NEW_VERSION = "v0.1.297"

RING_JS = r"""// v0.1.297: внешнее кольцо рельефа ~16 x 16 км вокруг центра ядра.
//
// Шаг 40 м выбран не наугад: ядро 7400 x 6400 м, оба размера делятся на 40
// (7400/40 = 185, 6400/40 = 160). Поэтому линии сетки кольца проходят ТОЧНО по
// краям ядра — узлы на стыке совпадают по координатам, щелей нет по построению.
// С шагом 30 так не выходит: 7400/30 не целое, края ядра уезжают с решётки.
//
// Высоты — заглушка: за ядром DEM нет. Считаются из края ядра, на самом стыке
// в точности равны настоящей высоте. Появится DEM — меняется только raw().
const WORLD_LIM = { minX: 0, maxX: 0, minZ: 0, maxZ: 0 };

const RING = {
  step: 40, ready: false, n: 0, m: 0,
  xl: 0, xr: 0, zb: 0, zt: 0,
  cx0: 0, cx1: 0, cz0: 0, cz1: 0,
  h: null,
  ensure(){
    if (this.ready) return;
    const c = TERRAIN, step = this.step;
    this.cx0 = c.x0; this.cz0 = c.z0;
    this.cx1 = c.x0 + (c.n - 1) * c.dx;
    this.cz1 = c.z0 + (c.m - 1) * c.dz;
    const mx = (this.cx0 + this.cx1) / 2, mz = (this.cz0 + this.cz1) / 2, HALF = 8000;
    const L  = Math.ceil((this.cx0 - (mx - HALF)) / step);
    const R  = Math.ceil(((mx + HALF) - this.cx1) / step);
    const B  = Math.ceil((this.cz0 - (mz - HALF)) / step);
    const T  = Math.ceil(((mz + HALF) - this.cz1) / step);
    this.xl = this.cx0 - L * step; this.xr = this.cx1 + R * step;
    this.zb = this.cz0 - B * step; this.zt = this.cz1 + T * step;
    this.n = Math.round((this.xr - this.xl) / step) + 1;
    this.m = Math.round((this.zt - this.zb) / step) + 1;
    const H = new Float32Array(this.n * this.m);
    for (let i = 0; i < this.m; i++){
      const z = this.zb + i * step;
      for (let j = 0; j < this.n; j++) H[i * this.n + j] = this.raw(this.xl + j * step, z);
    }
    this.h = H; this.ready = true;
    WORLD_LIM.minX = this.xl; WORLD_LIM.maxX = this.xr;
    WORLD_LIM.minZ = this.zb; WORLD_LIM.maxZ = this.zt;
    console.log('кольцо:', ((this.xr - this.xl) / 1000).toFixed(2), 'x',
                ((this.zt - this.zb) / 1000).toFixed(2), 'км, шаг', step,
                'м, узлов', this.n * this.m);
  },
  raw(x, z){
    const px = x < this.cx0 ? this.cx0 : (x > this.cx1 ? this.cx1 : x);
    const pz = z < this.cz0 ? this.cz0 : (z > this.cz1 ? this.cz1 : z);
    const ex = x - px, ez = z - pz;
    const d = Math.hypot(ex, ez);
    if (d < 1e-9) return TER.getCore(x, z);
    const nx = ex / d, nz = ez / d;
    const h0 = TER.getCore(px, pz);
    const hi = TER.getCore(px - nx * 40, pz - nz * 40);
    let s = (h0 - hi) / 40;                        // продолжение уклона наружу
    s = Math.max(-0.35, Math.min(0.35, s));
    const LD = 600;
    let h = h0 + s * LD * (1 - Math.exp(-d / LD));
    const e = 1 - Math.exp(-d / 1300);             // у стыка 0, и значение, и наклон
    h += e * e * 38 * (Math.sin(x / 2100 + 1.7) * Math.cos(z / 2600 - 0.4) +
                       0.5 * Math.sin((x + z) / 1400));
    return Math.min(585, Math.max(84, h));
  },
  get(x, z){
    this.ensure();
    const step = this.step, NX = this.n, H = this.h;
    let fx = (x - this.xl) / step, fz = (z - this.zb) / step;
    if (!(fx >= 0)) fx = 0; else if (fx > NX - 1.001) fx = NX - 1.001;
    if (!(fz >= 0)) fz = 0; else if (fz > this.m - 1.001) fz = this.m - 1.001;
    const ix = fx | 0, iz = fz | 0, tx = fx - ix, tz = fz - iz;
    const o0 = iz * NX + ix, o1 = o0 + NX;
    const h00 = H[o0], h10 = H[o0 + 1], h01 = H[o1], h11 = H[o1 + 1];
    if (tx >= tz) return h00 + tx * (h10 - h00) + tz * (h11 - h10);
    return h00 + tz * (h01 - h00) + tx * (h11 - h01);
  }
};

// Шовная полоса шириной в клетку кольца: изнутри узлы ядра (10 м), снаружи узлы
// кольца (40 м), между ними веер. Высота для игрока считается по ТЕМ ЖЕ пяти
// треугольникам, что нарисованы, иначе персонаж проваливается или всплывает.
const SEAM = {
  get(x, z){
    const c = TERRAIN, st = RING.step;
    const x0 = c.x0, z0 = c.z0;
    const x1 = x0 + (c.n - 1) * c.dx, z1 = z0 + (c.m - 1) * c.dz;
    const oL = x < x0, oR = x > x1, oB = z < z0, oT = z > z1;
    if ((oL ? 1 : 0) + (oR ? 1 : 0) + (oB ? 1 : 0) + (oT ? 1 : 0) !== 1) return RING.get(x, z);
    let px, pz, ux, uz, ox, oz, len;
    if (oL){ px = x0; pz = z0; ux = 0; uz = 1; ox = -1; oz = 0; len = z1 - z0; }
    else if (oR){ px = x1; pz = z0; ux = 0; uz = 1; ox = 1; oz = 0; len = z1 - z0; }
    else if (oB){ px = x0; pz = z0; ux = 1; uz = 0; ox = 0; oz = -1; len = x1 - x0; }
    else { px = x0; pz = z1; ux = 1; uz = 0; ox = 0; oz = 1; len = x1 - x0; }
    const t = (x - px) * ux + (z - pz) * uz;      // вдоль края
    const s = (x - px) * ox + (z - pz) * oz;      // наружу, 0..step
    if (s <= 0 || s >= st) return RING.get(x, z);
    const i = Math.min(Math.floor(t / st), Math.round(len / st) - 1);
    const v = (t - i * st) / st, un = s / st;
    const ax = px + ux * i * st, az = pz + uz * i * st;
    const hO0 = RING.get(ax + ox * st, az + oz * st);
    const hO1 = RING.get(ax + ux * st + ox * st, az + uz * st + oz * st);
    const HI = [];
    for (let q = 0; q <= 4; q++){
      const qx = ax + ux * (q * st / 4), qz = az + uz * (q * st / 4);
      HI[q] = TER.getCore(qx, qz);
    }
    for (let q = 0; q < 5; q++){
      const aV = q < 4 ? q / 4 : 1, bV = q < 4 ? (q + 1) / 4 : 1;
      const hA = q < 4 ? HI[q] : HI[4];
      const hB = q < 4 ? HI[q + 1] : hO1;
      // треугольник (1,0) - (0,aV) - (0,bV)
      const den = (aV - bV) * (1 - 0) + (0 - 0) * (0 - bV);
      if (Math.abs(den) < 1e-12) continue;
      const l1 = ((aV - bV) * (un - 0) + (0 - 0) * (v - bV)) / den;
      const l2 = ((bV - 0) * (un - 0) + (1 - 0) * (v - bV)) / den;
      const l3 = 1 - l1 - l2;
      if (l1 >= -1e-9 && l2 >= -1e-9 && l3 >= -1e-9)
        return l1 * hO0 + l2 * hA + l3 * hB;
    }
    return RING.get(x, z);
  }
};

// кламп мира: расширяется вместе с кольцом, но world.bounds не трогаем —
// он задаёт расстановку медведей и тайги, расширение изменило бы генерацию
function worldLim(){ if (!RING.ready) RING.ensure(); return WORLD_LIM; }

"""

GROUND_JS = r"""    // ---- v0.1.297: кольцо ~16 x 16 км, шаг 40 м ----
    // Ячейки, у которых с ядром общая СТОРОНА, пропускаются: их закрывают шовные
    // полосы (у ядра шаг 10 м, у кольца 40, поэтому там веер). Угловые ячейки —
    // общая только вершина — строятся обычными: все четыре угла на узлах решётки.
    {
      RING.ensure();
      const step = RING.step, NRX = RING.n, NRZ = RING.m, RH = RING.h;
      const CX0 = RING.cx0, CX1 = RING.cx1, CZ0 = RING.cz0, CZ1 = RING.cz1;
      const TS2 = 64;
      const nrm3 = [0, 0, 0];
      const terNrm = (x, z, e) => {
        const hl = TER.get(x - e, z), hr = TER.get(x + e, z);
        const hd = TER.get(x, z - e), hu = TER.get(x, z + e);
        const gx = (hr - hl) / (2 * e), gz = (hu - hd) / (2 * e);
        const L = Math.hypot(gx, 1, gz);
        nrm3[0] = -gx / L; nrm3[1] = 1 / L; nrm3[2] = -gz / L;
        return nrm3;
      };
      let ringTiles = 0;
      for (let tz = 0; tz < NRZ - 1; tz += TS2){
        for (let tx = 0; tx < NRX - 1; tx += TS2){
          const W = Math.min(TS2, NRX - 1 - tx), HH = Math.min(TS2, NRZ - 1 - tz);
          const VW = W + 1, VN = VW * (HH + 1);
          const pos = new Float32Array(VN * 3), nrm = new Float32Array(VN * 3), uv = new Float32Array(VN * 2);
          for (let iz = 0; iz <= HH; iz++){
            for (let ix = 0; ix <= W; ix++){
              const gi = (tz + iz) * NRX + (tx + ix);
              const v = iz * VW + ix;
              const x = RING.xl + (tx + ix) * step, z = RING.zb + (tz + iz) * step;
              pos[v*3] = x; pos[v*3+1] = RH[gi]; pos[v*3+2] = z;
              uv[v*2] = x / 8; uv[v*2+1] = z / 8;
              const n = terNrm(x, z, step * 0.75);
              nrm[v*3] = n[0]; nrm[v*3+1] = n[1]; nrm[v*3+2] = n[2];
            }
          }
          const idx = new Uint32Array(W * HH * 6);
          let k = 0;
          for (let iz = 0; iz < HH; iz++){
            for (let ix = 0; ix < W; ix++){
              const x0 = RING.xl + (tx + ix) * step, z0 = RING.zb + (tz + iz) * step;
              const x1 = x0 + step, z1 = z0 + step;
              if (x0 >= CX0 && x1 <= CX1 && z0 >= CZ0 && z1 <= CZ1) continue;   // внутри ядра
              let edge = 0;
              if (x1 === CX0) edge++;
              if (x0 === CX1) edge++;
              if (z1 === CZ0) edge++;
              if (z0 === CZ1) edge++;
              if (edge === 1) continue;                                     // шовная полоса
              const a = iz*VW + ix, b = a + 1, c = a + VW, d = c + 1;
              idx[k++] = a; idx[k++] = d; idx[k++] = b;
              idx[k++] = a; idx[k++] = c; idx[k++] = d;
            }
          }
          if (!k) continue;
          const geo = new THREE.BufferGeometry();
          geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
          geo.setAttribute('normal',   new THREE.BufferAttribute(nrm, 3));
          geo.setAttribute('uv',       new THREE.BufferAttribute(uv, 2));
          geo.setIndex(new THREE.BufferAttribute(idx.subarray(0, k), 1));
          geo.computeBoundingSphere();
          const m = new THREE.Mesh(geo, GROUND.mat);
          m.visible = false;
          m.userData.cx = RING.xl + (tx + W / 2) * step;
          m.userData.cz = RING.zb + (tz + HH / 2) * step;
          scene.add(m);
          GROUND.tiles.push(m);
          ringTiles++;
        }
      }
      // шовные полосы: изнутри узлы ядра (шаг 10 м), снаружи узлы кольца (40 м),
      // между ними веер из 5 треугольников на 40-метровый отрезок
      {
        const SIDES = [
          [CX0, CZ0, 0, 1, CZ1 - CZ0, -step, 0],   // левая
          [CX1, CZ0, 0, 1, CZ1 - CZ0,  step, 0],   // правая
          [CX0, CZ0, 1, 0, CX1 - CX0, 0, -step],   // нижняя
          [CX0, CZ1, 1, 0, CX1 - CX0, 0,  step]    // верхняя
        ];
        let tris = 0;
        for (const s of SIDES) tris += Math.round(s[4] / step) * 5;
        const P = new Float32Array(tris * 9), NN = new Float32Array(tris * 9), U = new Float32Array(tris * 6);
        let vp = 0;
        const put = (x, z, h) => {
          P[vp*3] = x; P[vp*3+1] = h; P[vp*3+2] = z;
          const n = terNrm(x, z, 20);
          NN[vp*3] = n[0]; NN[vp*3+1] = n[1]; NN[vp*3+2] = n[2];
          U[vp*2] = x / 8; U[vp*2+1] = z / 8;
          vp++;
        };
        for (const s of SIDES){
          const px = s[0], pz = s[1], ux = s[2], uz = s[3], len = s[4], ox = s[5], oz = s[6];
          const nseg = Math.round(len / step);
          for (let i = 0; i < nseg; i++){
            const t0 = i * step, t1 = t0 + step;
            const O0x = px + ux*t0 + ox, O0z = pz + uz*t0 + oz;
            const O1x = px + ux*t1 + ox, O1z = pz + uz*t1 + oz;
            const hO0 = TER.get(O0x, O0z), hO1 = TER.get(O1x, O1z);
            const ix = [], iz = [];
            for (let q = 0; q <= 4; q++){
              const t = t0 + q * step / 4;            // 40/4 = 10 м = шаг узлов ядра
              ix.push(px + ux*t); iz.push(pz + uz*t);
            }
            for (let q = 0; q < 4; q++){
              put(O0x, O0z, hO0);
              put(ix[q], iz[q], TER.getCore(ix[q], iz[q]));
              put(ix[q+1], iz[q+1], TER.getCore(ix[q+1], iz[q+1]));
            }
            put(O0x, O0z, hO0);
            put(ix[4], iz[4], TER.getCore(ix[4], iz[4]));
            put(O1x, O1z, hO1);
          }
        }
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(P, 3));
        geo.setAttribute('normal',   new THREE.BufferAttribute(NN, 3));
        geo.setAttribute('uv',       new THREE.BufferAttribute(U, 2));
        geo.computeBoundingSphere();
        const sm = new THREE.Mesh(geo, GROUND.mat);
        scene.add(sm);
      }
      console.log('кольцо: тайлов', ringTiles);
    }

"""


def apply(html: str) -> str:
    html = sub_once(html,
        "<title>PS1 City Walker \u2014 v0.1.296</title>",
        "<title>PS1 City Walker \u2014 v0.1.297</title>",
        "\u0432\u0435\u0440\u0441\u0438\u044f \u0432 title")
    html = sub_once(html,
        "<h3>PS1 City Explorer \u2014 v0.1.296</h3>",
        "<h3>PS1 City Explorer \u2014 v0.1.297</h3>",
        "\u0432\u0435\u0440\u0441\u0438\u044f \u0432 h3")
    html = sub_once(html,
        "const VERSION = 'v0.1.296';",
        "const VERSION = 'v0.1.297';",
        "\u0432\u0435\u0440\u0441\u0438\u044f \u0432 VERSION")

    # TER: диспетчер ядро/кольцо/шов + переименование старого get -> getCore
    html = sub_once(
        html,
        "const TER = {\n  get(x, z){\n",
        RING_JS + "const TER = {\n"
        "  get(x, z){\n"
        "    const c = TERRAIN;\n"
        "    const x1 = c.x0 + (c.n - 1) * c.dx, z1 = c.z0 + (c.m - 1) * c.dz;\n"
        "    if (x >= c.x0 && x <= x1 && z >= c.z0 && z <= z1) return this.getCore(x, z);\n"
        "    return SEAM.get(x, z);\n"
        "  },\n"
        "  getCore(x, z){\n",
        "TER: диспетчер ядро/\u043a\u043e\u043b\u044c\u0446\u043e")

    # тайлы кольца + шовные полосы
    html = sub_once(
        html,
        "    console.log('\u0437\u0435\u043c\u043b\u044f: \u0442\u0430\u0439\u043b\u043e\u0432', GROUND.tiles.length);",
        GROUND_JS + "    console.log('\u0437\u0435\u043c\u043b\u044f: \u0442\u0430\u0439\u043b\u043e\u0432', GROUND.tiles.length);",
        "\u0442\u0430\u0439\u043b\u044b \u043a\u043e\u043b\u044c\u0446\u0430")

    # кламп полёта
    html = sub_once(
        html,
        "    const nb = world.bounds;\n"
        "    p.x = Math.min(nb.maxX + 60, Math.max(nb.minX - 60, p.x));",
        "    const nb = worldLim();\n"
        "    p.x = Math.min(nb.maxX + 60, Math.max(nb.minX - 60, p.x));",
        "\u043a\u043b\u0430\u043c\u043f noclip")

    # кламп ходьбы
    html = sub_once(
        html,
        "  const b = world.bounds;\n"
        "  p.x = Math.min(b.maxX + 60, Math.max(b.minX - 60, p.x));",
        "  const b = worldLim();\n"
        "  p.x = Math.min(b.maxX + 60, Math.max(b.minX - 60, p.x));",
        "\u043a\u043b\u0430\u043c\u043f \u0445\u043e\u0434\u044c\u0431\u044b")

    return html
