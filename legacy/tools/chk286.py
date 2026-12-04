import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':320,'height':200})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:600]))
    pg.goto('file:///home/user/city_v0.1.286.html', wait_until='load', timeout=240000)
    time.sleep(50)
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(5)
    print('audioInit:', pg.evaluate("() => { try { audioInit(); return 'ok'; } catch(e){ return String(e); } }"))
    print('ошибок загрузки:', len(errs))

    # 1) звуков воды нет: шаг в воде не даёт всплеска, функции удалены
    print('sfxSplash существует:', pg.evaluate("() => typeof sfxSplash"), '| sfxLap:', pg.evaluate("() => typeof sfxLap"))
    print('слайдер volSplash в DEFAULTS:', pg.evaluate("() => 'volSplash' in Settings.DEFAULTS"),
          '| кнопка БРЫЗГИ:', pg.evaluate("() => !!document.querySelector('[data-snd=splash]')"))
    print('строк громкости в меню:', pg.evaluate("() => document.querySelectorAll('#snd-rows input[type=range]').length"))

    # 2) ветвление шагов: асфальт и земля — оба через thud
    r = pg.evaluate("""() => {
      const od = distRoad, ot = thud, ob = burst; let th=0, bu=0;
      thud = function(){ th++; }; burst = function(){ bu++; };
      distRoad = () => 0; playStep(false); const road = [th, bu];
      th=0; bu=0; distRoad = () => 999; playStep(false); const ground = [th, bu];
      thud = ot; burst = ob; distRoad = od; return {road, ground}; }""")
    print('шаг: асфальт [thud,burst]=', r['road'], '| земля [thud,burst]=', r['ground'])

    # 3) озеро: волны вызываются
    n = pg.evaluate("""() => new Promise(res => {
      let c = 0; const orig = lakeWave; window.lakeWave = function(v){ c++; };
      WEATHER.windSpeed = 6; LAKE_PROX = 1; AMB.lake.wT = 0;
      setTimeout(() => { window.lakeWave = orig; res(c); }, 3000);
    })""")
    print('волн озера за 3 с (в headless сим-время сжато, >=1 ожидается):', n)

    # 4) ряби/капли: uDay подключён
    print('uDay у ряби/капель:', pg.evaluate("() => [SPL.rip.mat.uniforms.uDay.value, SPL.drp.mat.uniforms.uDay.value]"))
    print('ошибок итого:', len(errs))
    for e in errs[:3]: print('  ', e[:500])
    br.close()
