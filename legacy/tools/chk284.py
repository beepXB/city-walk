import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':400,'height':225})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:700]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:1200]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v0.1.284.html', wait_until='load', timeout=240000)
    time.sleep(45)
    print('ошибок загрузки:', len(errs))
    for e in errs[:2]: print('  ', e[:800])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(6)
    print('audioInit:', pg.evaluate("() => { try { audioInit(); return 'ok'; } catch(e){ return String(e); } }"))

    # 1) длина штриха фиксирована
    pg.evaluate("() => { WEATHER.precip = 0.1; }"); time.sleep(0.5)
    L1 = pg.evaluate("() => RAIN.mat.uniforms.uLen.value")
    pg.evaluate("() => { WEATHER.precip = 1.0; }"); time.sleep(0.5)
    L2 = pg.evaluate("() => RAIN.mat.uniforms.uLen.value")
    print('длина штриха при 0.1 и 1.0:', L1, L2, '| одинакова:', abs(L1-L2)<1e-6)

    # 2) глушение: дождь 0 -> gain ровно 0
    pg.evaluate("() => { WEATHER.precip = 0; WEATHER.windSpeed = 0; }")
    time.sleep(2.0)
    z = pg.evaluate("() => [AMB.rain.g.gain.value, AMB.wind.g.gain.value, AMB.rustle.g.gain.value]")
    print('gain при дожде 0 и штиле:', [round(x,5) for x in z], '| все нули:', all(abs(x)<1e-4 for x in z))

    # 3) LFO не в том же параметре
    print('rainMod отдельный узел:', pg.evaluate("() => !!AMB.rain.mod && AMB.rain.mod !== AMB.rain.g"))
    print('lakeMod отдельный узел:', pg.evaluate("() => !!AMB.lake.mod && AMB.lake.mod !== AMB.lake.g"))

    # 4) непрерывность петли: склейка конец->начало
    cont = pg.evaluate("""() => {
      const out = {};
      for (const k of ['white','brown','water']){
        const d = loopBuf(k, 2, 5).getChannelData(0);
        const n = d.length;
        // средний модуль разности соседних сэмплов, на стыке и внутри
        const seam = Math.abs(d[0] - d[n-1]);
        let sum = 0;
        for (let i = 1; i < n; i++) sum += Math.abs(d[i] - d[i-1]);
        const avg = sum / (n-1);
        out[k] = {seam: +seam.toFixed(4), avg: +avg.toFixed(4), ratio: +(seam/Math.max(avg,1e-9)).toFixed(2)};
      }
      return out;
    }""")
    print('склейка петли (ratio ~1 = без разрыва):', cont)

    # 5) зерно
    pg.evaluate("() => { WEATHER.precip = 1.0; updateGrain(0.5); }"); time.sleep(0.3)
    g = pg.evaluate("() => ({o: +document.getElementById('grain').style.opacity, w: document.getElementById('grain').width, h: document.getElementById('grain').height})")
    print('зерно: разрешение', g['w'], 'x', g['h'], '| прозрачность при 100% дожде:', g['o'])

    # 6) брызги: радиус и кластеры
    time.sleep(2.0)
    print('активных капель:', pg.evaluate("() => SPL.drp.age.filter(a=>a<1).length"), 'из', pg.evaluate("() => SPL.drp.n"))
    print('пулы: рябь', pg.evaluate("() => SPL.rip.n"), '| капли', pg.evaluate("() => SPL.drp.n"))

    print('ошибок итого:', len(errs))
    for e in errs[:3]: print('  ', e[:700])
    br.close()
