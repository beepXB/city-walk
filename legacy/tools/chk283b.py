import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':400,'height':225})
    pg.goto('file:///home/user/city_v0.1.283.html', wait_until='load', timeout=240000)
    time.sleep(45)
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(6)
    def ft():
        return pg.evaluate("""() => new Promise(res=>{ let n=0,t0=performance.now();
          function tick(){ n++; if(n<5) requestAnimationFrame(tick); else res((performance.now()-t0)/n); }
          requestAnimationFrame(tick); })""")
    pg.evaluate("() => { WEATHER.precip = 0; }"); time.sleep(3)
    print('кадр без дождя:', round(ft(),1))
    pg.evaluate("() => { WEATHER.precip = 0.8; }"); time.sleep(3)
    print('кадр с дождём 0.8:', round(ft(),1))
    # стоимость Water.at в спавне
    cost = pg.evaluate("""() => { const t0=performance.now(); for(let i=0;i<2000;i++) Water.at(player.x + (i%50), player.z + (i%37)); return +((performance.now()-t0)/2000).toFixed(4); }""")
    print('Water.at, мс на вызов:', cost)
    print('тиков спавна в секунду при 0.8:', round(170*0.8**1.1), 'рябь +', round(320*0.8**1.1), 'капли')
    br.close()
