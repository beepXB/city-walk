import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    pg = br.new_page(viewport={'width':400,'height':225})
    errs=[]
    pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)[:700]))
    pg.on('console', lambda m: errs.append('ERR '+m.text[:1400]) if m.type=='error' else None)
    pg.goto('file:///home/user/city_v1.1.280.html', wait_until='load', timeout=240000)
    time.sleep(18)
    print('ошибок при загрузке:', len(errs))
    if errs: print(errs[0][:1200])
    pg.evaluate("() => document.getElementById('btn-start')?.click()"); time.sleep(2)
    pg.evaluate("() => document.querySelector(\"#menu .pick[data-spawn='lake']\").click()"); time.sleep(10)
    print('ошибок после старта:', len(errs))
    for e in errs[:3]: print('  ', e[:1000])
    r = pg.evaluate("""() => {
      const ms = scene.children.filter(o => o.material && waterMats.includes(o.material));
      const g = ms.length ? ms[0].geometry : null;
      const sw = SWASH_MESHES[0] ? SWASH_MESHES[0].geometry : null;
      return {water: ms.map(m=>m.geometry.getAttribute('position').count),
              waterShT: g? !!g.getAttribute('aShT') : null,
              swash: SWASH_MESHES.length,
              swashGround: sw? !!sw.getAttribute('aGround') : null,
              swashLevel: sw? !!sw.getAttribute('aLevel') : null};
    }""")
    for k,v in r.items(): print(f'  {k}: {v}')
    ft = pg.evaluate("""() => new Promise(res=>{ let n=0,t0=performance.now();
      function tick(){ n++; if(n<5) requestAnimationFrame(tick); else res((performance.now()-t0)/n); }
      requestAnimationFrame(tick); })""")
    print('  кадр мс:', round(ft,1))
    br.close()
