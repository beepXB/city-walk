import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':400,'height':225})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:700]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:1400]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v1.1.283.html', wait_until='load', timeout=240000)
    time.sleep(45)
    print('ошибок при загрузке:', len(errs))
    for e in errs[:3]: print('  ', e[:900])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(6)

    print('SPL:', pg.evaluate("() => !!SPL"), '| rip n:', pg.evaluate("() => SPL && SPL.rip.n"),
          '| drp n:', pg.evaluate("() => SPL && SPL.drp.n"))
    print('grain el:', pg.evaluate("() => !!document.getElementById('grain')"))
    print('audioInit:', pg.evaluate("() => { try { audioInit(); return 'ok'; } catch(e){ return String(e); } }"))

    # дождь: скорость и длина
    pg.evaluate("() => { WEATHER.precip = 0.8; }"); time.sleep(0.4)
    p1 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value"); time.sleep(1.0)
    p2 = pg.evaluate("() => RAIN.mat.uniforms.uPhase.value")
    print('fallV при 0.8 =', round(p2-p1,2), '(ожидается ~20) | uLen =', round(pg.evaluate("() => RAIN.mat.uniforms.uLen.value"),3))

    # рябь и капли спавнятся
    time.sleep(1.5)
    print('активных ряби:', pg.evaluate("() => SPL.rip.age.filter((v,i)=> v<1 && i%4===0).length"))
    print('активных капель:', pg.evaluate("() => SPL.drp.age.filter(a=>a<1).length"))

    # зерно
    g1 = pg.evaluate("() => +document.getElementById('grain').style.opacity")
    pg.evaluate("() => { WEATHER.precip = 0; }"); time.sleep(0.8)
    pg.evaluate("() => updateGrain(0.5)")
    g0 = pg.evaluate("() => +document.getElementById('grain').style.opacity")
    print('прозрачность зерна: дождь 0.8 ->', g1, '| без дождя ->', g0)

    # настройки звука
    got = pg.evaluate("""() => { openSettings(); buildSoundUI();
      const rows = document.querySelectorAll('#snd-rows input[type=range]');
      const el = document.getElementById('s-volRain');
      return {rows: rows.length, hasRain: !!el, val: el ? el.value : null,
              label: document.getElementById('v-volRain')?.textContent}; }""")
    print('строк громкости:', got['rows'], '| ползунок дождя:', got['val'], '| подпись:', got['label'])

    # влияние ползунка на громкость
    pg.evaluate("""() => { WEATHER.precip = 0.8; const el = document.getElementById('s-volRain');
      el.value = 50; el.dispatchEvent(new Event('input', {bubbles:true})); }""")
    time.sleep(1.6)
    g50 = pg.evaluate("() => AMB.rain.g.gain.value")
    pg.evaluate("""() => { const el = document.getElementById('s-volRain');
      el.value = 200; el.dispatchEvent(new Event('input', {bubbles:true})); }""")
    time.sleep(1.6)
    g200 = pg.evaluate("() => AMB.rain.g.gain.value")
    print('gain дождя при 50%:', round(g50,3), '| при 200%:', round(g200,3), '| отношение:', round(g200/max(g50,1e-6),2))

    res = pg.evaluate("""() => { try { playStep(false); playStep(true); sfxSplash(0.1); sfxDrop(0.02); sfxJump(); sfxBite(); return 'ok'; } catch(e){ return String(e); } }""")
    print('звуки:', res)
    print('ошибок итого:', len(errs))
    for e in errs[:3]: print('  ', e[:800])
    ft = pg.evaluate("""() => new Promise(res=>{ let n=0,t0=performance.now();
      function tick(){ n++; if(n<5) requestAnimationFrame(tick); else res((performance.now()-t0)/n); }
      requestAnimationFrame(tick); })""")
    print('кадр мс:', round(ft,1))
    br.close()
