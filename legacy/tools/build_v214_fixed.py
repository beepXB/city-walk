#!/usr/bin/env python3
"""v0.1.214 (fixed): v212 terrain is the baseline everywhere.
Changes only (a) ground under the city (urban blend from building-free DEM
neighbours) and (b) road profile blend. Lake carve and water level stay from v212.
"""
import json, math, re, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = '/home/user'
WS = 0.55559; R_EARTH = 6378137.0; OX = 10411933.0; OY = 7608072.5
SRC = ROOT + '/build/city_v0.1.212.html'
OUT = ROOT + '/build/city_v0.1.214.html'
WIDTHS = {0: 12.0, 1: 10.0, 2: 8.0, 3: 6.5, 4: 4.5}
SAMPLE = 3.0; FLAT_EXTRA = 1.5; BLEND_EXTRA = 12.0; MAX_CUT_FILL = 14.0
BLD_CLEAR = 8.0            # metres around footprints excluded from ground averaging
RINGS = ((15.0, 1.0), (35.0, 0.7))

html = open(SRC, encoding='utf-8').read()
city = json.load(open(ROOT + '/CITY.json', encoding='utf-8'))
dem = np.load(ROOT + '/dem_raw.npy').astype(np.float64)
meta = json.load(open(ROOT + '/dem_meta.json', encoding='utf-8'))
m = re.search(r'const TERRAIN = (\{.*?\});', html, re.S)
assert m, 'TERRAIN not found'
terr = json.loads(m.group(1))
NX, NZ, dx, dz = terr['n'], terr['m'], terr['dx'], terr['dz']
x0, z0, base, scale = terr['x0'], terr['z0'], terr['base'], terr['scale']
base_grid = np.asarray(terr['h'], float).reshape(NZ, NX) / scale + base   # v212 = baseline

xx = x0 + np.arange(NX) * dx; zz = z0 + np.arange(NZ) * dz
X, Z = np.meshgrid(xx, zz)

def dem_at(Xg, Zg):
    mx = Xg / WS + OX; my = -Zg / WS + OY
    lat = np.degrees(2*np.arctan(np.exp(my / R_EARTH)) - np.pi/2)
    lon = np.degrees(mx / R_EARTH)
    fx = np.clip((lon - meta['left']) / (meta['right'] - meta['left']) * (dem.shape[1]-1), 0, dem.shape[1]-2)
    fy = np.clip((meta['top'] - lat) / (meta['top'] - meta['bottom']) * (dem.shape[0]-1), 0, dem.shape[0]-2)
    ix = fx.astype(int); iy = fy.astype(int); tx = fx-ix; ty = fy-iy
    return (dem[iy,ix]*(1-tx)*(1-ty) + dem[iy,ix+1]*tx*(1-ty) +
            dem[iy+1,ix]*(1-tx)*ty + dem[iy+1,ix+1]*tx*ty)

raw = dem_at(X, Z)

# ---- building footprints on the terrain grid ----
bimg = Image.new('L', (NX, NZ), 0); bd = ImageDraw.Draw(bimg)
for b in city['b']:
    P = b[3]
    pts = [((P[i]*0.1*WS - x0)/dx, (P[i+1]*0.1*WS - z0)/dz) for i in range(0, len(P), 2)]
    if len(pts) >= 3: bd.polygon(pts, fill=255)
inside_bld = np.asarray(bimg) > 0
dist_bld = ndimage.distance_transform_edt(~inside_bld) * dx   # metres to nearest footprint
# lakes: v212 already carved their beds flat; never touch them here
wimg = Image.new('L', (NX, NZ), 0); wd = ImageDraw.Draw(wimg)
for ring in city.get('w', []):
    pts = [((ring[i]*0.1*WS - x0)/dx, (ring[i+1]*0.1*WS - z0)/dz) for i in range(0, len(ring)-1, 2)]
    if len(pts) >= 3: wd.polygon(pts, fill=255)
water_cells = np.asarray(wimg) > 0
water_cells = ndimage.binary_dilation(water_cells, iterations=2)
ground_ok = (dist_bld > BLD_CLEAR) & ~water_cells              # usable ground samples

# ---- urban smoothing: ring average of ground-only samples ----
src = np.where(ground_ok, raw, np.nan)
def sample_nan(Xg, Zg):
    v = dem_at(Xg, Zg)
    return v
# sample "ground" via nearest grid cell lookup so we can mask by footprint distance
def ground_lookup(Xg, Zg):
    jx = np.clip(np.round((Xg - x0)/dx).astype(int), 0, NX-1)
    jz = np.clip(np.round((Zg - z0)/dz).astype(int), 0, NZ-1)
    ok = ground_ok[jz, jx]
    val = dem_at(Xg, Zg)
    return np.where(ok, val, np.nan)

