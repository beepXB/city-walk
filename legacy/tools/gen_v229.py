#!/usr/bin/env python3
"""v0.1.205: сетка 20 м, маски через растр, кластеризация леса."""
import xml.etree.ElementTree as ET, json, math, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

# ============ ПУТИ (v0.1.217) ============
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
def _find(name, *cands):
    for c in cands:
        if os.path.exists(c): return c
    raise SystemExit('не найден: %s' % name)
OSM_PATH = _find('map.osm', os.path.join(ROOT,'map','map.osm'), '/home/user/work/map.osm', '/tmp/cw2/map/map.osm')
DB_PATH  = _find('building_db.csv', os.path.join(ROOT,'map','building_db.csv'), '/home/user/work/building_db.csv')
DEM_PATH = _find('dem', os.path.join(ROOT,'data','raw','dem_raw.npy'), '/home/user/dem_raw.npy', '/home/user/work/dem_raw.npy')
DEM_META = _find('dem_meta', os.path.join(ROOT,'data','raw','dem_meta.json'), '/home/user/dem_meta.json', '/home/user/work/dem_meta.json')
WC_PATH  = _find('wc', os.path.join(ROOT,'data','raw','wc.npy'), '/tmp/wc.npy', '/home/user/work/wc.npy')
WC_META  = _find('wc_meta', os.path.join(ROOT,'data','raw','wc_meta.pkl'), '/tmp/wc_meta.pkl', '/home/user/work/wc_meta.pkl')
OUT_DIR  = os.environ.get('CITY_OUT', '/home/user/work')
def outp(n): return os.path.join(OUT_DIR, n)
print('OSM:', OSM_PATH)

# ============ ЭТАЖНОСТЬ ИЗ building_db.csv (v0.1.217) ============
import csv as _csv
LEVELS = {}
with open(DB_PATH, encoding='utf-8') as _f:
    for _r in _csv.DictReader(_f):
        try: _lv = int(_r['final_levels'])
        except: _lv = 0
        if _lv > 0:
            LEVELS[(_r['osm_type'], _r['osm_id'])] = (_lv, _r.get('lv_src',''), (_r.get('manual_levels') or '').strip())
print('этажность: %d записей, ручных %d' % (len(LEVELS), sum(1 for v in LEVELS.values() if v[1]=='manual')))

# data/manual_levels.csv — ручные правки поверх всего. Формат: osm_id,levels,comment
MANUAL_CSV = os.path.join(ROOT, 'data', 'manual_levels.csv')
n_manual = 0
if os.path.exists(MANUAL_CSV):
    with open(MANUAL_CSV, encoding='utf-8-sig') as _f:
        for _row in _csv.reader(_f):
            if not _row or not _row[0].strip() or _row[0].lstrip().startswith('#'): continue
            if _row[0].strip().lower() == 'osm_id': continue          # шапка
            try: _id = _row[0].strip(); _lv = int(_row[1])
            except (IndexError, ValueError): continue
            _cm = _row[2].strip() if len(_row) > 2 else ''
            for _typ in ('way', 'relation'):
                if (_typ, _id) in LEVELS:
                    LEVELS[(_typ, _id)] = (_lv, 'manual', _cm)
                    n_manual += 1
                    break
print('manual_levels.csv: применено %d правок' % n_manual)
LV_STATS = {}
def lv_of(osm_type, osm_id, cat, tags):
    hit = LEVELS.get((osm_type, str(osm_id)))
    if hit:
        lv, src, manual = hit
        return max(1, lv), ('manual' if manual else src)
    try: lv = int(float(tags.get('building:levels', 0)))
    except: lv = 0
    if lv > 0: return lv, 'osm'
    return {0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}.get(cat, 2), 'оценка'

# ============ ФИКСИРОВАННОЕ НАЧАЛО ============
OX = 10411933.0
OY = 7608072.5
WS = 0.55559
R = 6378137.0

def merc(lat, lon):
    return R * math.radians(lon), R * math.log(math.tan(math.pi/4 + math.radians(lat)/2))

def to_dm(lat, lon):
    x, y = merc(lat, lon)
    return round((x - OX) * 10), round(-(y - OY) * 10)

PTS = [(56.220722, 93.462702), (56.271711, 93.462176),
       (56.271760, 93.566022), (56.219501, 93.572069)]
LAT0 = min(p[0] for p in PTS); LAT1 = max(p[0] for p in PTS)
LON0 = min(p[1] for p in PTS); LON1 = max(p[1] for p in PTS)

# ============ OSM ============
nodes = {}; ways = []; rels = {}; NODE_POI = []
for ev, el in ET.iterparse(OSM_PATH, events=('end',)):
    if el.tag == 'node':
        la = el.get('lat'); lo = el.get('lon')
        if la and lo:
            try: nodes[el.get('id')] = (float(la), float(lo))
            except: pass
            tg0 = {t.get('k'): t.get('v') for t in el.findall('tag') if t.get('k')}
            if tg0 and (tg0.get('barrier') in ('gate','lift_gate') or tg0.get('amenity') == 'fountain'
                        or tg0.get('historic') == 'memorial' or tg0.get('power') == 'substation'
                        or tg0.get('emergency') == 'fire_hydrant'):
                NODE_POI.append(('node', el.get('id'), tg0, float(la), float(lo)))
        el.clear()
    elif el.tag == 'way':
        nds = [n.get('ref') for n in el.findall('nd')]
        tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
        ways.append((el.get('id'), nds, tags)); el.clear()
    elif el.tag == 'relation':
        mem = [(m.get('type'), m.get('ref'), m.get('role')) for m in el.findall('member')]
        tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
        rels[el.get('id')] = (mem, tags); el.clear()
