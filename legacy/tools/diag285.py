import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':320,'height':200})
    pg.goto('file:///home/user/city_v0.1.285.html', wait_until='load', timeout=240000)
    time.sleep(50)
    pg.evaluate("() => { try { audioInit(); } catch(e){} }")
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(6)
    d = pg.evaluate("""() => {
      lakeT = 0; audioUpdate(0.2);   // принудительно обновить LAKE_PROX
      return { LAKE_PROX: LAKE_PROX, lapAcc: AMB.lake.lapAcc,
               wK: Math.min(1, WEATHER.windSpeed/12),
               volLake: vol('volLake'),
               lkT: LAKE_PROX * (0.12 + 0.45*Math.min(1,WEATHER.windSpeed/12)) * vol('volLake') * vol('volMaster') };
    }""")
    print('состояние:', {k: round(v,4) if isinstance(v,float) else v for k,v in d.items()})
    # сколько раз audioUpdate реально вызывается за секунду
    n = pg.evaluate("""() => new Promise(res => {
      let c = 0; const orig = audioUpdate;
      window.__cnt = 0;
      const id = setInterval(() => {}, 1000);
      setTimeout(() => { clearInterval(id); res(window.__updCalls || 0); }, 1500);
    })""")
    print('проверка вызовов audioUpdate через счётчик:', n)
    # замер lapAcc напрямую: подменяем sfxLap на объект-счётчик в текущем лексическом окружении
    r = pg.evaluate("""() => new Promise(res => {
      const before = AMB.lake.lapAcc;
      let calls = 0;
      const origBurst = burst;
      window.burst = function(o){ calls++; };
      setTimeout(() => {
        window.burst = origBurst;
        res({ lapAccAfter: +AMB.lake.lapAcc.toFixed(3), burstCalls: calls,
              LAKE_PROX: +LAKE_PROX.toFixed(2) });
      }, 2000);
    })""")
    print('за 2 с:', r)
    br.close()
