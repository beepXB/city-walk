#!/usr/bin/env python3
"""v0.1.205: сетка 20 м, маски через растр, кластеризация леса."""
import xml.etree.ElementTree as ET, json, math, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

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
    if s not in nidx: nidx[s] = len(names); names.append(s)
    return nidx[s]

B_ = []; Rd = []; Ar = []; Fe = []; Ra = []

# ============ ОЗЕРО: склейка фрагментов ============
Wmap = {wid: nds for wid, nds, t in ways}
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
        try: lv = int(float(t.get('building:levels', 0)))
        except: lv = 0
        if cat is None: cat = 0 if lv >= 5 else (2 if lv >= 1 else 10)
        if lv <= 0: lv = {0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}.get(cat, 2)
        if cat in (0,1) and lv < 2: lv = 2
        if cat == 3 and lv > 1: lv = 1
        B_.append([cat, lv, nm(t.get('name') or t.get('addr:street')), poly]); continue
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

# ============ МУЛЬТИПОЛИГОНЫ ЗДАНИЙ (v0.1.216) ============
# Раньше здания собирались только из way. relation type=multipolygon с building=*
# терялись (школы №95/96/97/100/102/103/106/90 и ещё 4 здания).
# Берём внешние кольца, сшиваем, выбираем самое большое. Дыры (inner) пока игнорируем.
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
    if best is None: continue
    if area_m2(best) < 25: continue
    cat = BCAT.get(bt)
    try: lv = int(float(t.get('building:levels', 0)))
    except: lv = 0
    if cat is None: cat = 0 if lv >= 5 else (2 if lv >= 1 else 10)
    if lv <= 0: lv = {0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}.get(cat, 2)
    if cat in (0,1) and lv < 2: lv = 2
    if cat == 3 and lv > 1: lv = 1
    B_.append([cat, lv, nm(t.get('name') or t.get('addr:street')), best[:-2]]); n_mp += 1
print('мультиполигоны-здания: +%d' % n_mp)

print('CITY: B %d R %d A %d F %d T %d' % (len(B_), len(Rd), len(Ar), len(Fe), len(Ra)))

CITY = {'n': names, 'b': B_, 'r': Rd, 'a': Ar, 'f': Fe, 't': Ra, 'w': LAKE_RINGS}
open('/home/user/CITY.json','w',encoding='utf-8').write(json.dumps(CITY, ensure_ascii=False, separators=(',',':')))

# ============ РЕЛЬЕФ: сетка 20 м ============
dem = np.load('/home/user/dem_raw.npy').astype(np.float64)
dm = json.load(open('/home/user/dem_meta.json'))
DH, DW = dem.shape

def dem_at(lat, lon):
    fx = (lon - dm['left']) / (dm['right'] - dm['left']) * (DW - 1)
    fy = (dm['top'] - lat) / (dm['top'] - dm['bottom']) * (DH - 1)
    x0 = int(max(0, min(DW-2, math.floor(fx)))); y0 = int(max(0, min(DH-2, math.floor(fy))))
    tx = fx - x0; ty = fy - y0
    return (dem[y0,x0]*(1-tx)*(1-ty) + dem[y0,x0+1]*tx*(1-ty) +
            dem[y0+1,x0]*(1-tx)*ty + dem[y0+1,x0+1]*tx*ty)

# СЕТКА 20 м, выровнена по кратным 20
STEP_M = 20.0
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

# сглаживание

def smooth(A, k=1):
    out = A.copy()
    for _ in range(k):
        P = np.pad(out, 1, mode='edge')
        out = (P[:-2,:-2]+P[:-2,1:-1]+P[:-2,2:]+
               P[1:-1,:-2]+P[1:-1,1:-1]+P[1:-1,2:]+
               P[2:,:-2]+P[2:,1:-1]+P[2:,2:]) / 9.0
    return out
H = smooth(H, 2)
print('сглажено: %.0f..%.0f м' % (H.min(), H.max()))

def world_to_idx(xm, zm):
    return (zm - z0m) / STEP_M, (xm - x0m) / STEP_M

