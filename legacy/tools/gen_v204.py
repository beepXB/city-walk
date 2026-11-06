#!/usr/bin/env python3
"""Генератор данных v1.1.204: фиксированное начало, озеро Городское, DSM-рельеф, лес спрайтами."""
import xml.etree.ElementTree as ET, json, math, os
import numpy as np

# ============ ФИКСИРОВАННОЕ НАЧАЛО КООРДИНАТ ============
# Из меша k26.glb, узел Cube: translation = [-10411933, 0, 7608072.5]
# НИКОГДА не пересчитывать из данных!
OX = 10411933.0
OY = 7608072.5
WS = 0.55559   # worldScale: Mercator -> реальные метры

R = 6378137.0
def merc(lat, lon):
    return R * math.radians(lon), R * math.log(math.tan(math.pi/4 + math.radians(lat)/2))

def to_dm(lat, lon):
    """lat/lon -> дециметры от фиксированного начала, с минусом по Z (glTF: север = -Z)"""
    x, y = merc(lat, lon)
    return round((x - OX) * 10), round(-(y - OY) * 10)

# ============ ГРАНИЦЫ КАРТЫ ============
PTS = [(56.220722, 93.462702), (56.271711, 93.462176),
       (56.271760, 93.566022), (56.219501, 93.572069)]
LAT0 = min(p[0] for p in PTS); LAT1 = max(p[0] for p in PTS)
LON0 = min(p[1] for p in PTS); LON1 = max(p[1] for p in PTS)

# ============ ПАРСИНГ OSM ============
nodes = {}; ways = []; rels = {}
for ev, el in ET.iterparse('/tmp/cw2/map/map.osm', events=('end',)):
    if el.tag == 'node':
        try: nodes[el.get('id')] = (float(el.get('lat')), float(el.get('lon')))
        except: pass
        el.clear()
    elif el.tag == 'way':
        nds = [n.get('ref') for n in el.findall('nd')]
        tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
        ways.append((el.get('id'), nds, tags)); el.clear()
    elif el.tag == 'relation':
        mem = [(m.get('type'), m.get('ref'), m.get('role')) for m in el.findall('member')]
        tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
        rels[el.get('id')] = (mem, tags); el.clear()

print('OSM: nodes %d ways %d rels %d' % (len(nodes), len(ways), len(rels)))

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

def area_world(P):
    """площадь в м² для списка [x,z,...] в дециметрах"""
    return area_m2(P)

# ============ КАТЕГОРИИ ЗДАНИЙ ============
BCAT = {'apartments':0,'dormitory':1,'house':2,'detached':2,'terrace':2,'bungalow':2,'semidetached_house':2,
 'garages':3,'garage':3,'shed':3,'carport':3,
 'industrial':4,'warehouse':4,'service':4,'roof':4,'construction':4,'greenhouse':4,'hut':4,'sty':4,'barn':4,'factory':4,'manufacture':4,
 'school':5,'kindergarten':6,'hospital':7,'clinic':7,
 'retail':8,'commercial':8,'kiosk':8,'supermarket':8,'office':8,'shop':8,
 'civic':9,'university':9,'public':9,'government':9,'chapel':9,'train_station':9,'college':9,'museum':9,'theatre':9}
HW = {'motorway':0,'trunk':0,'primary':0,'primary_link':0,'secondary':1,'secondary_link':1,
      'tertiary':2,'tertiary_link':2,'residential':3,'unclassified':3,'living_street':3,'road':3,
      'service':4,'track':4,'services':4,'pedestrian':5,'footway':6,'path':7,'steps':8,'cycleway':9,'crossing':10}

names = []; nidx = {}
def nm(s):
    if not s: return -1
    s = str(s).strip()
    if not s: return -1
    if s not in nidx:
        nidx[s] = len(names); names.append(s)
    return nidx[s]

B_ = []; Rd = []; Ar = []; Fe = []; Ra = []

# ============ ОЗЕРО ГОРОДСКОЕ (relation 19357767) ============
LAKE_RINGS = []
mem, tags = rels['19357767']
# way'и в relation НЕ замкнуты по отдельности — это фрагменты одного контура.
# Сначала склеиваем по общим узлам, потом переводим в координаты.
Wmap = {wid: nds for wid, nds, t in ways}
frags = []
for typ, ref, role in mem:
    if typ != 'way' or role != 'outer': continue
    if ref in Wmap: frags.append(list(Wmap[ref]))

