import time, json
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':400,'height':225})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:700]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:1200]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v0.1.282.html', wait_until='load', timeout=240000)
    time.sleep(16)
    print('ошибок при загрузке:', len(errs))
    for e in errs[:2]: print('  ', e[:900])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='old']\").click()"); time.sleep(4)
    pg.evaluate("() => { try { audioInit(); } catch(e){ window.__aerr = String(e); } }")
    print('audio ctx:', pg.evaluate("() => AC ? AC.state : 'none'"), '| AMB:', pg.evaluate("() => !!AMB"))
    print('ошибка audioInit:', pg.evaluate("() => window.__aerr || 'нет'"))

    # дождь: высота, фаза, длина штриха
    pg.evaluate("() => { WEATHER.precip = 0.8; }")
    time.sleep(0.5)
    p1 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value")
    time.sleep(1.0)
    p2 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value")
    print('uH:', pg.evaluate("() => RAIN.mat.uniforms.uH.value"), '| скорость падения (м/с):', round((p2-p1),2), '| штрих:', round(pg.evaluate("() => RAIN.mat.uniforms.uLen.value"),3))
    print('вершин дождя:', pg.evaluate("() => RAIN.mesh.geometry.getAttribute('position').count"))

    # брызги
    time.sleep(0.5)
    alive = pg.evaluate("() => SPL.age.filter(a => a < 1).length")
    print('живых брызг при дожде 0.8:', alive, 'из', pg.evaluate("() => SPL.n"))
    pg.evaluate("() => { WEATHER.precip = 0; }")
    time.sleep(1.2)
    print('живых брызг после выключения дождя:', pg.evaluate("() => SPL.age.filter(a => a < 1).length"))

    # звук: громкость от осадков и ветра
    pg.evaluate("() => { WEATHER.precip = 0; WEATHER.windSpeed = 0; }")
    time.sleep(1.5)
    r0 = pg.evaluate("() => [AMB.rain.g.gain.value, AMB.wind.g.gain.value, AMB.lake.g.gain.value]")
    pg.evaluate("() => { WEATHER.precip = 0.8; WEATHER.windSpeed = 10; }")
    time.sleep(2.0)
    r1 = pg.evaluate("() => [AMB.rain.g.gain.value, AMB.wind.g.gain.value, AMB.lake.g.gain.value]")
    print('gain rain/wind/lake (сухо, штиль):', [round(x,3) for x in r0])
    print('gain rain/wind/lake (дождь 0.8, ветер 10):', [round(x,3) for x in r1])

    # RMS процедурных петель и шагов
    rms = pg.evaluate("""() => {
      const out = {};
      for (const k of ['white','brown','water']){
        const d = loopBuf(k, 1).getChannelData(0);
        let e=0; for (const v of d) e+=v*v;
        out[k] = +Math.sqrt(e/d.length).toFixed(3);
      }
      return out;
    }""")
    print('RMS петель (ожидается ~0.2):', rms)
    # шаги и звук брызг не должны бросать исключений
    res = pg.evaluate("""() => { try { playStep(false); playStep(true); sfxSplash(0.1); sfxDrop(0.02); return 'ok'; } catch(e){ return String(e); } }""")
    print('шаги/брызги:', res)
    print('ROAD_GRID после шага:', pg.evaluate("() => !!ROAD_GRID"), '| LAKE_PROX:', pg.evaluate("() => LAKE_PROX"))
    print('ошибок после всех проверок:', len(errs))
    for e in errs[:3]: print('  ', e[:900])
    ft = pg.evaluate("""() => new Promise(res=>{ let n=0,t0=performance.now();
      function tick(){ n++; if(n<5) requestAnimationFrame(tick); else res((performance.now()-t0)/n); }
      requestAnimationFrame(tick); })""")
    print('кадр мс:', round(ft,1))
    br.close()