print('OSM: %d nodes, %d ways' % (len(nodes), len(ways)))

def Pt(nds, margin=0.003):
    out = []
    for n in nds:
        if n not in nodes: return None
        lat, lon = nodes[n]
        if not (LAT0-margin <= lat <= LAT1+margin and LON0-margin <= lon <= LON1+margin):
            return None
        x, z = to_dm(lat, lon)
        out += [x, z]
    return out

def closed(P):
    return P is not None and len(P) >= 8 and P[0] == P[-2] and P[1] == P[-1]

def area_m2(P):
    a = 0
    for i in range(0, len(P)-2, 2):
        a += P[i]*P[i+3] - P[i+2]*P[i+1]
    return abs(a) / 2 / 100.0

def guess_cat(lv, area, bt, has_addr=False):
    """Категория для зданий без явного типа (building=yes и подобные).
    В OSM у них нет ни типа, ни материала — только этажность, площадь и адрес.
    Раньше все падали в cat=10 и получали текстуру ГАРАЖА (585 штук).
    Адрес — сильный признак: у промзоны и сараев его обычно нет."""
    if lv >= 5:    return 0                       # многоэтажка
    if lv >= 3:    return 0 if area > 300 else 8
    if lv == 2:    return 2 if area > 150 else 3
    if has_addr:
        # адрес есть → это обжитое здание, не ангар
        if area > 600: return 9                   # крупное общественное
        if area > 250: return 8                   # магазин/контора
        if area > 60:  return 2                   # дом
        return 8
    if area > 600: return 4                       # безадресный крупняк — склад/цех
    if area > 250: return 4                       # ангар
    if area > 60:  return 2
    return 3
BCAT = {'apartments':0,'dormitory':1,'house':2,'detached':2,'terrace':2,'bungalow':2,'semidetached_house':2,
 'garages':3,'garage':3,'shed':3,'carport':3,
 'industrial':4,'warehouse':4,'service':4,'roof':4,'construction':4,'greenhouse':4,'hut':4,'sty':4,'barn':4,'factory':4,'manufacture':4,
 'school':5,'kindergarten':6,'hospital':7,'clinic':7,
 'retail':8,'commercial':8,'kiosk':8,'supermarket':8,'office':8,'shop':8,
 'civic':9,'university':9,'public':9,'government':9,'chapel':9,'train_station':9,'college':9,'museum':9,'theatre':9}
HW = {'motorway':0,'trunk':0,'primary':0,'primary_link':0,'secondary':1,'secondary_link':1,
      'tertiary':2,'tertiary_link':2,'residential':3,'unclassified':3,'living_street':3,'road':3,
      'service':4,'track':4,'services':4,'pedestrian':5,'footway':6,'path':7,'steps':8,'cycleway':9,'crossing':10}

def addr_name(t):
    """Имя здания: 'улица, дом' если есть оба, иначе name, иначе улица."""
    st=(t.get('addr:street') or '').strip(); hn=(t.get('addr:housenumber') or '').strip()
    if st and hn: return st + ', ' + hn
    if st: return st
    nmv=(t.get('name') or '').strip()
    return nmv or None

names = []; nidx = {}
def nm(s):
    if not s: return -1
    s = str(s).strip()
    if not s: return -1
    if s not in nidx: nidx[s] = len(names); names.append(s)
    return nidx[s]

B_ = []; Rd = []; Ar = []; Fe = []; Ra = []

# ============ ГРАНИЦЫ ИГРОВОЙ ТЕРРИТОРИИ (v0.1.219) ============
# Рельеф: x -4600..2800 м, z -2900..3500 м. Здания целиком за его пределами
# рендерились на высоте края — выглядели висящими. Отключаем их.
TBX0, TBX1, TBZ0, TBZ1 = -4600.0, 2800.0, -2900.0, 3500.0
def on_territory(P):
    """P — плоский [x,z] в дециметрах. True, если хоть один узел внутри территории."""
    for i in range(0, len(P), 2):
        if TBX0 <= P[i]*0.1*WS <= TBX1 and TBZ0 <= P[i+1]*0.1*WS <= TBZ1:
            return True
    return False
N_OFF = 0

# ============ ОЗЕРО: склейка фрагментов ============
Wmap = {wid: nds for wid, nds, t in ways}
# ============ POI: воротца, фонтаны, памятники, подстанции, гидранты ============
# v0.1.229: всё, что лежит в OSM как точки и раньше игнорировалось.
# Формат: [kind, x, z, extra]  в дециметрах.
# kind: 0 gate, 1 fountain, 2 memorial, 3 substation, 4 hydrant
POI = []
POI_NAMES = []

def poi_add(kind, lat, lon, name=''):
    x, z = to_dm(lat, lon)
    if not (TBX0 <= x*0.1*WS <= TBX1 and TBZ0 <= z*0.1*WS <= TBZ1): return
    nm_i = -1
    if name:
        nm_i = nm(name)
    POI.append([kind, x, z, nm_i])

# узлы: воротца, фонтаны, памятники, подстанции, гидранты
for nd_id, nds, tg in []: pass   # заглушка, ниже прямой проход

