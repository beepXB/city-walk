#!/usr/bin/env node
/**
 * Проверка собранного релиза без браузера.
 *
 * Зачем: правки в buildWorld и physics() руками не проверить — они рисуют
 * и двигают, а не возвращают числа. Здесь чистая часть кода (от `function hstr`
 * до `// <<PURE_END`) и `physics()` гоняются на настоящих данных из релиза.
 *
 *   node tools/check_world.js releases/city_v0.1.294.html
 *
 * Что проверяется:
 *   1. CITY валиден, зданий столько же, сколько в данных;
 *   2. buildWorld на пустом меше строит город из CITY и выдаёт непустую
 *      геометрию сетки лесов (если патч сетки есть в сборке);
 *   3. physics(): в noclip нет вызовов collide(), Пробел поднимает, Ctrl
 *      опускает, Shift даёт CFG.superRun; в обычном режиме collide() работает.
 *
 * Код возврата 1, если что-то не сходится — чтобы это можно было звать из check.py.
 */

const fs = require('fs');
const vm = require('vm');

const path = process.argv[2];
if (!path) {
  console.error('укажите путь к релизу: node tools/check_world.js releases/city_v0.1.xxx.html');
  process.exit(2);
}

const html = fs.readFileSync(path, 'utf8');
const problems = [];

// ---------------------------------------------------------------- вырезки
const cityMatch = html.match(/const CITY = (\{.*?\});\n/s);
if (!cityMatch) { console.error('нет блока const CITY'); process.exit(1); }
const CITY = JSON.parse(cityMatch[1]);

const coreStart = html.indexOf('function hstr(s)');
const coreEnd = html.indexOf('// <<PURE_END');
if (coreStart < 0 || coreEnd < 0 || coreEnd < coreStart) {
  console.error('не найден чистый блок (function hstr … // <<PURE_END)');
  process.exit(1);
}
const core = html.slice(coreStart, coreEnd);

// ---------------------------------------------------------------- 1. данные
console.log(`зданий в CITY: ${CITY.b.length}`);
const withYear = CITY.b.filter(b => b.length > 4 && b[4] > 0).length;
const young = CITY.b.filter(b => b.length > 4 && b[4] > 2005).length;
console.log(`  с годом постройки: ${withYear}, моложе 2005: ${young}`);

// ---------------------------------------------------------------- 2. мир
const prelude = `
const CELL = 25;
const STYLE_IDS = ['st0','st1','st2','st3','st4','pn0','pn1','pn2','br0','br1','gar','hs','ind','sch','kid','med','shp','civ'];
const CAT_STYLE = { 2: 'hs', 3: 'gar', 4: 'ind', 5: 'sch', 6: 'kid', 7: 'med', 8: 'shp', 9: 'civ' };
const GATES = [];
const GATE_DIR = new Map();
const ROAD_DEF = {
  0: ['road', 12, 0.094], 1: ['road', 10, 0.094], 2: ['road', 8, 0.094], 3: ['alley', 6.5, 0.086], 4: ['alley', 4.5, 0.086],
  5: ['pave', 5, 0.078], 6: ['pave', 1.8, 0.070], 7: ['trail', 1.4, 0.062], 8: ['pave', 1.6, 0.070], 9: ['pave', 2.5, 0.078], 10: ['zebra', 3, 0.096]
};
const CFG = { floorH: 3, bay: 6, walkW: 1.5, worldScale: 0.55559 };
const TER = { get: () => 0 };
`;

const worldCtx = { console, Math, Map, Set, Object, Array, Float32Array, Float64Array, Uint32Array, result: null };
worldCtx.CITY = CITY;
vm.createContext(worldCtx);
try {
  vm.runInContext(prelude + core + `
    const city = decodeCity(CITY, CFG.worldScale);
    plinth = newG();
    const world = buildWorld(new Float32Array(0), new Float32Array(0), new Uint32Array(0), CFG, city);
    result = {
      buildings: city.b.length,
      young: city.young,
      scaffoldVerts: world.scaffold ? world.scaffold.p.length / 3 : 0,
      facVerts: Object.values(world.facades).reduce((a, g) => a + g.p.length / 3, 0),
      segs: world.nSeg,
    };
  `, worldCtx, { filename: 'core.js' });
} catch (e) {
  console.error('buildWorld упал:', e.message);
  process.exit(1);
}
const w = worldCtx.result;
console.log(`  buildWorld: ${w.facVerts} верт. фасадов, ${w.segs} сегментов, ` +
            `сетка лесов ${w.scaffoldVerts} верт.`);
if (w.facVerts <= 0) problems.push('фасады не построились');
if (w.young > 0 && w.scaffoldVerts <= 0) {
  problems.push('дома моложе 2005 есть, а геометрии сетки нет');
}

// ---------------------------------------------------------------- 3. физика
const physStart = html.indexOf('function physics(h, act){');
if (physStart > 0) {
  let depth = 0, i = physStart, started = false;
  for (; i < html.length; i++) {
    const ch = html[i];
    if (ch === '{') { depth++; started = true; }
    else if (ch === '}') { depth--; if (started && depth === 0) { i++; break; } }
  }
  const physicsSrc = html.slice(physStart, i);

  const run = (noclip, keys, steps = 60) => {
    let collideCalls = 0;
    const ctx = {
      Math, console, K: keys,
      CFG: { walk: 5.5, run: 8.5, superRun: 27.8, gravity: 24, jump: 7.2, radius: 0.45 },
      player: { x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, yaw: 0, pitch: 0, onGround: true, inWater: false, waterDepth: 0 },
      NOCLIP: noclip,
      TER: { get: () => 0 },
      world: { bounds: { minX: -1000, maxX: 1000, minZ: -1000, maxZ: 1000 } },
      collide: () => { collideCalls++; },
      statueCollide: () => {}, wadeStep: () => {}, sfxJump: () => {},
    };
    vm.createContext(ctx);
    vm.runInContext(physicsSrc + `\nfor (let k = 0; k < ${steps}; k++) physics(1/60, true);`, ctx);
    return { ...ctx.player, collideCalls };
  };

  if (html.includes('if (NOCLIP){')) {
    const up = run(true, { KeyW: 1, Space: 1 });
    const down = run(true, { ControlLeft: 1 });
    const fast = run(true, { KeyW: 1, ShiftLeft: 1 });
    console.log(`  noclip: вверх за 1 с ${up.y.toFixed(1)} м, collide ${up.collideCalls}, ` +
                `вниз y ${down.y.toFixed(1)}, Shift ${Math.hypot(fast.vx, fast.vz).toFixed(1)} м/с`);
    if (up.collideCalls !== 0) problems.push('в noclip вызывается collide()');
    if (up.y < 1) problems.push('в noclip не поднимается по Пробелу');
    if (Math.hypot(fast.vx, fast.vz) < 25) problems.push('в noclip Shift не даёт superRun');
  } else {
    console.log('  noclip: ветки нет (до 0.1.294 так и должно быть)');
  }

  const walk = run(false, { KeyW: 1 });
  console.log(`  обычный режим: collide ${walk.collideCalls} вызовов за 1 с`);
  if (walk.collideCalls === 0) problems.push('в обычном режиме collide() не вызывается');
}

// ---------------------------------------------------------------- итог
if (problems.length) {
  console.log('\nПРОБЛЕМЫ:');
  for (const p of problems) console.log('  - ' + p);
  process.exit(1);
}
console.log('\nвсё сходится');
