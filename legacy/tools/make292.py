import re, subprocess

SRC = '/home/user/city_v0.1.291.html'
DST = '/home/user/city_v0.1.292.html'
s = open(SRC, encoding='utf-8').read()

def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, (tag, n)
    s = s.replace(old, new)

rep("        const idx = new Uint32Array(nx * nz * 6);\n        let k = 0;\n        for (let iz = 0; iz < nz; iz++){\n          for (let ix = 0; ix < nx; ix++){\n            const a = iz*W + ix, b = a + 1, c = a + W, d = c + 1;\n            idx[k++] = a; idx[k++] = b; idx[k++] = d;\n            idx[k++] = a; idx[k++] = d; idx[k++] = c;",
    "        const idx = new Uint32Array(nx * nz * 6);\n        let k = 0;\n        for (let iz = 0; iz < nz; iz++){\n          for (let ix = 0; ix < nx; ix++){\n            const a = iz*W + ix, b = a + 1, c = a + W, d = c + 1;\n            idx[k++] = a; idx[k++] = d; idx[k++] = b;\n            idx[k++] = a; idx[k++] = c; idx[k++] = d;", "terrain-winding")

rep("  shared = {\n", "  shared = {\n    uCloud: { value: 0 },\n", "shared-cloud")
rep("    sc.uCoverage.value = WEATHER.cloud;",
    "    sc.uCoverage.value = WEATHER.cloud;\n    if (shared && shared.uCloud) shared.uCloud.value = WEATHER.cloud;", "cloud-sync")

rep("uniform float uPhase, uWindSpeed, uBright, uGamma, uLevels, uDayMix;",
    "uniform float uPhase, uWindSpeed, uBright, uGamma, uLevels, uDayMix, uCloud;", "water-uniform", 1)

rep("  vec3 foamCol = vec3(0.90, 0.93, 0.95) * mix(0.25, 1.0, uDayMix);\n  float ffade = 1.0 - smoothstep(350.0, 500.0, vDepth);\n  c = mix(c, foamCol, clamp(foam * 1.15 * ffade, 0.0, 1.0));\n\n  float a = wet * mix(0.30, 0.94, smoothstep(-runup, 0.25, depth));\n  a = max(a, foam * 0.9 * ffade);",
    "  float foamLit = mix(0.06, 1.0, uDayMix) * (1.0 - 0.6 * uCloud);\n  vec3 foamCol = vec3(0.90, 0.93, 0.95) * foamLit;\n  float ffade = 1.0 - smoothstep(350.0, 500.0, vDepth);\n  c = mix(c, foamCol, clamp(foam * 1.15 * ffade, 0.0, 1.0));\n\n  float a = wet * mix(0.30, 0.94, smoothstep(-runup, 0.25, depth));\n  a = max(a, foam * 0.9 * ffade * foamLit);", "foam")

rep("const VERSION = 'v0.1.291';", "const VERSION = 'v0.1.292';", "ver")
rep("<title>PS1 City Walker — v0.1.291</title>", "<title>PS1 City Walker — v0.1.292</title>", "title")
rep("<h3>PS1 City Explorer — v0.1.291</h3>", "<h3>PS1 City Explorer — v0.1.292</h3>", "h3")

open(DST, 'w', encoding='utf-8').write(s)
print('байт:', len(s.encode()))
for k, blk in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", s, flags=re.S)):
    fn = f'/tmp/v292_{k}.js'
    open(fn, 'w', encoding='utf-8').write(blk)
    r = subprocess.run(['node', '--check', fn], capture_output=True, text=True)
    print('script', k, 'OK' if r.returncode == 0 else 'FAIL ' + r.stderr[:400])