_n_gate = _n_fount = _n_mem = _n_sub = _n_hyd = 0
for typ, oid, tg, lat, lon in NODE_POI:
    if tg.get('barrier') in ('gate', 'lift_gate'):
        poi_add(0, lat, lon, tg.get('name','')); _n_gate += 1
    elif tg.get('amenity') == 'fountain':
        poi_add(1, lat, lon, tg.get('name','')); _n_fount += 1
    elif tg.get('historic') == 'memorial':
        poi_add(2, lat, lon, tg.get('name','')); _n_mem += 1
    elif tg.get('power') == 'substation':
        poi_add(3, lat, lon, tg.get('name','')); _n_sub += 1
    elif tg.get('emergency') == 'fire_hydrant':
        poi_add(4, lat, lon, tg.get('name','')); _n_hyd += 1



# ============ ВОДОЁМЫ И РЕКИ (v0.1.228) ============
# Было: только relation 19357767 (озеро Городское). Всё остальное игнорировалось.
# Стало: все natural=water / natural=wetland (полигоны + отношения) и все
# waterway=river/stream (линии). Реки пересекают город — без них карта неверна.
WATER_POLYS = []      # список [x0,z0,x1,z1,...] в дециметрах
WATER_KINDS = []      # 0 = озеро, 1 = болото

def ring_from_ways(frag_ids):
    """Склеивает фрагменты линии в замкнутое кольцо."""
    fr = [list(Wmap[ref]) for ref in frag_ids if ref in Wmap]
    used = [False]*len(fr); out = []
    for i in range(len(fr)):
        if used[i]: continue
        used[i] = True
        cur = list(fr[i]); changed = True
        while changed and cur and cur[0] != cur[-1]:
            changed = False
            for j in range(len(fr)):
                if used[j]: continue
                f = fr[j]
                if   f[0] == cur[-1]: cur += f[1:]
                elif f[-1] == cur[-1]: cur += f[-2::-1]
                elif f[-1] == cur[0]:  cur = f[:-1] + cur
                elif f[0] == cur[0]:   cur = f[::-1][:-1] + cur
                else: continue
                used[j] = True; changed = True; break
        out.append(cur)
    return out

def poly_pts(node_ids):
    """Узлы -> плоский список дециметров, или None."""
    P = []
    for nd in node_ids:
        if nd not in nodes: return None
        x, z = to_dm(*nodes[nd]); P += [x, z]
    if len(P) < 8: return None
    if len(P) % 2: P = P[:-1]
    return P

# --- полигоны: ways с natural=water/wetland ---
_n_poly = 0
for wid, nds, t in ways:
    nat = t.get('natural')
    if nat not in ('water', 'wetland'): continue
    P = poly_pts(nds)
    if not P: continue
    if not on_territory(P): continue
    WATER_POLYS.append(P); WATER_KINDS.append(1 if nat == 'wetland' else 0); _n_poly += 1

# --- отношения: natural=water/wetland с outer-кольцами ---
_n_rel = 0
for rid, (mem, rt) in rels.items():
    nat = rt.get('natural')
    if nat not in ('water', 'wetland'): continue
    outer = [ref for typ, ref, role in mem if typ == 'way' and role in ('outer', '')]
    if not outer: continue
    for ring in ring_from_ways(outer):
        P = poly_pts(ring)
        if not P: continue
        if not on_territory(P): continue
        WATER_POLYS.append(P); WATER_KINDS.append(1 if nat == 'wetland' else 0); _n_rel += 1

print('водоёмы: %d линий + %d колец из отношений = %d' % (_n_poly, _n_rel, len(WATER_POLYS)))

# --- реки и ручьи ---
RIVERS = []   # (kind, [x,z,...])  kind 0 = река, 1 = ручей
for wid, nds, t in ways:
    ww = t.get('waterway')
    if ww not in ('river', 'stream'): continue
    P = poly_pts(nds)
    if not P: continue
    if not on_territory(P): continue
    RIVERS.append((0 if ww == 'river' else 1, P))
print('реки/ручьи: %d линий' % len(RIVERS))

