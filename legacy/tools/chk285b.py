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

    # 1) скорость капель по кадрам, с выключенной автопогодой
    r = pg.evaluate("""() => new Promise(res => {
      if (Settings.cur) Settings.cur.wAuto = false;
      WEATHER.precip = 0.5;
      const rows = []; let last = null, lastT = null, n = 0;
      function f(t){
        const ph = RAIN.mat.uniforms.uPhase.value;
        if (last !== null && t > lastT) rows.push([(ph - last) / ((t - lastT)/1000), (t-lastT)/1000]);
        last = ph; lastT = t;
        if (++n < 45) requestAnimationFrame(f);
        else {
          // отбрасываем кадры длиннее 60 мс (сим-время отстаёт)
          const ok = rows.filter(r => r[1] < 0.06).map(r => r[0]);
          ok.sort((a,b)=>a-b);
          res({n: ok.length, median: ok.length ? +ok[Math.floor(ok.length/2)].toFixed(2) : null,
               expect: +(16 + 16*0.5).toFixed(2)});
        }
      }
      requestAnimationFrame(f);
    })""")
    print('скорость капель при осадках 0.5:', r)

    # 2) шелест в штиль: слои должны быть нулевые
    pg.evaluate("() => { WEATHER.windSpeed = 0; }"); time.sleep(1.5)
    print('слои шелеста в штиль:', pg.evaluate("() => AMB.rustle.layers.map(L => +L.g.gain.value.toFixed(6))"))
    pg.evaluate("() => { WEATHER.windSpeed = 8; }"); time.sleep(1.5)
    print('слои шелеста при 8 м/с:', pg.evaluate("() => AMB.rustle.layers.map(L => +L.g.gain.value.toFixed(6))"))
    print('огибающая (gAmp):', round(pg.evaluate("() => AMB.rustle.gAmp"),3))

    # 3) ветвление шагов: асфальт -> thud, земля -> burst
    br_res = pg.evaluate("""() => {
      const origDist = distRoad, origThud = thud, origBurst = burst;
      let th = 0, bu = 0;
      window.thud = function(o){ th++; };
      window.burst = function(o){ bu++; };
      distRoad = function(){ return 0; };         // на дороге
      playStep(false); const road = {thud: th, burst: bu};
      th = 0; bu = 0;
      distRoad = function(){ return 999; };       // на земле
      playStep(false); const ground = {thud: th, burst: bu};
      window.thud = origThud; window.burst = origBurst; distRoad = origDist;
      return {road, ground};
    }""")
    print('асфальт ->', br_res['road'], '| земля ->', br_res['ground'])

    # 4) шлепки озера реально вызываются
    laps = pg.evaluate("""() => new Promise(res => {
      let n = 0; const orig = sfxLap;
      window.sfxLap = function(v){ n++; };
      WEATHER.windSpeed = 6; lakeT = 0; LAKE_PROX = 1;
      setTimeout(() => { window.sfxLap = orig; res(n); }, 2500);
    })""")
    print('шлепков озера за 2.5 с:', laps)

    # 5) ошибки за прогон
    print('проверка новых громкостей по умолчанию:',
          pg.evaluate("() => { const d = Settings.DEFAULTS; return [d.volRain, d.volWind, d.volRustle, d.volLake, d.volStepWalk, d.volSplash, d.volDrop, d.volJump, d.volBite, d.volGrowl]; }"))
    br.close()
