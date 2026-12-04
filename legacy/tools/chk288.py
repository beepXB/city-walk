import time, io
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':320,'height':200})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:500]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:400]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v0.1.288.html', wait_until='load', timeout=240000)
    time.sleep(50)
    print('ошибок загрузки:', len(errs), [e[:160] for e in errs[:2]])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='old']\").click()"); time.sleep(5)
    pg.evaluate("() => { try { audioInit(); } catch(e){} }")
    for pr in (0.03, 0.5, 1.0):
        pg.evaluate(f"() => {{ WEATHER.precip = {pr}; updateGrain(0.5); }}"); time.sleep(0.3)
        print(f'зерно при осадках {pr}:', pg.evaluate("() => document.getElementById('grain').style.opacity"), '(ожидается', round(0.3*pr,3), ')')
    pg.evaluate("() => { WEATHER.precip = 0; }"); time.sleep(1)
    print('тень есть:', pg.evaluate("() => !!BLOB"), '| масштаб на земле:', pg.evaluate("() => BLOB.scale.x"))
    pg.evaluate("() => { player.y = TER.get(player.x, player.z) + 1.0; }"); time.sleep(0.4)
    print('тень в прыжке 1.0 м, масштаб:', round(pg.evaluate("() => BLOB.scale.x"),3), '| прозрачность:', round(pg.evaluate("() => BLOB.material.opacity"),3))
    pg.evaluate("() => { player.y = TER.get(player.x, player.z); }")
    n = pg.evaluate("""() => new Promise(res => {
      let n = 0; const orig = rainClick; window.rainClick = function(v){ n++; };
      WEATHER.precip = 0.03; AMB.rain.dT = 0;
      const id = setInterval(() => { audioUpdate(0.05); }, 5);
      setTimeout(() => { clearInterval(id); window.rainClick = orig; res(n); }, 2000);
    })""")
    print('щелчков капель за 2 с при 3%:', n)
    print('подложка при 3%:', round(pg.evaluate("() => AMB.rain.bed.g.gain.value"),4))
    out = {}
    for mode in (0,1,2,3,4):
        pg.evaluate(f"() => {{ Settings.cur.crt = {mode}; Settings.cur.crtAmt = 80; Settings.apply(); WEATHER.precip = 0; }}"); time.sleep(2.2)
        im = np.asarray(Image.open(io.BytesIO(pg.screenshot(timeout=200000, animations='allow'))).convert('L')).astype(float)
        out[mode] = (round(im.mean(),1), round(im.std(),1))
    print('CRT режимы (средняя, std):', out)
    print('ошибок итого:', len(errs))
    for e in errs[:4]: print('  ', e[:300])
    br.close()