# полигоны: памятники, подстанции, фонтаны-чаши задаются контуром, а не точкой
_n_wmem = _n_wsub = _n_wfount = 0
for wid, nds, tg in ways:
    is_mem = tg.get('historic') == 'memorial'
    is_sub = tg.get('power') == 'substation'
    is_fnt = tg.get('amenity') == 'fountain'
    if not (is_mem or is_sub or is_fnt): continue
    P = poly_pts(nds)
    if not P or not on_territory(P): continue
    # центроид
    sx = sum(P[i] for i in range(0, len(P), 2)) / (len(P)//2)
    sz = sum(P[i] for i in range(1, len(P), 2)) / (len(P)//2)
    nm_i = nm(tg.get('name','')) if tg.get('name') else -1
    kind = 2 if is_mem else (3 if is_sub else 1)
    POI.append([kind, round(sx), round(sz), nm_i])
    if is_mem: _n_wmem += 1
    elif is_sub: _n_wsub += 1
    else: _n_wfount += 1

# детские площадки: kind=5. Центроид полигона + площадь, чтобы в движке
# расставить фигуры по размеру (на 50 м² — только качели, на 400 — всё).
_n_play = 0
for wid, nds, tg in ways:
    if tg.get('leisure') != 'playground': continue
    P = poly_pts(nds)
    if not P or not on_territory(P): continue
    n = len(P)//2
    sx = sum(P[i] for i in range(0, len(P), 2)) / n
    sz = sum(P[i] for i in range(1, len(P), 2)) / n
    # площадь в м²
    a2 = 0.0
    for k in range(n):
        k2 = (k+1) % n
        a2 += P[k*2] * P[k2*2+1] - P[k2*2] * P[k*2+1]
    area = abs(a2) / 2 * 0.01 * (WS*WS)
    POI.append([5, round(sx), round(sz), round(area)])
    _n_play += 1

print('POI: воротца %d, фонтаны %d(+%d), памятники %d(+%d), подстанции %d(+%d), гидранты %d, площадки %d' %
      (_n_gate, _n_fount, _n_wfount, _n_mem, _n_wmem, _n_sub, _n_wsub, _n_hyd, _n_play))


mem, tags = rels['19357767']
frags = [list(Wmap[ref]) for typ, ref, role in mem if typ == 'way' and role == 'outer' and ref in Wmap]
used = [False]*len(frags); raw = []
for i in range(len(frags)):
    if used[i]: continue
    used[i] = True
    cur = list(frags[i]); ch = True
    while ch and cur[0] != cur[-1]:
        ch = False
        for j in range(len(frags)):
            if used[j]: continue
            f = frags[j]
            if   f[0] == cur[-1]: cur += f[1:]
            elif f[-1] == cur[-1]: cur += f[-2::-1]
            elif f[-1] == cur[0]:  cur = f[:-1] + cur
            elif f[0] == cur[0]:   cur = f[::-1][:-1] + cur
            else: continue
            used[j] = True; ch = True; break
    raw.append(cur)

LAKE_RINGS = []
for ring in raw:
    if len(ring) < 4: continue
    if ring[0] != ring[-1]: ring.append(ring[0])
    P = []
    for n in ring:
        if n not in nodes: P = None; break
        x, z = to_dm(*nodes[n]); P += [x, z]
    if P and len(P) >= 8:
        if len(P) % 2: P = P[:-1]
        LAKE_RINGS.append(P)
print('озеро: %d колец, %.0f га' % (len(LAKE_RINGS), sum(area_m2(r+[r[0],r[1]]) for r in LAKE_RINGS)/10000))

# ============ ОБХОД ============
for wid, nds, t in ways:
    P = Pt(nds)
    if not P or len(P) < 4: continue
    bt = t.get('building')
    if bt:
        if not closed(P): continue
        poly = P[:-2]; A = area_m2(P)
        if A < 25: continue
        cat = BCAT.get(bt)
        try: lv0 = int(float(t.get('building:levels', 0)))
        except: lv0 = 0
        if cat is None: cat = guess_cat(lv0, A, bt, bool(t.get('addr:street') and t.get('addr:housenumber')))
        lv, lv_src = lv_of('way', wid, cat, t)
        LV_STATS[lv_src] = LV_STATS.get(lv_src, 0) + 1
        if cat in (0,1) and lv < 2: lv = 2
        if cat == 3 and lv > 1: lv = 1
        if not on_territory(poly): N_OFF += 1; continue
        B_.append([cat, lv, nm(addr_name(t)), poly]); continue
    hw = t.get('highway')
    if hw and hw in HW: Rd.append([HW[hw], nm(t.get('name')), P]); continue
    if t.get('railway') in ('rail','narrow_gauge','light_rail'): Ra.append(P); continue
    if t.get('barrier') in ('fence','wall','hedge','retaining_wall'):
        Fe.append([1 if t.get('barrier') == 'wall' else 0, P]); continue
    le = t.get('leisure'); am = t.get('amenity'); lu = t.get('landuse')
    if le in ('pitch','stadium','sports_centre','track') and closed(P): Ar.append([1,P[:-2]]); continue
    if le == 'playground' and closed(P): Ar.append([2,P[:-2]]); continue
    if am == 'parking' and closed(P): Ar.append([0,P[:-2]]); continue
    if lu == 'garages' and closed(P): Ar.append([3,P[:-2]]); continue

# ============ МУЛЬТИПОЛИГОНЫ ЗДАНИЙ (v0.1.217) ============
# Здания-relation с тегом building=* раньше терялись: школы №95/96/97/100/102/103/106/90 и ещё 4.
# Берём внешние кольца, сшиваем, оставляем самое большое. Дыры (inner) игнорируем.
Wmap = {wid: nds for wid, nds, t in ways}
def _chain_rings(ids):
    frags = [list(Wmap[r]) for r in ids if r in Wmap]
    used = [False]*len(frags); rings = []
    for i in range(len(frags)):
        if used[i]: continue
        used[i] = True; cur = list(frags[i]); ch = True
        while ch and cur[0] != cur[-1]:
            ch = False
            for j in range(len(frags)):
                if used[j]: continue
                f = frags[j]
                if   f[0] == cur[-1]:  cur += f[1:]
                elif f[-1] == cur[-1]: cur += f[-2::-1]
                elif f[-1] == cur[0]:  cur = f[:-1] + cur
                elif f[0] == cur[0]:   cur = f[::-1][:-1] + cur
                else: continue
                used[j] = True; ch = True; break
        rings.append(cur)
    return rings

n_mp = 0
for rid, (mem, t) in rels.items():
    bt = t.get('building')
    if not bt: continue
    outer = [ref for typ, ref, role in mem if typ == 'way' and role == 'outer']
    best = None
    for ring in _chain_rings(outer):
        if len(ring) < 4 or ring[0] != ring[-1]: continue
        P = Pt(ring)
        if not closed(P): continue
        if best is None or area_m2(P) > area_m2(best): best = P
    if best is None or area_m2(best) < 25: continue
    cat = BCAT.get(bt)
    try: lv0 = int(float(t.get('building:levels', 0)))
    except: lv0 = 0
    if cat is None: cat = guess_cat(lv0, area_m2(best), bt, bool(t.get('addr:street') and t.get('addr:housenumber')))
    lv, lv_src = lv_of('relation', rid, cat, t)
    LV_STATS[lv_src] = LV_STATS.get(lv_src, 0) + 1
    if cat in (0,1) and lv < 2: lv = 2
    if cat == 3 and lv > 1: lv = 1
    if not on_territory(best[:-2]): N_OFF += 1; continue
    B_.append([cat, lv, nm(addr_name(t)), best[:-2]]); n_mp += 1
print('мультиполигоны-здания: +%d' % n_mp)

print('CITY: B %d R %d A %d F %d T %d  (отключено вне территории: %d)' % (len(B_), len(Rd), len(Ar), len(Fe), len(Ra), N_OFF))

# w — все водоёмы (v0.1.228), rv — реки, wk — тип водоёма
CITY = {'n': names, 'b': B_, 'r': Rd, 'a': Ar, 'f': Fe, 't': Ra,
        'w': WATER_POLYS, 'wk': WATER_KINDS,
        'rv': [{'k': k, 'P': P} for k, P in RIVERS],
        'poi': POI}
open(outp('CITY.json'),'w',encoding='utf-8').write(json.dumps(CITY, ensure_ascii=False, separators=(',',':')))

# ============ РЕЛЬЕФ: сетка 10 м ============
dem = np.load(DEM_PATH).astype(np.float64)
dm = json.load(open(DEM_META))
DH, DW = dem.shape

def dem_at(lat, lon):
    fx = (lon - dm['left']) / (dm['right'] - dm['left']) * (DW - 1)
    fy = (dm['top'] - lat) / (dm['top'] - dm['bottom']) * (DH - 1)
    x0 = int(max(0, min(DW-2, math.floor(fx)))); y0 = int(max(0, min(DH-2, math.floor(fy))))
    tx = fx - x0; ty = fy - y0
    return (dem[y0,x0]*(1-tx)*(1-ty) + dem[y0,x0+1]*tx*(1-ty) +
            dem[y0+1,x0]*(1-tx)*ty + dem[y0+1,x0+1]*tx*ty)

STEP_M = 10.0
x0m, x1m = -4600.0, 2800.0
z0m, z1m = -2900.0, 3500.0
NX = int(round((x1m - x0m) / STEP_M)) + 1
NZ = int(round((z1m - z0m) / STEP_M)) + 1
print('сетка рельефа: %d x %d = %d узлов, шаг %.0f м' % (NX, NZ, NX*NZ, STEP_M))

gx = x0m + np.arange(NX) * STEP_M
gz = z0m + np.arange(NZ) * STEP_M

def world_to_latlon(xm, zm):
    mx = xm / WS + OX
    my = -zm / WS + OY
    return (math.degrees(2*math.atan(math.exp(my/R)) - math.pi/2), math.degrees(mx/R))

H = np.zeros((NZ, NX))
for i, zm in enumerate(gz):
    for j, xm in enumerate(gx):
        lat, lon = world_to_latlon(xm, zm)
        H[i,j] = dem_at(lat, lon)
print('рельеф %.0f..%.0f м' % (H.min(), H.max()))

def smooth(A, k=1):
    out = A.copy()
    for _ in range(k):
        P = np.pad(out, 1, mode='edge')
        out = (P[:-2,:-2]+P[:-2,1:-1]+P[:-2,2:]+
               P[1:-1,:-2]+P[1:-1,1:-1]+P[1:-1,2:]+
               P[2:,:-2]+P[2:,1:-1]+P[2:,2:]) / 9.0
    return out

def world_to_idx(xm, zm):
    return (zm - z0m) / STEP_M, (xm - x0m) / STEP_M

# ---- маска застройки на сетке 10 м: где город, там сглаживаем сильно ----
from PIL import Image, ImageDraw
from scipy import ndimage

bimg = Image.new('1', (NX, NZ), 0)
bdr = ImageDraw.Draw(bimg)
for b_ in B_:
    P = b_[3]; n = len(P)//2
    poly = [((P[k*2]*0.1*WS - x0m)/STEP_M, (P[k*2+1]*0.1*WS - z0m)/STEP_M) for k in range(n)]
    if len(poly) >= 3: bdr.polygon(poly, fill=1)
BLD_G = np.array(bimg, dtype=bool)
D_G = ndimage.distance_transform_edt(~BLD_G) * STEP_M
print('застройка: %.1f%% площади' % (100*BLD_G.mean()))

# вес сглаживания: 1 внутри города, плавный сход до 0 к 70 м
WT = np.clip((120.0 - D_G) / 120.0, 0.0, 1.0)
WT = ndimage.gaussian_filter(WT, 4)

# сглаживание по маске: гаусс, sigma 70 м в застройке, 10 м вне
H_light = ndimage.gaussian_filter(H, 1.0, mode='nearest')
H_strong = ndimage.gaussian_filter(H, 150.0/STEP_M, mode='nearest')
H = H_light * (1 - WT) + H_strong * WT
print('сглажено по маске (sigma 150, радиус 120): %.0f..%.0f м' % (H.min(), H.max()))

print('площадки отключены: база дома по максимуму + цоколь')

# ============ ВЫКАПЫВАНИЕ ЛОЖА ОЗЕРА ============
if LAKE_RINGS:
    SUB = 1
    W2 = (NX-1)*SUB + 1; H2 = (NZ-1)*SUB + 1
    img = Image.new('1', (W2, H2), 0)
    dr = ImageDraw.Draw(img)
    for P in LAKE_RINGS:
        poly = [((P[k]*0.1*WS - x0m)/STEP_M*SUB, (P[k+1]*0.1*WS - z0m)/STEP_M*SUB)
                for k in range(0, len(P), 2)]
        if len(poly) >= 3: dr.polygon(poly, fill=1)
    mask = np.array(img, dtype=bool)
    dist_px = ndimage.distance_transform_edt(mask)
    dist_m = dist_px * (STEP_M / SUB)
    rim = H[mask[::SUB, ::SUB][:NZ, :NX]] if mask.shape[0] >= NZ else H[mask]
    if rim.size:
        water_level = float(np.percentile(H[mask.reshape(H.shape) if mask.shape==H.shape else mask[:NZ,:NX]], 5)) - 0.5 \
            if mask.shape == H.shape else float(np.percentile(H[BLD_G | ~BLD_G], 5)) - 0.5
        m2 = mask[:NZ, :NX] if mask.shape[0] >= NZ else mask
        d2 = dist_m[:NZ, :NX] if mask.shape[0] >= NZ else dist_m
        if m2.shape != H.shape:
            m2 = np.pad(m2, ((0, H.shape[0]-m2.shape[0]), (0, H.shape[1]-m2.shape[1])), mode='edge')
            d2 = np.pad(d2, ((0, H.shape[0]-d2.shape[0]), (0, H.shape[1]-d2.shape[1])), mode='edge')
        water_level = float(np.percentile(H[m2], 5)) - 0.5
        depth = np.minimum(4.0, 0.5 + d2*0.10)
        target = water_level - depth
        carve = m2 & (H > target)
        H[carve] = target[carve]
        print('вода %.1f, выкопано %d узлов' % (water_level, carve.sum()))
    else:
        water_level = float(H.min())
else:
    water_level = 0.0

Hq = np.round((H - 100.0) * 10).astype(np.int16)
terrain = {'x0': x0m, 'z0': z0m, 'dx': STEP_M, 'dz': STEP_M,
           'n': NX, 'm': NZ, 'base': 100.0, 'scale': 10.0,
           'wy': round(float(water_level), 2), 'h': Hq.flatten().tolist()}
open(outp('TERRAIN.json'),'w',encoding='utf-8').write(json.dumps(terrain, separators=(',',':')))
print('TERRAIN.json %.2f MB' % (os.path.getsize(outp('TERRAIN.json'))/1e6))

# ============ МАСКА ЗАПРЕТА: растр 2 м ============
MPX = 2.0
MW = int(round((x1m - x0m) / MPX)) + 1
MH = int(round((z1m - z0m) / MPX)) + 1

def to_px(xm, zm):
    return ((xm - x0m)/MPX, (zm - z0m)/MPX)

# --- отдельный растр ТОЛЬКО домов (без расширения от центроида) ---
BLD_img = Image.new('1', (MW, MH), 0)
bd = ImageDraw.Draw(BLD_img)

def poly_px(P):
    n = len(P)//2
    out = []
    for k in range(n):
        xm = P[k*2]*0.1*WS; zm = P[k*2+1]*0.1*WS
        out.append(to_px(xm, zm))
    return out if len(out) >= 3 else None

for b in B_:
    pp = poly_px(b[3])
    if pp: bd.polygon(pp, fill=1)

BLD = np.array(BLD_img, dtype=bool)
print('дома занимают %.1f%% площади' % (100*BLD.mean()))

# расстояние от каждого пикселя до ближайшего дома, в метрах
DIST_BLD = ndimage.distance_transform_edt(~BLD) * MPX
print('макс расстояние до дома: %.0f м' % DIST_BLD.max())

# --- общий растр запрета: дороги, вода, площадки ---
mask_img = Image.new('1', (MW, MH), 0)
md = ImageDraw.Draw(mask_img)

# вода: расширяем дилатацией, не от центроида
WAT_img = Image.new('1', (MW, MH), 0)
wd = ImageDraw.Draw(WAT_img)
for r in LAKE_RINGS:
    pp = poly_px(r)
    if pp: wd.polygon(pp, fill=1)
WAT = ndimage.binary_dilation(np.array(WAT_img, dtype=bool), iterations=int(5/MPX))
print('вода+5м: %.1f%%' % (100*WAT.mean()))

# площадки
for a in Ar:
    pp = poly_px(a[1])
    if pp: md.polygon(pp, fill=1)

# дороги — линии с шириной
ROADW = {0:14,1:12,2:10,3:8,4:5,5:6,6:2.5,7:2,8:2.5,9:3,10:4}
for cls, nmi, P in Rd:
    w = ROADW.get(cls, 4) + 2.0
    n = len(P)//2
    for k in range(n-1):
        a = to_px(P[k*2]*0.1*WS, P[k*2+1]*0.1*WS)
        b2 = to_px(P[(k+1)*2]*0.1*WS, P[(k+1)*2+1]*0.1*WS)
        md.line([a, b2], fill=1, width=max(1, int(w/MPX)))
# рельсы
for P in Ra:
    n = len(P)//2
    for k in range(n-1):
        a = to_px(P[k*2]*0.1*WS, P[k*2+1]*0.1*WS)
        b2 = to_px(P[(k+1)*2]*0.1*WS, P[(k+1)*2+1]*0.1*WS)
        md.line([a, b2], fill=1, width=3)

FORBID_OTHER = np.array(mask_img, dtype=bool)
print('дороги/площадки: %.1f%%' % (100*FORBID_OTHER.mean()))

# ИТОГ: дерево нельзя, если ближе 6 м к дому, или это вода, или дорога/площадка
TREE_FORBID = (DIST_BLD < 6.0) | WAT | FORBID_OTHER
print('итого запрещено под лес: %.1f%%' % (100*TREE_FORBID.mean()))
FORBID = TREE_FORBID

# ============ ЗОНЫ ПОЛЬЗОВАТЕЛЯ (data/zones.geojson) ============
# Правки биомов вручную: полигоны в WGS84 (lat/lon), как их рисует JOSM/geojson.io.
# kind: forest | forest_clear | no_forest | meadow | swamp | wasteland | yard
# density (для forest): 0..1, по умолчанию 1.0
# Приоритет: последняя зона в файле перекрывает предыдущие.
ZONES_PATH = os.path.join(ROOT, 'data', 'zones.geojson')
ZONES = []
if os.path.exists(ZONES_PATH):
    _zj = json.load(open(ZONES_PATH, encoding='utf-8'))
    for _f in _zj.get('features', []):
        _p = _f.get('properties') or {}
        _g = _f.get('geometry') or {}
        if _g.get('type') != 'Polygon': continue
        _k = _p.get('kind')
        if not _k: continue
        _ring = _g['coordinates'][0]
        _dm = [to_dm(la, lo) for lo, la in _ring]        # GeoJSON = lon,lat
        if len(_dm) < 3: continue
        ZONES.append({'kind': _k, 'density': float(_p.get('density', 1.0)), 'P': _dm})
    print('зоны: %d полигонов из data/zones.geojson' % len(ZONES))
else:
    print('зоны: data/zones.geojson нет — только OSM + WorldCover')

def _point_in_poly(x, z, P):
    """P — список (x,z) в дециметрах."""
    ins = False; n = len(P); j = n - 1
    for i in range(n):
        xi, zi = P[i]; xj, zj = P[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi) + xi):
            ins = not ins
        j = i
    return ins

def zone_at(x_dm, z_dm):
    """Возвращает (kind, density) для точки или (None, None)."""
    for zn in reversed(ZONES):
        if _point_in_poly(x_dm, z_dm, zn['P']):
            return zn['kind'], zn['density']
    return None, None

# ============ ЛЕС ============
wc = np.load(WC_PATH)
wcmeta = __import__('pickle').load(open(WC_META,'rb'))
wtr = wcmeta['transform']
WC_H, WC_W = wc.shape

lat_grid = np.zeros((NZ, NX), dtype=np.float32)
lon_grid = np.zeros((NZ, NX), dtype=np.float32)
for i in range(NZ):
    for j in range(NX):
        la, lo = world_to_latlon(gx[j], gz[i])
        lat_grid[i,j] = la; lon_grid[i,j] = lo

wj = ((lon_grid - wtr.c) / abs(wtr.a)).astype(int)
wi = ((wtr.f - lat_grid) / abs(wtr.e)).astype(int)
wj = np.clip(wj, 0, WC_W-1); wi = np.clip(wi, 0, WC_H-1)
CLS = wc[wi, wj]

def species_noise(N, seed):
    rs = np.random.default_rng(seed)
    small = rs.random((N, N))
    big = ndimage.zoom(small, (NZ/N, NX/N), order=3)
    return big[:NZ, :NX]

nA = species_noise(24, 11)
nB = species_noise(80, 22)   # v0.1.226: было 40 — пятна пород были слишком крупными

PROB = np.zeros((NZ, NX), dtype=np.float32)
PROB[CLS == 10] = 1.00
PROB[CLS == 90] = 0.30
PROB[CLS == 20] = 0.22
PROB[CLS == 30] = 0.10
# кластеризация: множитель 0.15..1.6 по низкочастотному шуму
PROB *= (0.05 + 1.25 * nA)

# зоны пользователя перекрывают WorldCover
if ZONES:
    _zi = _zj = 0
    _applied = {}
    for i in range(NZ):
        for j in range(NX):
            xm = gx[j]; zm = gz[i]
            k, d = zone_at(xm*10, zm*10)
            if k is None: continue
            _applied[k] = _applied.get(k, 0) + 1
            if   k == 'forest':       PROB[i,j] = max(PROB[i,j], d)
            elif k == 'forest_clear': PROB[i,j] = 0.0
            elif k == 'no_forest':    PROB[i,j] = 0.0
            elif k == 'meadow':       PROB[i,j] = min(PROB[i,j], 0.06)
            elif k == 'swamp':        PROB[i,j] = min(max(PROB[i,j], 0.25), 0.5)
            elif k == 'wasteland':    PROB[i,j] = 0.0
            elif k == 'yard':         PROB[i,j] = 0.0
    print('зоны применены:', {k: v for k, v in sorted(_applied.items())})

rng = np.random.default_rng(20241103)
STEP = 9.0
trees = []
nCand = 0
zm_ = z0m
while zm_ < z1m:
    xm_ = x0m
    while xm_ < x1m:
        nCand += 1
        px = xm_ + (rng.random()-0.5)*STEP*0.95
        pz = zm_ + (rng.random()-0.5)*STEP*0.95
        fi, fj = world_to_idx(px, pz)
        i = int(fi); j = int(fj)
        if i < 0 or i >= NZ or j < 0 or j >= NX:
            xm_ += STEP; continue
        pr = PROB[i,j]
        if pr <= 0.01 or rng.random() > pr:
            xm_ += STEP; continue
        # маска запрета (растр 2 м)
        mi = int((pz - z0m)/MPX); mj = int((px - x0m)/MPX)
        if mi < 0 or mi >= MH or mj < 0 or mj >= MW:
            xm_ += STEP; continue
        if FORBID[mi, mj]:
            xm_ += STEP; continue
        # порода по шуму → пятна
        # пороги подобраны под распределение шума, не под "красивые" числа
        v = nB[i,j] + (rng.random()-0.5)*0.22
        if   v > 0.40: sp = 0      # сосна      ~60%
        elif v > 0.20: sp = 1      # лиственница ~25%
        else:          sp = 2      # берёза      ~15%
        trees.append((round(px*10), round(pz*10), sp))
        xm_ += STEP
    zm_ += STEP

print('кандидатов %d, посажено %d' % (nCand, len(trees)))
arr = np.array(trees, dtype=np.int32)
CH = 400.0
chunks = {}
for row in arr:
    cx = int(math.floor(row[0]*0.1*WS/CH)); cz = int(math.floor(row[1]*0.1*WS/CH))
    chunks.setdefault((cx,cz), []).append(row)
import base64
out = []
for (cx,cz), rows in chunks.items():
    a = np.array(rows, dtype=np.int32)
    mnx = int(a[:,0].min()); mnz = int(a[:,1].min())
    dx16 = (a[:,0]-mnx).astype(np.uint16)
    dz16 = (a[:,1]-mnz).astype(np.uint16)
    sp8 = a[:,2].astype(np.uint8)
    out.append({'cx':cx,'cz':cz,'n':len(rows),'minx':mnx,'minz':mnz,
                'd': base64.b64encode(dx16.tobytes()+dz16.tobytes()+sp8.tobytes()).decode()})
forest = {'ch': out, 'chunkSize': CH}
open(outp('FOREST.json'),'w',encoding='utf-8').write(json.dumps(forest, separators=(',',':')))
print('FOREST: %d в %d чанках, %.1f MB' % (len(trees), len(out), os.path.getsize(outp('FOREST.json'))/1e6))

# ============ СПАВНЫ ============
def world_of(nds):
    return [(to_dm(*nodes[n])[0]*0.1*WS, to_dm(*nodes[n])[1]*0.1*WS) for n in nds]

h24 = dk = None
for wid, nds, t in ways:
    if wid == '55554610':
        p = world_of(nds); h24 = (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p))
    if wid == '94713050':
        p = world_of(nds); dk = (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p))

