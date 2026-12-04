import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':400,'height':225})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:600]))
    pg.goto('file:///home/user/city_v1.1.282.html', wait_until='load', timeout=240000)
    time.sleep(16)
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(5)
    pg.evaluate("() => { audioInit(); WEATHER.precip = 0.6; WEATHER.windSpeed = 8; }")
    time.sleep(2)
    print('LAKE_PROX у озера:', pg.evaluate("() => { lakeT = 0; audioUpdate(0.01); return LAKE_PROX; }"))
    print('lake gain:', round(pg.evaluate("() => AMB.lake.g.gain.value"),3))
    # проверка скорости падения по кадрам: дельта фазы vs fallV*min(0.05,dt)
    res = pg.evaluate("""() => new Promise(res=>{
      const rows=[]; let last=null, lastT=null, n=0;
      function f(t){
        const ph = RAIN.mat.uniforms.uPhase.value;
        if (last!==null){ rows.push([ph-last, Math.min(0.05,(t-lastT)/1000)]); }
        last=ph; lastT=t; n++;
        if (n<40) requestAnimationFrame(f); else {
          const fallV = 4.5+4*WEATHER.precip;
          let ok=0, tot=0;
          for (const [d,dt] of rows){ if (dt<=0) continue; tot++; if (Math.abs(d - fallV*dt) < 0.02) ok++; }
          res({ok, tot, fallV});
        }
      }
      requestAnimationFrame(f);
    })""")
    print('кадров, где дельта фазы = fallV*dt:', res)
    print('ошибок:', len(errs))
    for e in errs[:2]: print('  ', e[:500])
    br.close()
