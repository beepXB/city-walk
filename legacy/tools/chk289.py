import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':320,'height':200})
    errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
    pg.goto('file:///home/user/city_v0.1.289.html', wait_until='load', timeout=240000)
    time.sleep(50)
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='old']\").click()"); time.sleep(5)
    for pr in (0.03, 0.5, 1.0):
        pg.evaluate(f"() => {{ WEATHER.precip = {pr}; updateGrain(0.5); }}"); time.sleep(0.3)
        print('зерно', pr, pg.evaluate("() => document.getElementById('grain').style.opacity"))
    pg.evaluate("() => { WEATHER.precip = 0; Settings.cur.levels = 255; Settings.syncUI && Settings.syncUI(); }"); time.sleep(0.5)
    print('подпись 256:', pg.evaluate("() => document.getElementById('v-levels').textContent"))
    pg.evaluate("() => { Settings.cur.levels = 127; Settings.syncUI && Settings.syncUI(); }"); time.sleep(0.5)
    print('подпись 128:', pg.evaluate("() => document.getElementById('v-levels').textContent"))
    print('тень:', pg.evaluate("() => !!BLOB"), 'масштаб на земле', pg.evaluate("() => BLOB.scale.x"))
    pg.evaluate("() => { player.y = TER.get(player.x, player.z) + 1.0; }"); time.sleep(0.4)
    print('тень в прыжке 1 м:', round(pg.evaluate("() => BLOB.scale.x"),3))
    print('порядок дорог:', pg.evaluate("() => [ROAD_DEF[0][2], ROAD_DEF[7][2]]"))
    print('ошибок:', len(errs), errs[:3])
    br.close()
