#!/usr/bin/env python3
"""v1.1.202: убрать меш Areas, крыши из полигонов, спавн у дома 24, статуя у ДК, меню на B."""
import json, os, base64, re

SRC='/home/user/build/city_v1.1.201.html'   # база: уже с озером и меню
OUT='/home/user/build/city_v1.1.202.html'
html=open(SRC,encoding='utf-8').read()

# ---------- 1. выбросить меш Areas ----------
old_tr = """  gltf.scene.traverse(o => {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes.position) return;"""
new_tr = """  gltf.scene.traverse(o => {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes.position) return;
    // меш старого города (253 здания в другой системе координат) больше не нужен:
    // все стены строятся из полигонов OSM ниже, в ветке 2b.
    if (o.name === 'Areas') return;"""
assert old_tr in html
html = html.replace(old_tr, new_tr, 1)

# ---------- 2. не падать, если меш пустой ----------
old_throw = """  if (!I.length) throw new Error('в файле не нашлось подходящей геометрии');"""
new_throw = """  // меш может быть пустым: тогда город целиком строится из CITY
  if (!I.length) console.log('меш пуст — город строится только из CITY');"""
assert old_throw in html
html = html.replace(old_throw, new_throw, 1)

# ---------- 3. крыши из полигонов CITY ----------
old_roofs = """  buildStatue();
  buildTaiga();"""
new_roofs = """  // ---- крыши из полигонов CITY (меш Areas отключён) ----
  const roofG = [newG(), newG(), newG(), newG()];
  let nRoof = 0;
  world.city.b.forEach((b, i) => {
    if (!(b.lv > 0)) return;
    const H = b.lv * CFG.floorH;
    const tri = triangulate(b.P);
    if (!tri.length) return;
    const low = H <= 4.5 || b.cat === 4 || b.cat === 8;
    const rid = low ? 3 : Math.floor(frac(hstr('roof' + i), 0x1b87) * 3);
    const g = roofG[rid];
    for (let q = 0; q < tri.length; q += 3){
      for (let k = 0; k < 3; k++){
        const p = tri[q + k];
        g.p.push(b.P[p*2], H, b.P[p*2+1]);
        g.n.push(0, 1, 0);
        g.uv.push(b.P[p*2] / 8, b.P[p*2+1] / 8);
      }
      nRoof++;
    }
  });
  roofG.forEach((g, i) => meshFrom(g, makeMat(textures.roof[i], 0, true)));
  console.log('крыш из полигонов:', nRoof);

  buildStatue();
  buildTaiga();"""
assert old_roofs in html
html = html.replace(old_roofs, new_roofs, 1)

# ---------- 4. статуя к ДК (ул. Ленина 23) ----------
old_st = "const STATUE = { x: 41, z: -243, scale: 4 };\nconst STATUE_BOX = { x: 41, z: -243, hx: 3.2, hz: 3.2, h: 4.8 };"
new_st = "const STATUE = { x: 1031, z: 549, scale: 4 };   // перед ДК, ул. Ленина 23\nconst STATUE_BOX = { x: 1031, z: 549, hx: 3.2, hz: 3.2, h: 4.8 };"
assert old_st in html
html = html.replace(old_st, new_st, 1)

# ---------- 5. спавн: дом 24 по ул. 60 лет ВЛКСМ ----------
# дорога (848.6, -1907.0), дом (841.4, -1899.7); смотрим на дом
import math
dx = 841.4 - 848.6; dz = -1899.7 - (-1907.0)
yaw = math.atan2(-dx, -dz)
print('yaw к дому 24 =', round(yaw,4))

old_sp = "  len: { x: -793.1, z: -2041.2, yaw: 0.8175, label: 'улица 60 лет ВЛКСМ' }"
new_sp = "  len: { x: 848.6, z: -1907.0, yaw: %.4f, label: 'улица 60 лет ВЛКСМ, 24' }" % yaw
if old_sp not in html:
    # формат мог быть другой — ищем по метке
    m = re.search(r"len: \{[^}]*\}", html)
    print('найдено:', m.group(0)[:120])
    html = html[:m.start()] + "len: { x: 848.6, z: -1907.0, yaw: %.4f, label: 'улица 60 лет ВЛКСМ, 24' }" % yaw + html[m.end():]
else:
    html = html.replace(old_sp, new_sp, 1)

# подпись в меню
html = html.replace('<span class="d">улица 60 лет ВЛКСМ</span>',
                    '<span class="d">улица 60 лет ВЛКСМ, 24</span>')

