#!/usr/bin/env python3
"""v1.1.203: исправлен знак Z (город больше не отзеркален).
База — city_v1.1.202.html, пересобирается CITY, спавны, статуя, солнце."""
import json, os, re

SRC='/home/user/build/city_v1.1.202.html'
OUT='/home/user/build/city_v1.1.203.html'
CITY_PATH='/home/user/CITY.json'
SP_PATH='/home/user/spawns.json'

html=open(SRC,encoding='utf-8').read()
CITY=open(CITY_PATH,encoding='utf-8').read()

# ---------- 1. заменить const CITY (новые координаты с исправленным Z) ----------
i=html.index('const CITY = {')
j=html.index('};\n', i)+3
html = html[:i] + 'const CITY = ' + CITY + ';\n' + html[j:]

# ---------- 2. спавны ----------
SP=json.load(open(SP_PATH,encoding='utf-8'))
# у дома 24: дорога (848.6, 1906.9), смотрим на дом (841.4, 1899.7)
import math
sx,sz = 848.6, 1906.9
hx,hz = 841.4, 1899.7
yaw24 = math.atan2(-(hx-sx), -(hz-sz))

m = re.search(r"SPAWNS = \{.*?\n\};", html, re.S)
assert m, 'не нашёл блок SPAWNS'
new_spawns = """SPAWNS = {
  old: { x: %(ox).1f, z: %(oz).1f, yaw: %(oyaw).4f, label: 'улица Ленина' },
  len: { x: %(lx).1f, z: %(lz).1f, yaw: %(lyaw).4f, label: 'улица 60 лет ВЛКСМ, 24' }
};""" % {
    'ox': SP['old']['x'], 'oz': SP['old']['z'], 'oyaw': SP['old']['yaw'],
    'lx': sx, 'lz': sz, 'lyaw': yaw24,
}
html = html[:m.start()] + new_spawns + html[m.end():]
print('спавны:')
print('  old x=%.1f z=%.1f yaw=%.4f' % (SP['old']['x'], SP['old']['z'], SP['old']['yaw']))
print('  len x=%.1f z=%.1f yaw=%.4f' % (sx, sz, yaw24))

# ---------- 3. статуя у ДК ----------
old_st = "const STATUE = { x: 1031, z: 549, scale: 4 };   // перед ДК, ул. Ленина 23\nconst STATUE_BOX = { x: 1031, z: 549, hx: 3.2, hz: 3.2, h: 4.8 };"
new_st = "const STATUE = { x: 1031, z: -549, scale: 4 };   // перед ДК, ул. Ленина 23\nconst STATUE_BOX = { x: 1031, z: -549, hx: 3.2, hz: 3.2, h: 4.8 };"
assert old_st in html, 'не нашёл STATUE'
html = html.replace(old_st, new_st, 1)

# ---------- 4. солнце: перевернуть Z, чтобы свет ложился с той же стороны ----------
old_sun = "const SUN = [0.55, 0.65, 0.35];"
new_sun = "const SUN = [0.55, 0.65, -0.35];   // Z инвертирован вместе с миром"
if old_sun not in html:
    m2 = re.search(r'const SUN = \[[^\]]*\];[^\n]*', html)
    print('SUN был:', m2.group(0))
    html = html[:m2.start()] + new_sun + html[m2.end():]
else:
    html = html.replace(old_sun, new_sun, 1)

# ---------- 5. версия ----------
html = html.replace('v1.1.202', 'v1.1.203')

os.makedirs('/home/user/build', exist_ok=True)
open(OUT,'w',encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT)/1e6,2),'MB')