HW_SET = set(HW.keys())
def nearest_road(tx, tz):
    best = None
    for wid, nds, t in ways:
        if t.get('highway') not in HW_SET: continue
        p = world_of(nds)
        for i in range(len(p)-1):
            ax, az = p[i]; bx, bz = p[i+1]
            dxx, dzz = bx-ax, bz-az; l2 = dxx*dxx+dzz*dzz
            tt = ((tx-ax)*dxx + (tz-az)*dzz)/l2 if l2 else 0
            tt = max(0, min(1, tt))
            d = math.hypot(tx-(ax+dxx*tt), tz-(az+dzz*tt))
            if best is None or d < best[0]: best = (d, ax+dxx*tt, az+dzz*tt)
    return best

r24 = nearest_road(*h24)
yaw24 = math.atan2(-(h24[0]-r24[1]), -(h24[1]-r24[2]))

bc = np.array([(sum(b[3][k] for k in range(0,len(b[3]),2))/(len(b[3])//2)*0.1*WS,
                sum(b[3][k] for k in range(1,len(b[3])-1,2))/(len(b[3])//2)*0.1*WS) for b in B_])
best_old = None
for wid, nds, t in ways:
    if 'ленина' not in (t.get('name') or '').lower(): continue
    p = world_of(nds)
    for i in range(len(p)-1):
        mx = (p[i][0]+p[i+1][0])/2; mz = (p[i][1]+p[i+1][1])/2
        d = int((np.hypot(bc[:,0]-mx, bc[:,1]-mz) < 120).sum())
        if best_old is None or d > best_old[0]:
            best_old = (d, mx, mz, math.atan2(-(p[i+1][0]-p[i][0]), -(p[i+1][1]-p[i][1])))

alllake = np.array([(r[k]*0.1*WS, r[k+1]*0.1*WS) for r in LAKE_RINGS for k in range(0,len(r),2)])
dd = np.hypot(alllake[:,0]-dk[0], alllake[:,1]-dk[1])
shore = alllake[dd.argmin()]
lake_c = alllake.mean(axis=0)

def h_at(xm, zm):
    fi, fj = world_to_idx(xm, zm)
    i = max(0, min(NZ-1, int(round(fi)))); j = max(0, min(NX-1, int(round(fj))))
    return float(H[i,j])

SP = {
  'old':  {'x': round(best_old[1],1), 'z': round(best_old[2],1), 'yaw': round(best_old[3],4)},
  'len':  {'x': round(r24[1],1),      'z': round(r24[2],1),      'yaw': round(yaw24,4)},
  'lake': {'x': round(float(shore[0]),1), 'z': round(float(shore[1]),1),
           'yaw': round(math.atan2(-(lake_c[0]-shore[0]), -(lake_c[1]-shore[1])),4)},
}
for k in SP: SP[k]['y'] = round(h_at(SP[k]['x'], SP[k]['z']), 2)
json.dump(SP, open(outp('spawns.json'),'w'), ensure_ascii=False)
print('спавны:', json.dumps(SP, ensure_ascii=False))

sx, sz = dk[0]-6, dk[1]+26
json.dump({'x': round(sx,1), 'z': round(sz,1), 'y': round(h_at(sx,sz),2)},
          open(outp('statue.json'),'w'))
print('статуя у ДК: %.0f, %.0f' % (sx, sz))
print('=== ГОТОВО ===')
print('ЭТАЖНОСТЬ по источникам:', LV_STATS)