# ---------- 6. меню на B вместо Esc ----------
old_pl = """    if (!locked && gameStarted && !dead) showMenu();"""
new_pl = """    // меню теперь на B, Esc просто отпускает мышь"""
assert old_pl in html
html = html.replace(old_pl, new_pl, 1)

old_key = "    if (e.code === 'KeyR' && world) respawn();"
new_key = """    if (e.code === 'KeyR' && world) respawn();
    if (e.code === 'KeyB' && gameStarted && !dead){
      if ($('menu').classList.contains('on')) hideMenu(); else showMenu();
    }"""
assert old_key in html
html = html.replace(old_key, new_key, 1)

# подсказки
html = html.replace("R — вернуться на старт | Esc — сменить локацию",
                    "R — вернуться на старт | B — выбрать локацию | Esc — отпустить мышь")
html = html.replace('<p class="hint">Esc — сменить локацию</p>',
                    '<p class="hint">B — открыть это меню в игре</p>')

# ---------- 7. версия ----------
html = html.replace('<title>PS1 City Walker — v1.1.201</title>', '<title>PS1 City Walker — v1.1.202</title>')
html = html.replace('<h3>PS1 City Explorer — v1.1.201</h3>', '<h3>PS1 City Explorer — v1.1.202</h3>')


# ---------- 8. insideBuilding по полигонам CITY (roofGrid пуст без меша) ----------
old_ib = """function insideBuilding(world, px, pz){
  const list = world.roofGrid.get(cellKey(Math.floor(px / CELL), Math.floor(pz / CELL)));
  if (!list) return false;
  const T = world.roofT;
  for (let q = 0; q < list.length; q++){
    const o = list[q] * 6;
    const ax = T[o], az = T[o+1], bx = T[o+2], bz = T[o+3], cx = T[o+4], cz = T[o+5];
    const d1 = (px - bx) * (az - bz) - (ax - bx) * (pz - bz);
    const d2 = (px - cx) * (bz - cz) - (bx - cx) * (pz - cz);
    const d3 = (px - ax) * (cz - az) - (cx - ax) * (pz - az);
    if (!(((d1 < 0) || (d2 < 0) || (d3 < 0)) && ((d1 > 0) || (d2 > 0) || (d3 > 0)))) return true;
  }
  return false;
}"""
new_ib = """// точка внутри здания: по полигонам CITY (меш Areas отключён)
function insideBuilding(world, px, pz){
  const g = world.cityGrid;
  if (!g) return false;
  const list = g.get(cellKey(Math.floor(px / CELL), Math.floor(pz / CELL)));
  if (!list) return false;
  for (let k = 0; k < list.length; k++){
    if (pip(world.city.b[list[k]].P, px, pz)) return true;
  }
  // запасной путь: старые треугольники крыш, если меш вдруг есть
  const rl = world.roofGrid.get(cellKey(Math.floor(px / CELL), Math.floor(pz / CELL)));
  if (rl){
    const T = world.roofT;
    for (let q = 0; q < rl.length; q++){
      const o = rl[q] * 6;
      const ax = T[o], az = T[o+1], bx = T[o+2], bz = T[o+3], cx = T[o+4], cz = T[o+5];
      const d1 = (px - bx) * (az - bz) - (ax - bx) * (pz - bz);
      const d2 = (px - cx) * (bz - cz) - (bx - cx) * (pz - cz);
      const d3 = (px - ax) * (cz - az) - (cx - ax) * (pz - az);
      if (!(((d1 < 0) || (d2 < 0) || (d3 < 0)) && ((d1 > 0) || (d2 > 0) || (d3 > 0)))) return true;
    }
  }
  return false;
}"""
assert old_ib in html
html = html.replace(old_ib, new_ib, 1)

# cityGrid: строим в buildWorld
old_ret = """  const world = { water: city.w || [], segs,"""
new_ret = """  // сетка зданий для insideBuilding (не зависит от меша)
  const cityGrid = new Map();
  city.b.forEach((b, i) => {
    let x0 = 1e12, x1 = -1e12, z0 = 1e12, z1 = -1e12;
    for (let q = 0; q < b.P.length; q += 2){
      x0 = Math.min(x0, b.P[q]); x1 = Math.max(x1, b.P[q]);
      z0 = Math.min(z0, b.P[q+1]); z1 = Math.max(z1, b.P[q+1]);
    }
    addToGrid(cityGrid, i, x0, x1, z0, z1);
  });

  const world = { cityGrid, water: city.w || [], segs,"""
assert old_ret in html
html = html.replace(old_ret, new_ret, 1)

os.makedirs('/home/user/build', exist_ok=True)
open(OUT,'w',encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6,2),'MB')
