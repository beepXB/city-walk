import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page(viewport={'width':300,'height':200})
    pg.goto('file:///home/user/city_v1.1.284.html', wait_until='load', timeout=240000)
    time.sleep(45)
    pg.evaluate("() => { try { audioInit(); } catch(e){} }")
    res = pg.evaluate("""() => {
      // стык надо сравнивать не с одним сэмплом, а с распределением скачков:
      // 40 разных seed, стык vs 95-й процентиль внутренних скачков
      const out = {};
      for (const kind of ['white','brown','water','drops']){
        const seams = [], p95s = [];
        for (let seed = 1; seed <= 40; seed++){
          const d = loopBuf(kind, 1.5, seed).getChannelData(0);
          const n = d.length;
          const seam = Math.abs(d[0] - d[n-1]);
          const diffs = new Float64Array(n-1);
          for (let i = 1; i < n; i++) diffs[i-1] = Math.abs(d[i]-d[i-1]);
          const srt = Array.from(diffs).sort((a,b)=>a-b);
          seams.push(seam);
          p95s.push(srt[Math.floor(srt.length*0.95)]);
        }
        const med = a => { const b=a.slice().sort((x,y)=>x-y); return b[Math.floor(b.length/2)]; };
        out[kind] = {seamMed: +med(seams).toFixed(4), p95Med: +med(p95s).toFixed(4),
                     ratio: +(med(seams)/Math.max(med(p95s),1e-9)).toFixed(2)};
      }
      // DC offset и энергия буфера
      const d = loopBuf('white', 2, 9).getChannelData(0);
      let sum=0; for (const v of d) sum+=v;
      out.dc = +(sum/d.length).toFixed(5);
      return out;
    }""")
    for k, v in res.items(): print(f'  {k}: {v}')
    print()
    print('трактовка: ratio <= ~1 значит стык не выбивается из обычных скачков шума')
    br.close()
