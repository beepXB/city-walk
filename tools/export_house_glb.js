/* Экспорт дома из игры в GLB — 2026-11-08, v1.1.248
 *
 * Зачем: увидеть дом в Blender РОВНО как в игре — та же текстура, те же размеры.
 * Собирать GLB руками бесполезно: теряются UV, нормали и порядок треугольников,
 * получаются «серые треугольники». Поэтому берём штатный THREE.GLTFExporter
 * внутри страницы игры — он выгружает уже нарисованное.
 *
 * Запуск (playwright):
 *  1. открыть releases/city_v1.1<N>.html
 *  2. дождаться загрузки города (~15 с)
 *  3. подгрузить экспортёр:
 *     https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/exporters/GLTFExporter.js
 *  4. выполнить HID_EXPORT_GLB(houseId), получить {b64, size, meshes}
 *  5. base64 -> файл .glb
 *
 * ВАЖНО: в r128 сигнатура parse(input, onDone, options) — ТРИ аргумента.
 * Колбэк ошибки в четвёртом слоте молча ломает вызов и даёт 0 байт.
 */
async function HID_EXPORT_GLB(hid) {
  if (!THREE.GLTFExporter) return { err: 'нет GLTFExporter' };

  const keys = Object.keys(HOUSE_TEX).filter(k => k.startsWith(hid + ':'));
  const h = HOUSES.find(x => x.id === hid);
  if (!h) return { err: 'дом не найден в HOUSES: ' + hid };

  // меши этого дома в сцене
  const found = [];
  scene.children.forEach(ch => {
    if (!ch.isMesh || !ch.material || !ch.material.uniforms) return;
    const u = ch.material.uniforms.map; if (!u) return;
    for (const k of keys) if (HOUSE_TEX[k] === u.value) { found.push({ m: ch, key: k, tex: u.value }); break; }
  });
  if (!found.length) return { err: 'меши не найдены: ' + hid };

  // низ цоколя -> Y=0, центр дома -> XZ=0
  let baseY = 1e9;
  for (const f of found) {
    const p = f.m.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) if (p.getY(i) < baseY) baseY = p.getY(i);
  }
  const cx = h.center[0], cz = h.center[1];

  const group = new THREE.Group();
  group.name = hid;
  const info = [];
  for (const f of found) {
    const g = f.m.geometry.clone();
    if (!g.attributes.normal) g.computeVertexNormals();
    g.translate(-cx, -baseY, -cz);

    const map = f.tex.clone();
    map.needsUpdate = true;
    map.flipY = true;                 // canvas сверху = v1, как в игре

    // MeshBasic: цвет не зависит от света — ровно то, что видно в игре
    const mat = new THREE.MeshBasicMaterial({ map, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(g, mat);
    mesh.name = f.key.split(':')[1];  // front / back_yard / end / end_mirror
    info.push({ name: mesh.name, verts: g.attributes.position.count, uv: !!g.attributes.uv });
    group.add(mesh);
  }

  const exporter = new THREE.GLTFExporter();
  const buf = await new Promise((res) => {
    exporter.parse(group, r => res(r), { binary: true });
  });

  const bytes = new Uint8Array(buf);
  let s = '';
  const CH = 0x8000;
  for (let i = 0; i < bytes.length; i += CH)
    s += String.fromCharCode.apply(null, bytes.subarray(i, i + CH));

  return { b64: btoa(s), size: bytes.length, meshes: info };
}

/* Проверка результата (обязательно, без неё я уже дважды отдавал мусор):
 * загрузить GLB обратно в чистый Three.js по HTTP (не file:// — CORS),
 * отрендерить, посчитать уникальные цвета и доли тёмных пикселей по высоте.
 * Окна = 25-30% тёмных в верхних поясах, цоколь = 85%+ внизу.
 * Если всё серое — UV потеряны, экспорт негодный.
 */