num = np.zeros_like(raw); den = np.zeros_like(raw)
c = ground_lookup(X, Z); w0 = 2.0
num += np.nan_to_num(c)*w0; den += np.where(np.isnan(c), 0, w0)
for k in range(8):
    a = k*np.pi/4
    for rad, wt in RINGS:
        v = ground_lookup(X + np.cos(a)*rad, Z + np.sin(a)*rad)
        num += np.nan_to_num(v)*wt; den += np.where(np.isnan(v), 0, wt)
smoothed = np.where(den > 0, num/np.maximum(den, 1e-9), base_grid)

# ---- urban mask: footprints + 8 m, softened ----
mask = np.clip(ndimage.gaussian_filter(np.where(dist_bld <= BLD_CLEAR, 1.0, 0.0), 1.0)*1.6, 0, 1)
urban = base_grid*(1-mask) + smoothed*mask

# ---- road profile blend (on top of urban) ----
samples = []; sa = []; sb = []; sw = []
for road in city['r']:
    width = WIDTHS.get(int(road[0]))
    if width is None: continue
    p = road[2]
    pts = [(p[i]*0.1*WS, p[i+1]*0.1*WS) for i in range(0, len(p)-1, 2)]
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        L = math.hypot(bx-ax, bz-az)
        if L < 1e-5: continue
        sid = len(sa); sa.append((ax, az)); sb.append((bx, bz)); sw.append(width)
        n = max(1, int(math.ceil(L/SAMPLE)))
        for j in range(n+1):
            t = j/n; samples.append((ax+(bx-ax)*t, az+(bz-az)*t, sid))
samples = np.asarray(samples); sa = np.asarray(sa); sb = np.asarray(sb); sw = np.asarray(sw)
tree = cKDTree(samples[:, :2])
q = np.column_stack((X.ravel(), Z.ravel()))
_, near = tree.query(q, k=1, workers=-1)
ids = samples[near, 2].astype(int)
A = sa[ids]; Bp = sb[ids]; D = Bp - A
t = np.clip(np.sum((q-A)*D, 1)/np.sum(D*D, 1), 0, 1)
qx = A[:,0] + D[:,0]*t; qz = A[:,1] + D[:,1]*t
dist = np.hypot(q[:,0]-qx, q[:,1]-qz); width = sw[ids]
fx = np.clip((qx-x0)/dx, 0, NX-1.001); fz = np.clip((qz-z0)/dz, 0, NZ-1.001)
ix = fx.astype(int); iz = fz.astype(int); tx = fx-ix; tz = fz-iz
U = urban
h00 = U[iz,ix]; h10 = U[iz,ix+1]; h01 = U[iz+1,ix]; h11 = U[iz+1,ix+1]
road_h = np.where(tx >= tz, h00+tx*(h10-h00)+tz*(h11-h10), h00+tz*(h01-h00)+tx*(h11-h01))
inner = width*0.5 + FLAT_EXTRA; outer = width*0.5 + BLEND_EXTRA
u = np.clip((dist-inner)/(outer-inner), 0, 1); wgt = 1 - u*u*(3-2*u)
delta = np.clip(road_h - U.ravel(), -MAX_CUT_FILL, MAX_CUT_FILL)
final = (U.ravel() + wgt*delta).reshape(NZ, NX)

# ---- write: keep v212 water level (lake carve already in baseline) ----
terr['h'] = np.rint((final-base)*scale).astype(np.int32).ravel().tolist()
new_html = html[:m.start()] + 'const TERRAIN = ' + json.dumps(terr, separators=(',',':')) + ';' + html[m.end():]
new_html = new_html.replace('v0.1.212', 'v0.1.214')
open(OUT, 'w', encoding='utf-8').write(new_html)

# ---- report ----
dB = final - base_grid
print('footprint cells %.1f%%; urban mask cells %.1f%%; ground-only ring samples ok' %
      (100*inside_bld.mean(), 100*(mask > 0.01).mean()))
print('vs v212 outside city (>40 m from footprints): max |d| %.3f m' %
      float(np.max(np.abs(dB[dist_bld > 40]))))
print('vs v212 inside urban mask: mean |d| %.2f m, max %.2f m' %
      (float(np.mean(np.abs(dB[mask > 0.01]))), float(np.max(np.abs(dB[mask > 0.01])))))
print('road flat zone: count %d; requested beyond cap %d' %
      (int(np.count_nonzero(dist <= inner)), int(np.count_nonzero((np.abs(road_h-U.ravel()) > MAX_CUT_FILL) & (wgt > 0.01)))))
print('written %s %.2f MB' % (OUT, os.path.getsize(OUT)/1e6))
