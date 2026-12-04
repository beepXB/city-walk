import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':360,'height':220})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:700]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:1200]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v0.1.285.html', wait_until='load', timeout=240000)
    time.sleep(50)
    print('ошибок загрузки:', len(errs))
    for e in errs[:3]: print('  ', e[:800])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(6)
    print('audioInit:', pg.evaluate("() => { try { audioInit(); return 'ok'; } catch(e){ return String(e); } }"))

    print('TREE_PTS:', pg.evaluate("() => TREE_PTS ? TREE_PTS.length/2 : null"),
          '| ячеек:', pg.evaluate("() => TREE_MAP ? TREE_MAP.size : null"))
    print('деревьев в 26 м у игрока:', pg.evaluate("() => treeNear(player.x, player.z, 26)"))
    print('деревьев в 26 м в пустоте (+3000):', pg.evaluate("() => treeNear(player.x+3000, player.z+3000, 26)"))

    # погода как в подборе
    pg.evaluate("() => { WEATHER.precip = 0.05; WEATHER.windSpeed = 4; }"); time.sleep(1.5)
    print('gains при 5% и 4 м/с: rain/wind/rustle/lake =',
          [round(x,4) for x in pg.evaluate("() => [AMB.rain.g.gain.value, AMB.wind.g.gain.value, AMB.rustle.g.gain.value, AMB.lake.g.gain.value]")])
    print('bed/drop дождя:', [round(x,3) for x in pg.evaluate("() => [AMB.rain.bed.g.gain.value, AMB.rain.drop.g.gain.value]")])
    print('слои шелеста:', [round(x,4) for x in pg.evaluate("() => AMB.rustle.layers.map(L=>L.g.gain.value)")])

    # перекос дождя при сильном
    pg.evaluate("() => { WEATHER.precip = 1.0; }"); time.sleep(1.2)
    print('bed/drop при 100%:', [round(x,3) for x in pg.evaluate("() => [AMB.rain.bed.g.gain.value, AMB.rain.drop.g.gain.value]")])

    # скорость капель
    pg.evaluate("() => { WEATHER.precip = 0.05; }"); time.sleep(0.4)
    a1 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value"); time.sleep(1.0)
    a2 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value")
    print('fallV при 5%:', round(a2-a1,2), '(ожидается ~16.8)')

    # шелест: порывы меняются, в штиль ноль
    amps = pg.evaluate("""() => new Promise(res => {
      const out = []; let n = 0;
      const id = setInterval(() => { out.push(+AMB.rustle.gAmp.toFixed(3)); if (++n >= 10){ clearInterval(id); res(out); } }, 400);
    })""")
    print('огибающая порывов за 4 с:', amps)
    pg.evaluate("() => { WEATHER.windSpeed = 0; }"); time.sleep(1.2)
    print('шелест в штиль:', round(pg.evaluate("() => AMB.rustle.g.gain.value"),5))

    # шаги по асфальту и по земле — без исключений
    res = pg.evaluate("""() => { try {
      const before = FOOT_BUS.gain.value;
      playStep(false); playStep(true); sfxLap(0.05); sfxSplash(0.1); sfxDrop(0.02);
      return 'ok';
    } catch(e){ return String(e); } }""")
    print('шаги/шлепок/брызги:', res)
    print('ошибок итого:', len(errs))
    for e in errs[:3]: print('  ', e[:700])
    br.close()
