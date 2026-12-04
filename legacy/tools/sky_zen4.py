import time, io, sys, math
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
path, SUNT = sys.argv[1], sys.argv[2]
RS = [int(x) for x in sys.argv[3].split(',')]
PITCH = float(sys.argv[4]) if len(sys.argv) > 4 else 75.0
SETUP = ("() => { Settings.cur.sunReal = false; Settings.cur.sunTime = '%s'; Settings.cur.wAuto = false;"
         " WEATHER.precip = 0; WEATHER.cloud = 0; WEATHER.target.cloud = 0; WEATHER.windSpeed = 0;"
         " try { sunApplyMode(); } catch(e){} hideMenu(); }") % SUNT
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':320,'height':200})
    pg.goto('file://'+path, wait_until='load', timeout=240000)
    time.sleep(50)
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(4)
    pg.evaluate(SETUP)
    import os
    X=os.environ.get("EXTRA")
    if X: pg.evaluate(X)
    pg.evaluate("() => { player.pitch = %f * Math.PI/180; }" % PITCH); time.sleep(3)
    im = np.asarray(Image.open(io.BytesIO(pg.screenshot(timeout=200000, animations='allow'))).convert('L')).astype(float)
    h, w = im.shape
    f = (h/2)/math.tan(math.radians(36))
    cx, cy = w/2, h/2 - f*math.tan(math.radians(90-PITCH))
    ys, xs = np.mgrid[0:h, 0:w]
    r = np.hypot(xs+0.5-cx, ys+0.5-cy)
    ang = np.degrees(np.arctan2(ys+0.5-cy, xs+0.5-cx)) % 360
    print('время', SUNT, 'питч', PITCH, 'зенит px', round(cx,1), round(cy,1), 'видно зенит:', 0 <= cy < h)
    for R in RS:
        vals=[]
        for a0 in range(0,360,30):
            m=(r>R-1.5)&(r<R+1.5)&(np.abs(((ang-a0+180)%360)-180)<15)
            vals.append(im[m].mean() if m.any() else np.nan)
        v=np.array(vals)
        print(f'  R={R}px секторы30°: {[int(round(x)) if x==x else None for x in v]} разброс={round(float(np.nanmax(v)-np.nanmin(v)),1)}')
    br.close()
