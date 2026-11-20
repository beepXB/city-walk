import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':320,'height':200})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:600]))
    pg.goto('file:///home/user/city_v1.1.287.html', wait_until='load', timeout=240000)
    time.sleep(50)
    print('ошибок загрузки:', len(errs), [e[:200] for e in errs[:2]])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='old']\").click()"); time.sleep(5)
    print('audioInit:', pg.evaluate("() => { try { audioInit(); return 'ok'; } catch(e){ return String(e); } }"))
    print('пресеты:', pg.evaluate("() => [...document.querySelectorAll('[data-preset]')].map(b=>b.textContent)"))
    print('зерно-ползунок убран:', pg.evaluate("() => !document.getElementById('s-grain')"))
    pg.evaluate("() => { openSettings(); }"); time.sleep(1)
    pg.evaluate("() => document.querySelector('[data-preset=vibe]').click()"); time.sleep(1)
    print('вайбовый:', pg.evaluate("() => [Settings.cur.scale, Settings.cur.dither, Settings.cur.levels, Settings.cur.fov, Settings.cur.far, Settings.cur.snap]"),
          '| метка глубины:', pg.evaluate("() => document.getElementById('v-levels').textContent"))
    pg.evaluate("() => document.querySelector('[data-preset=ps1]').click()"); time.sleep(1)
    print('PS1:', pg.evaluate("() => [Settings.cur.scale, Settings.cur.dither, Settings.cur.levels, Settings.cur.fov, Settings.cur.far, Settings.cur.snap]"))
    pg.evaluate("() => document.querySelector('[data-preset=clean]').click()"); time.sleep(1)
    print('ЧИСТЫЙ:', pg.evaluate("() => [Settings.cur.scale, Settings.cur.dither, Settings.cur.levels, Settings.cur.snap]"), '| метка:', pg.evaluate("() => document.getElementById('v-levels').textContent"))
    print('зерно при 100% дожде (ожидается 0.30):', end=' ')
    pg.evaluate("() => { WEATHER.precip = 1.0; updateGrain(0.5); }"); time.sleep(0.4)
    print(pg.evaluate("() => document.getElementById('grain').style.opacity"))
    print('кол-во вершин/дорога ROAD_DEF y:', pg.evaluate("() => [ROAD_DEF[1][2], ROAD_DEF[6][2], ROAD_DEF[7][2], ROAD_DEF[10][2]]"))
    print('PAVE_GRID:', pg.evaluate("() => { playStep(false); return !!PAVE_GRID; }"))
    # озёрная волна: длина буфера должна покрывать волну
    n = pg.evaluate("""() => new Promise(res => {
      const orig = AC.createBuffer; let maxLen = 0, calls = 0;
      AC.createBuffer = function(ch, len, sr){ if (len > sr*2.5) { calls++; maxLen = Math.max(maxLen, len/sr); } return orig.call(this, ch, len, sr); };
      lakeWave(0.1);
      setTimeout(() => { AC.createBuffer = orig; res({calls, maxSec: +maxLen.toFixed(2)}); }, 50);
    })""")
    print('буфер волны (сек, должен быть >= 5):', n)
    print('шелест по умолчанию (слои в штиль):', pg.evaluate("() => AMB.rustle.layers.map(L=>L.g.gain.value)"))
    pg.evaluate("() => { WEATHER.windSpeed = 6; WEATHER.precip = 0.4; }"); time.sleep(1.5)
    print('озеро (уровень, ожидается 0):', round(pg.evaluate("() => AMB.lake.g.gain.value"),4))
    print('ошибок итого:', len(errs))
    br.close()