# ============ ПЛОЩАДКИ ПОД ДОМАМИ ============
pads = 0
for b in B_:
    P = b[3]; n = len(P)//2
    vs = []
    for k in range(n):
        xm = P[k*2]*0.1*WS; zm = P[k*2+1]*0.1*WS
        fi, fj = world_to_idx(xm, zm)
        i0 = max(0, int(math.floor(fi))); i1 = min(NZ-1, int(math.ceil(fi)))
        j0 = max(0, int(math.floor(fj))); j1 = min(NX-1, int(math.ceil(fj)))
        for i in range(i0, i1+1):
            for j in range(j0, j1+1):
                vs.append(H[i,j])
    if not vs: continue
    pad = float(np.percentile(vs, 25))   # ближе к минимуму, но не экстремум
    xs = [P[k] for k in range(0, len(P), 2)]
    zs = [P[k+1] for k in range(1, len(P)-1, 2)]
    fxm0 = min(xs)*0.1*WS - 5; fxm1 = max(xs)*0.1*WS + 5
    fzm0 = min(zs)*0.1*WS - 5; fzm1 = max(zs)*0.1*WS + 5
    i0, j0 = world_to_idx(fxm0, fzm0); i1, j1 = world_to_idx(fxm1, fzm1)
    i0 = max(0,int(i0)); i1 = min(NZ-1,int(i1)); j0 = max(0,int(j0)); j1 = min(NX-1,int(j1))
    for i in range(i0, i1+1):
        for j in range(j0, j1+1):
            xm = gx[j]; zm = gz[i]
            best = 1e9
            for a in range(n):
                b2 = (a+1) % n
                ax = P[a*2]*0.1*WS; az = P[a*2+1]*0.1*WS
                bx = P[b2*2]*0.1*WS; bz = P[b2*2+1]*0.1*WS
                dx = bx-ax; dz = bz-az; l2 = dx*dx+dz*dz
                tt = ((xm-ax)*dx + (zm-az)*dz)/l2 if l2 > 0 else 0
                tt = max(0, min(1, tt))
                d = math.hypot(xm-(ax+dx*tt), zm-(az+dz*tt))
                if d < best: best = d
            if best < 5.0:
                w = 1.0 - best/5.0
                H[i,j] = H[i,j]*(1-w) + pad*w
    pads += 1
print('площадок: %d' % pads)

# ============ ВЫКАПЫВАНИЕ ЛОЖА ОЗЕРА (через PIL + distance transform) ============
if LAKE_RINGS:
    # растр в 2 м/px по сетке рельефа
    SUB = 2   # 1 узел сетки = 2 px
    W2 = (NX-1)*SUB + 1; H2 = (NZ-1)*SUB + 1
    img = Image.new('1', (W2, H2), 0)
    dr = ImageDraw.Draw(img)
    for P in LAKE_RINGS:
        poly = [((P[k]*0.1*WS - x0m)/STEP_M*SUB, (P[k+1]*0.1*WS - z0m)/STEP_M*SUB)
                for k in range(0, len(P), 2)]
        if len(poly) >= 3: dr.polygon(poly, fill=1)
    mask = np.array(img, dtype=bool)
    # расстояние до кромки в метрах
    dist_px = ndimage.distance_transform_edt(mask)
    dist_m = dist_px * (STEP_M / SUB)

    rim = H[mask[::SUB, ::SUB]]
    if rim.size:
        water_level = float(np.percentile(rim, 5)) - 0.5
        # прорежать до узлов сетки
        m2 = mask[::SUB, ::SUB][:NZ, :NX]
        d2 = dist_m[::SUB, ::SUB][:NZ, :NX]
        if m2.shape != H.shape:
            pad_i = H.shape[0]-m2.shape[0]; pad_j = H.shape[1]-m2.shape[1]
            m2 = np.pad(m2, ((0,max(0,pad_i)),(0,max(0,pad_j))), mode='edge')[:H.shape[0],:H.shape[1]]
            d2 = np.pad(d2, ((0,max(0,pad_i)),(0,max(0,pad_j))), mode='edge')[:H.shape[0],:H.shape[1]]
        depth = np.minimum(4.0, 0.5 + d2*0.10)
        target = water_level - depth
        carve = m2 & (H > target)
        H[carve] = target[carve]
        print('берег %.1f -> вода %.1f, выкопано %d узлов' % (np.percentile(rim,5), water_level, carve.sum()))
    else:
        water_level = float(H.min())
