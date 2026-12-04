import re

P = '/home/user/city_v0.1.286.html'
s = open(P, encoding='utf-8').read()

def sub1(pattern, repl, tag, flags=0):
    global s
    s, n = re.subn(pattern, repl, s, count=0, flags=flags)
    assert n >= 1, (tag, n)

# 1. пресеты: PS1 / ВАЙБОВЫЙ / ЧИСТЫЙ
a = s.index("  PRESETS: {")
b = s.index("  cur: null,", a)
s = s[:a] + """  PRESETS: {
    ps1:   { scale: 2.5, snap: true,  dither: 60, levels: 31,  far: 5000, fov: 60, gamma: 1, bright: 1 },
    vibe:  { scale: 2,   snap: true,  dither: 20, levels: 127, far: 5000, fov: 60, gamma: 1, bright: 1 },
    clean: { scale: 1,   snap: false, dither: 0,  levels: 255, far: 5000, fov: 60, gamma: 1, bright: 1 }
  },
""" + s[b:]

sub1(r'<button class="btn" data-preset="ps1">[^<]*</button>\s*<button class="btn" data-preset="mid">[^<]*</button>\s*<button class="btn" data-preset="clean">[^<]*</button>',
     '<button class="btn" data-preset="ps1">PS1</button>\n        <button class="btn" data-preset="vibe">ВАЙБОВЫЙ</button>\n        <button class="btn" data-preset="clean">ЧИСТЫЙ</button>',
     'buttons')

# 2. резкость шагом 0.5
sub1(r'<input type="range" id="s-scale" min="1" max="6" step="1">', '<input type="range" id="s-scale" min="1" max="6" step="0.5">', 'scale-step')
sub1(r"bind\('s-scale',  'scale',  v => parseInt\(v, 10\)\);", "bind('s-scale',  'scale',  v => parseFloat(v));", 'scale-bind')

# 3. глубина цвета: метка = число значений на канал (255 -> 256, как в sRGB 8 бит)
sub1(r"el2\.textContent = n \+ ' \(' \+ .*?;", "el2.textContent = String(n + 1);", 'levels-label')

# 4. зерно: ползунок убран, максимум 30% при полном дожде
sub1(r'<div class="row"><label>Зерно на экране[^<]*</label>.*?</div>\s*', '', 'grain-row', flags=re.S)
sub1(r"  bind\('s-grain'.*\n", '', 'grain-bind')
sub1(r"    set\('s-grain'.*\n", '', 'grain-sync')
sub1(r"    const eg2 = \$\('v-grain'\);.*\n", '', 'grain-label')
sub1(r" grain: 100,", '', 'grain-default')
sub1(r"function updateGrain\(dt\)\{\n  if \(!GRAIN\) return;\n  const c = Settings\.cur \|\| \{\};\n  const amt = .*\n  const p = WEATHER\.precip;",
     "function updateGrain(dt){\n  if (!GRAIN) return;\n  const p = WEATHER.precip;", 'grain-amt')
sub1(r"const o = p < 0\.02 \? 0 : Math\.min\(0\.60, 0\.20 \* amt \* Math\.pow\(p, 0\.55\)\);",
     "const o = p < 0.02 ? 0 : 0.30 * Math.pow(p, 0.55);", 'grain-opacity')

open(P, 'w', encoding='utf-8').write(s)
print('график: ок, байт', len(s.encode()))