used = [False]*len(frags)
raw_rings = []
for i in range(len(frags)):
    if used[i]: continue
    used[i] = True
    cur = list(frags[i])
    changed = True
    while changed and cur[0] != cur[-1]:
        changed = False
        for j in range(len(frags)):
            if used[j]: continue
            f = frags[j]
            if f[0] == cur[-1]:        cur += f[1:]
            elif f[-1] == cur[-1]:     cur += f[-2::-1]
            elif f[-1] == cur[0]:      cur = f[:-1] + cur
            elif f[0] == cur[0]:       cur = f[::-1][:-1] + cur
            else: continue
            used[j] = True; changed = True; break
    raw_rings.append(cur)

for ring in raw_rings:
    if len(ring) < 4: continue
    if ring[0] != ring[-1]: ring.append(ring[0])   # замыкаем
    P = []
    ok = True
    for n in ring:
        if n not in nodes: ok = False; break
        x, z = to_dm(*nodes[n])
        P += [x, z]
    if not ok or len(P) < 8: continue
    if len(P) % 2: P = P[:-1]
    LAKE_RINGS.append(P)
print('Озеро Городское: %d колец, %.0f га' % (len(LAKE_RINGS), sum(area_m2(r+[r[0],r[1]]) for r in LAKE_RINGS)/10000))
for i, r in enumerate(LAKE_RINGS):
    print('   кольцо %d: %d точек, %.1f га' % (i, len(r)//2, area_m2(r+[r[0],r[1]])/10000))

# ============ ОБХОД WAY ============
for wid, nds, t in ways:
    P = Pt(nds)
    if not P or len(P) < 4: continue
    bt = t.get('building')
    if bt:
        if not closed(P): continue
        poly = P[:-2]; A = area_m2(P)
        if A < 25: continue
        cat = BCAT.get(bt)
        try: lv = int(float(t.get('building:levels', 0)))
        except: lv = 0
        if cat is None: cat = 0 if lv >= 5 else (2 if lv >= 1 else 10)
        if lv <= 0: lv = {0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}.get(cat, 2)
        if cat in (0,1) and lv < 2: lv = 2
        if cat == 3 and lv > 1: lv = 1
        B_.append([cat, lv, nm(t.get('name') or t.get('addr:street')), poly])
        continue
    hw = t.get('highway')
    if hw and hw in HW:
        Rd.append([HW[hw], nm(t.get('name')), P]); continue
    if t.get('railway') in ('rail','narrow_gauge','light_rail'):
        Ra.append(P); continue
    if t.get('barrier') in ('fence','wall','hedge','retaining_wall'):
        Fe.append([1 if t.get('barrier') == 'wall' else 0, P]); continue
    le = t.get('leisure'); am = t.get('amenity'); lu = t.get('landuse')
    if le in ('pitch','stadium','sports_centre','track') and closed(P): Ar.append([1,P[:-2]]); continue
    if le == 'playground' and closed(P): Ar.append([2,P[:-2]]); continue
    if am == 'parking' and closed(P): Ar.append([0,P[:-2]]); continue
    if lu == 'garages' and closed(P): Ar.append([3,P[:-2]]); continue

print('CITY: B %d R %d A %d F %d T %d names %d' % (len(B_), len(Rd), len(Ar), len(Fe), len(Ra), len(names)))

CITY = {'n': names, 'b': B_, 'r': Rd, 'a': Ar, 'f': Fe, 't': Ra, 'w': LAKE_RINGS}
cityjson = json.dumps(CITY, ensure_ascii=False, separators=(',', ':'))
open('/home/user/CITY.json', 'w', encoding='utf-8').write(cityjson)
print('CITY.json %.2f MB' % (len(cityjson)/1e6))

# ============ РЕЛЬЕФ ============
dem = np.load('/home/user/dem_raw.npy').astype(np.float64)
dm = json.load(open('/home/user/dem_meta.json'))
DH, DW = dem.shape

def dem_at(lat, lon):
    """билинейная выборка из DEM"""
    fx = (lon - dm['left']) / (dm['right'] - dm['left']) * (DW - 1)
    fy = (dm['top'] - lat) / (dm['top'] - dm['bottom']) * (DH - 1)
    x0 = int(max(0, min(DW-2, math.floor(fx)))); y0 = int(max(0, min(DH-2, math.floor(fy))))
    tx = fx - x0; ty = fy - y0
    return (dem[y0,x0]*(1-tx)*(1-ty) + dem[y0,x0+1]*tx*(1-ty) +
            dem[y0+1,x0]*(1-tx)*ty + dem[y0+1,x0+1]*tx*ty)

# сетка рельефа в мире (метры), покрывает карту с запасом
x0m = -4600; x1m = 2800
z0m = -2900; z1m = 3500
GRID_N = 160
gx = np.linspace(x0m, x1m, GRID_N)
gz = np.linspace(z0m, z1m, GRID_N)

# обратный пересчёт world m -> lat/lon
def world_to_latlon(xm, zm):
    mx = xm / WS + OX
    my = -zm / WS + OY
    lon = math.degrees(mx / R)
    lat = math.degrees(2*math.atan(math.exp(my/R)) - math.pi/2)
    return lat, lon

H = np.zeros((GRID_N, GRID_N))
for i, zm in enumerate(gz):
    for j, xm in enumerate(gx):
        lat, lon = world_to_latlon(xm, zm)
        H[i,j] = dem_at(lat, lon)

print('Рельеф: %.0f..%.0f м' % (H.min(), H.max()))

# сглаживание 3x3 (медиана + среднее)
def smooth(A, k=1):
    out = A.copy()
    for _ in range(k):
        P = np.pad(out, 1, mode='edge')
        out = (P[:-2,:-2]+P[:-2,1:-1]+P[:-2,2:]+
               P[1:-1,:-2]+P[1:-1,1:-1]+P[1:-1,2:]+
               P[2:,:-2]+P[2:,1:-1]+P[2:,2:]) / 9.0
    return out
H = smooth(H, 2)
print('после сглаживания: %.0f..%.0f м' % (H.min(), H.max()))

# ============ ВЫРАВНИВАНИЕ ПЛОЩАДОК ПОД ДОМАМИ ============
def grid_idx(xm, zm):
    j = (xm - x0m) / (x1m - x0m) * (GRID_N - 1)
    i = (zm - z0m) / (z1m - z0m) * (GRID_N - 1)
    return i, j

pads = []
for b in B_:
    P = b[3]
    cells = []
    n = len(P)//2
    # высоты в углах и центре
    for k in range(0, len(P), 2):
        xm = P[k]*0.1*WS; zm = P[k+1]*0.1*WS
        i, j = grid_idx(xm, zm)
        if 0 <= i <= GRID_N-1 and 0 <= j <= GRID_N-1:
            cells.append(H[int(i),int(j)])
    if not cells: continue
    pad = float(np.median(cells))
    pads.append((P, pad))

print('площадок под домами: %d' % len(pads))

# впечатываем площадки в сетку с плавным краем
RADIUS_PAD = 6.0   # м, переход по краю
for P, pad in pads:
    xs = [P[k] for k in range(0, len(P), 2)]
    zs = [P[k+1] for k in range(1, len(P)-1, 2)]
    xm0 = min(xs)*0.1*WS - RADIUS_PAD; xm1 = max(xs)*0.1*WS + RADIUS_PAD
    zm0 = min(zs)*0.1*WS - RADIUS_PAD; zm1 = max(zs)*0.1*WS + RADIUS_PAD
    i0, j0 = grid_idx(xm0, zm0); i1, j1 = grid_idx(xm1, zm1)
    i0 = max(0, int(i0)); i1 = min(GRID_N-1, int(i1)+1)
    j0 = max(0, int(j0)); j1 = min(GRID_N-1, int(j1)+1)
    for i in range(i0, i1+1):
        for j in range(j0, j1+1):
            xm = gx[j]; zm = gz[i]
            # расстояние до полигона
            best = 1e9; inside = False
            n = len(P)//2
            for a in range(n):
                b2 = (a+1) % n
                ax = P[a*2]*0.1*WS; az = P[a*2+1]*0.1*WS
                bx = P[b2*2]*0.1*WS; bz = P[b2*2+1]*0.1*WS
                dx = bx-ax; dz = bz-az; l2 = dx*dx+dz*dz
                tt = ((xm-ax)*dx + (zm-az)*dz)/l2 if l2 > 0 else 0
                tt = max(0, min(1, tt))
                qx = ax+dx*tt; qz = az+dz*tt
                d = math.hypot(xm-qx, zm-qz)
                if d < best: best = d
                # луч
                if (az > zm) != (bz > zm):
                    xi = (bx-ax)*(zm-az)/(bz-az)+ax
                    if xm < xi: inside = not inside
            if inside: w = 1.0
            elif best < RADIUS_PAD: w = 1.0 - best/RADIUS_PAD
            else: continue
            if w > 0:
                H[i,j] = H[i,j]*(1-w) + pad*w

print('площадки впечатаны. рельеф %.0f..%.0f м' % (H.min(), H.max()))

# ============ ВЫКАПЫВАНИЕ ЛОЖА ОЗЕРА ============
# DSM даёт поверхность воды как плоскость — надо опустить дно, иначе вода на уровне земли
if LAKE_RINGS:
    rim = []
    for P in LAKE_RINGS:
        for k in range(0, len(P), 2):
            i, j = grid_idx(P[k]*0.1*WS, P[k+1]*0.1*WS)
            i = max(0,min(GRID_N-1,int(round(i)))); j = max(0,min(GRID_N-1,int(round(j))))
            rim.append(H[i,j])
    rim_med = float(np.median(rim))
    rim_min = float(np.min(rim))
    water_level = rim_min - 0.5
    print('берег: медиана %.1f, минимум %.1f -> уровень воды %.1f' % (rim_med, rim_min, water_level))

    # для каждой ячейки внутри озера: глубина по расстоянию до кромки
    carved = 0
    for i in range(GRID_N):
        for j in range(GRID_N):
            xm = gx[j]; zm = gz[i]
            inside = False; best = 1e9
            for P in LAKE_RINGS:
                n = len(P)//2
                for a in range(n):
                    b2 = (a+1) % n
                    ax = P[a*2]*0.1*WS; az = P[a*2+1]*0.1*WS
                    bx = P[b2*2]*0.1*WS; bz = P[b2*2+1]*0.1*WS
                    dx = bx-ax; dz = bz-az; l2 = dx*dx+dz*dz
                    tt = ((xm-ax)*dx + (zm-az)*dz)/l2 if l2 > 0 else 0
                    tt = max(0, min(1, tt))
                    d = math.hypot(xm-(ax+dx*tt), zm-(az+dz*tt))
                    if d < best: best = d
                    if (az > zm) != (bz > zm):
                        if xm < (bx-ax)*(zm-az)/(bz-az)+ax: inside = not inside
            if not inside: continue
            # глубина: 0.6 м у кромки, до 4 м в центре
            depth = min(4.0, 0.6 + best*0.09)
            target = water_level - depth
            if H[i,j] > target:
                H[i,j] = target
                carved += 1
    print('ложе выкопано: %d ячеек' % carved)

# ============ ЭКСПОРТ РЕЛЬЕФА ============
# квантование: (значение - 100) * 10 -> int16
Hq = np.round((H - 100.0) * 10).astype(np.int16)
terrain = {
    'x0': x0m, 'z0': z0m, 'dx': (x1m-x0m)/(GRID_N-1), 'dz': (z1m-z0m)/(GRID_N-1),
    'n': GRID_N, 'base': 100.0, 'scale': 10.0,
    'wy': round(float(water_level), 2) if LAKE_RINGS else 0,
    'h': Hq.flatten().tolist()
}
tj = json.dumps(terrain, separators=(',',':'))
open('/home/user/TERRAIN.json','w',encoding='utf-8').write(tj)
print('TERRAIN.json %.2f MB' % (len(tj)/1e6))

# ============ ЛЕС ============
wc = np.load('/tmp/wc.npy')
wcmeta = __import__('pickle').load(open('/tmp/wc_meta.pkl','rb'))
wtr = wcmeta['transform']
WC_H, WC_W = wc.shape

def wc_at(lat, lon):
    """класс WorldCover в точке"""
    j = int((lon - wtr.c) / abs(wtr.a))
    i = int((wtr.f - lat) / abs(wtr.e))
    if 0 <= i < WC_H and 0 <= j < WC_W:
        return int(wc[i,j])
    return 0

# плотность деревьев по классу
def tree_prob(cls):
    return {10: 1.0, 90: 0.35, 30: 0.12, 20: 0.25}.get(cls, 0.0)

# маска запрета: дома, дороги, вода, площадки
print('строю маску запрета...')
FORBID = np.zeros((160,160), dtype=bool)   # сетка 160x160 по тем же границам
def forb_idx(xm, zm):
    j = int((xm - x0m)/(x1m-x0m)*(159))
    i = int((zm - z0m)/(z1m-z0m)*(159))
    return i, j

def rasterize(P, grid, val=True):
    n = len(P)//2
    xs = [P[k]*0.1*WS for k in range(0,len(P),2)]
    zs = [P[k+1]*0.1*WS for k in range(1,len(P)-1,2)]
    xmn, xmx = min(xs), max(xs); zmn, zmx = min(zs), max(zs)
    i0,j0 = forb_idx(xmn,zmn); i1,j1 = forb_idx(xmx,zmx)
    i0=max(0,int(i0)-1); i1=min(159,int(i1)+1); j0=max(0,int(j0)-1); j1=min(159,int(j1)+1)
    for i in range(i0,i1+1):
        for j in range(j0,j1+1):
            xm = x0m + (j+0.5)/160*(x1m-x0m)
            zm = z0m + (i+0.5)/160*(z1m-z0m)
            ins=False
            for a in range(n):
                b2=(a+1)%n
                ax=P[a*2]*0.1*WS; az=P[a*2+1]*0.1*WS
                bx=P[b2*2]*0.1*WS; bz=P[b2*2+1]*0.1*WS
                if (az>zm)!=(bz>zm):
                    if xm < (bx-ax)*(zm-az)/(bz-az)+ax: ins=not ins
            if ins: grid[i,j]=val

for b in B_: rasterize(b[3], FORBID, True)
for R_ in Rd: rasterize(R_[2], FORBID, True)
for r in LAKE_RINGS: rasterize(r, FORBID, True)
for a in Ar: rasterize(a[1], FORBID, True)
print('маска запрета: %.1f%% площади' % (100*FORBID.mean()))

# посадка деревьев
rng = np.random.default_rng(20241103)
STEP = 9.5     # м между кандидатами
trees = []     # [x_dm, z_dm, species, scale_byte]
SPECIES = []   # 0 сосна, 1 лиственница, 2 берёза
PROB = [0.60, 0.25, 0.15]

nCand = 0; nPlaced = 0
zm = z0m
while zm < z1m:
    xm = x0m
    while xm < x1m:
        nCand += 1
        # джиттер, чтобы не было сетки
        px = xm + (rng.random()-0.5)*STEP*0.9
        pz = zm + (rng.random()-0.5)*STEP*0.9
        lat, lon = world_to_latlon(px, pz)
        cls = wc_at(lat, lon)
        pr = tree_prob(cls)
        if pr <= 0:
            xm += STEP; continue
        # маска запрета
        i, j = forb_idx(px, pz)
        if 0 <= i < 160 and 0 <= j < 160 and FORBID[i,j]:
            xm += STEP; continue
        if rng.random() > pr:
            xm += STEP; continue
        sp = 0 if rng.random() < 0.60 else (1 if rng.random() < 0.625 else 2)
        # в мире дм
        trees.append([round(px*10), round(pz*10), sp, 0])
        nPlaced += 1
        xm += STEP
    zm += STEP

print('кандидатов %d, посажено %d деревьев' % (nCand, nPlaced))

# упаковка по чанкам 400x400 м для frustum culling
import base64
arr = np.array(trees, dtype=np.int32)
CH = 400.0
chunks = {}
for row in arr:
    xm = row[0]*0.1*WS; zm = row[1]*0.1*WS
    cx = int(math.floor(xm/CH)); cz = int(math.floor(zm/CH))
    chunks.setdefault((cx,cz), []).append(row)
out_chunks = []
for (cx,cz), rows in chunks.items():
    a = np.array(rows, dtype=np.int32)
    mnx = int(a[:,0].min()); mnz = int(a[:,1].min())
    dx16 = (a[:,0]-mnx).astype(np.uint16)
    dz16 = (a[:,1]-mnz).astype(np.uint16)
    sp8 = a[:,2].astype(np.uint8)
    buf = dx16.tobytes() + dz16.tobytes() + sp8.tobytes()
    out_chunks.append({'cx':cx, 'cz':cz, 'n':len(rows), 'minx':mnx, 'minz':mnz,
                       'd':base64.b64encode(buf).decode()})
tot_b64 = sum(len(c['d']) for c in out_chunks)
print('лес: %d деревьев в %d чанках, %.0f KB' % (len(trees), len(out_chunks), tot_b64/1024))
forest = {'ch': out_chunks, 'chunkSize': CH}
fj = json.dumps(forest, separators=(',',':'))
open('/home/user/FOREST.json','w',encoding='utf-8').write(fj)
print('FOREST.json %.2f MB' % (len(fj)/1e6))

# ============ СПАВНЫ ============
def world_of(nds):
    out = []
    for n in nds:
        lat, lon = nodes[n]
        x, z = to_dm(lat, lon)
        out.append((x*0.1*WS, z*0.1*WS))
    return out

# дом 24 по 60 лет ВЛКСМ
h24 = None
for wid, nds, t in ways:
    if wid == '55554610':
        p = world_of(nds)
        h24 = (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p)); break
# ДК
dk = None
for wid, nds, t in ways:
    if wid == '94713050':
        p = world_of(nds)
        dk = (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p)); break