else:
    water_level = 0.0

Hq = np.round((H - 100.0) * 10).astype(np.int16)
terrain = {'x0': x0m, 'z0': z0m, 'dx': STEP_M, 'dz': STEP_M,
           'n': NX, 'm': NZ, 'base': 100.0, 'scale': 10.0,
           'wy': round(float(water_level), 2), 'h': Hq.flatten().tolist()}
open('/home/user/TERRAIN.json','w',encoding='utf-8').write(json.dumps(terrain, separators=(',',':')))
print('TERRAIN.json %.2f MB' % (os.path.getsize('/home/user/TERRAIN.json')/1e6))

# ============ МАСКА ЗАПРЕТА: растр 2 м ============
MPX = 2.0
MW = int(round((x1m - x0m) / MPX)) + 1
MH = int(round((z1m - z0m) / MPX)) + 1

def to_px(xm, zm):
    return ((xm - x0m)/MPX, (zm - z0m)/MPX)

mask_img = Image.new('1', (MW, MH), 0)
md = ImageDraw.Draw(mask_img)

def draw_poly(P, val=1, expand=0.0):
    poly = []
    n = len(P)//2
    xs = [P[k]*0.1*WS for k in range(0,len(P),2)]
    zs = [P[k+1]*0.1*WS for k in range(1,len(P)-1,2)]
    if not xs or not zs: return
    cx = sum(xs)/len(xs); cz = sum(zs)/len(zs)
    for k in range(n):
        xm = P[k*2]*0.1*WS; zm = P[k*2+1]*0.1*WS
        if expand > 0:
            dx = xm-cx; dz = zm-cz; L = math.hypot(dx,dz) or 1
            xm += dx/L*expand; zm += dz/L*expand
        poly.append(to_px(xm, zm))
    if len(poly) >= 3: md.polygon(poly, fill=val)

# дома (+1 м отступ)
for b in B_: draw_poly(b[3], 1, expand=1.0)
# вода (+0.5)
for r in LAKE_RINGS: draw_poly(r, 1, expand=0.5)
# площадки
for a in Ar: draw_poly(a[1], 1, expand=1.0)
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

FORBID = np.array(mask_img, dtype=bool)
print('маска: %.1f%% запрещено' % (100*FORBID.mean()))

# ============ ЛЕС ============
wc = np.load('/tmp/wc.npy')
wcmeta = __import__('pickle').load(open('/tmp/wc_meta.pkl','rb'))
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
nB = species_noise(40, 22)

PROB = np.zeros((NZ, NX), dtype=np.float32)
PROB[CLS == 10] = 1.00
PROB[CLS == 90] = 0.30
PROB[CLS == 20] = 0.22
PROB[CLS == 30] = 0.10
# кластеризация: множитель 0.15..1.6 по низкочастотному шуму
PROB *= (0.05 + 1.25 * nA)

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
        if 0 <= mi < MH and 0 <= mj < MW and FORBID[mi, mj]:
            xm_ += STEP; continue
        # порода по шуму → пятна
        v = nB[i,j] + (rng.random()-0.5)*0.25
        if   v > 0.55: sp = 0      # сосна
        elif v > 0.38: sp = 1      # лиственница
        else:          sp = 2      # берёза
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
open('/home/user/FOREST.json','w',encoding='utf-8').write(json.dumps(forest, separators=(',',':')))
print('FOREST: %d в %d чанках, %.1f MB' % (len(trees), len(out), os.path.getsize('/home/user/FOREST.json')/1e6))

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
json.dump(SP, open('/home/user/spawns.json','w'), ensure_ascii=False)
print('спавны:', json.dumps(SP, ensure_ascii=False))

sx, sz = dk[0]-6, dk[1]+26
json.dump({'x': round(sx,1), 'z': round(sz,1), 'y': round(h_at(sx,sz),2)},
          open('/home/user/statue.json','w'))
print('статуя у ДК: %.0f, %.0f' % (sx, sz))
print('=== ГОТОВО ===')