# дорога у дома 24
HW_SET = set(HW.keys())
def nearest_road(tx, tz):
    best = None
    for wid, nds, t in ways:
        if t.get('highway') not in HW_SET: continue
        p = world_of(nds)
        if not p: continue
        for i in range(len(p)-1):
            ax, az = p[i]; bx, bz = p[i+1]
            dxx, dzz = bx-ax, bz-az; l2 = dxx*dxx + dzz*dzz
            tt = ((tx-ax)*dxx + (tz-az)*dzz)/l2 if l2 else 0
            tt = max(0, min(1, tt))
            qx, qz = ax+dxx*tt, az+dzz*tt
            d = math.hypot(tx-qx, tz-qz)
            if best is None or d < best[0]: best = (d, qx, qz)
    return best

r24 = nearest_road(h24[0], h24[1])
yaw24 = math.atan2(-(h24[0]-r24[1]), -(h24[1]-r24[2]))
print('спавн len: (%.1f, %.1f) yaw %.4f  dist %.1f' % (r24[1], r24[2], yaw24, r24[0]))

# старый город — улица Ленина, плотнейшее место
bc = [(sum(b[3][k] for k in range(0,len(b[3]),2))/(len(b[3])//2)*0.1*WS,
       sum(b[3][k] for k in range(1,len(b[3]),2))/(len(b[3])//2)*0.1*WS) for b in B_]
bc = np.array(bc)
best_old = None
for wid, nds, t in ways:
    n2 = t.get('name','')
    if 'ленина' not in n2.lower(): continue
    p = world_of(nds)
    for i in range(len(p)-1):
        mx = (p[i][0]+p[i+1][0])/2; mz = (p[i][1]+p[i+1][1])/2
        d = int((np.hypot(bc[:,0]-mx, bc[:,1]-mz) < 120).sum())
        if best_old is None or d > best_old[0]:
            dxx = p[i+1][0]-p[i][0]; dzz = p[i+1][1]-p[i][1]
            best_old = (d, mx, mz, math.atan2(-dxx, -dzz))
print('спавн old: (%.1f, %.1f) yaw %.4f dens %d' % (best_old[1], best_old[2], best_old[3], best_old[0]))

# берег озера — ближайшая к городу кромка
alllake = [q for r in LAKE_RINGS for q in [(r[k]*0.1*WS, r[k+1]*0.1*WS) for k in range(0,len(r),2)]]
alllake = np.array(alllake)
dist_to_dk = np.hypot(alllake[:,0]-dk[0], alllake[:,1]-dk[1])
shore = alllake[dist_to_dk.argmin()]

SP = {
    'old': {'x': round(best_old[1],1), 'z': round(best_old[2],1), 'yaw': round(best_old[3],4)},
    'len': {'x': round(r24[1],1),      'z': round(r24[2],1),      'yaw': round(yaw24,4)},
    'lake':{'x': round(float(shore[0]),1), 'z': round(float(shore[1]),1), 'yaw': 0.0},
}
# yaw на берегу — от берега к центру озера
lake_cx = float(alllake[:,0].mean()); lake_cz = float(alllake[:,1].mean())
SP['lake']['yaw'] = round(math.atan2(-(lake_cx-shore[0]), -(lake_cz-shore[1])), 4)
# высота в точках спавна
def h_at(xm, zm):
    i, j = grid_idx(xm, zm)
    i = max(0, min(GRID_N-1, int(round(i)))); j = max(0, min(GRID_N-1, int(round(j))))
    return float(H[i,j])
for k in SP:
    SP[k]['y'] = round(h_at(SP[k]['x'], SP[k]['z']), 2)
print('спавны:', json.dumps(SP, ensure_ascii=False))
json.dump(SP, open('/home/user/spawns.json','w'), ensure_ascii=False)

# ============ СТАТУЯ ============
statue = {'x': round(dk[0]-6, 1), 'z': round(dk[1]+26, 1), 'y': round(h_at(dk[0]-6, dk[1]+26),2)}
json.dump(statue, open('/home/user/statue.json','w'))
print('статуя:', statue)

print()
print('=== ГОТОВО ===')
print('фиксированное начало OX=%.1f OY=%.1f' % (OX, OY))
