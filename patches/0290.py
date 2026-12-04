"""v0.1.289 -> v0.1.290: тень без сплющивания, иерархия дорог по высоте, CRT-Lottes и геом-режим в настройках (не проверено в браузере)

Перенесено из legacy/tools/make290.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 289
TO = 290

s = ''


def apply(text):
    global s
    s = text
    _steps()
    return s


def _steps():
    global s
    def rep(old, new, tag, cnt=1):
        global s
        n = s.count(old)
        assert n == cnt, (tag, n)
        s = s.replace(old, new)

    rep("BLOB.scale.set(k, k, 1);", "BLOB.scale.set(k, 1, k);", "shadow-scale")

    rep(r"const ROAD_DEF = \{.*?\n\};".replace('\\{', '{').replace('\\}', '}'), "", "noop", 0) if False else None
    m = re.search(r"const ROAD_DEF = \{.*?\n\};", s, flags=re.S)
    assert m, 'road-def'
    s = s[:m.start()] + """const ROAD_DEF = {
  // сверху вниз: широкие дороги, узкие, парковки/площадки, тротуары, тропинки
  0: ['road', 12, 0.094], 1: ['road', 10, 0.094], 2: ['road', 8, 0.094], 3: ['alley', 6.5, 0.086], 4: ['alley', 4.5, 0.086],
  5: ['pave', 5, 0.078], 6: ['pave', 1.8, 0.070], 7: ['trail', 1.4, 0.062], 8: ['pave', 1.6, 0.070], 9: ['pave', 2.5, 0.078], 10: ['zebra', 3, 0.096]
};""" + s[m.end():]

    rep("    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2, true, grp === 'trail' ? 0.025 : 0.06);",
        "    if (grp === 'pave' || grp === 'trail') ribbon(groups[grp], r.P, width, y, width / 3.2, 3.2, true, (0.55 + width * 0.06) / 2);", "pave-skirt")

    rep("[0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);",
        "[l0[0] / vTile, l0[2] / vTile], [r0[0] / vTile, r0[2] / vTile], [r1[0] / vTile, r1[2] / vTile], [l1[0] / vTile, l1[2] / vTile]);", "uv-world")

    rep("y = 0.056 + a.kind * 0.0005;", "y = 0.078;", "areas-y")

    rep("function animate(", "", "anchor-check", 1) if False else None

    CRT_CODE = r'''var CRT = { mode: 0, amt: 0.6, rt: null, mat: null, scene: null, cam: null };
const CRT_VS = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const CRT_FS = `
uniform sampler2D tDiffuse;
uniform vec2 uRes;
uniform float uMode;
uniform float uAmt;
varying vec2 vUv;
const float hardScan = -8.0;
const float hardPix = -3.0;
const float warpX = 0.031;
const float warpY = 0.041;
const float maskDark = 0.5;
const float maskLight = 1.5;
const float hardBloomPix = -1.5;
const float hardBloomScan = -2.0;
const float bloomAmount = 0.15;
float tl(float c){ return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4); }
float ts(float c){ return c < 0.0031308 ? c * 12.92 : 1.055 * pow(c, 0.41666) - 0.055; }
vec3 toLin(vec3 c){ return vec3(tl(c.r), tl(c.g), tl(c.b)); }
vec3 toSrgb(vec3 c){ return vec3(ts(c.r), ts(c.g), ts(c.b)); }
vec3 fetch(vec2 pos, vec2 off){
  pos = (floor(pos * uRes + off) + 0.5) / uRes;
  return toLin(texture2D(tDiffuse, pos).rgb);
}
vec2 dist2(vec2 pos){ pos = pos * uRes; return -((pos - floor(pos)) - 0.5); }
float gaus(float p, float s){ return exp2(s * p * p); }
vec3 horz3(vec2 pos, float off){
  vec3 b = fetch(pos, vec2(-1.0, off)); vec3 c = fetch(pos, vec2(0.0, off)); vec3 d = fetch(pos, vec2(1.0, off));
  float dst = dist2(pos).x;
  float wb = gaus(dst - 1.0, hardPix), wc = gaus(dst, hardPix), wd = gaus(dst + 1.0, hardPix);
  return (b * wb + c * wc + d * wd) / (wb + wc + wd);
}
vec3 horz5(vec2 pos, float off){
  vec3 a = fetch(pos, vec2(-2.0, off)); vec3 b = fetch(pos, vec2(-1.0, off)); vec3 c = fetch(pos, vec2(0.0, off));
  vec3 d = fetch(pos, vec2(1.0, off)); vec3 e = fetch(pos, vec2(2.0, off));
  float dst = dist2(pos).x;
  float wa = gaus(dst - 2.0, hardPix), wb = gaus(dst - 1.0, hardPix), wc = gaus(dst, hardPix), wd = gaus(dst + 1.0, hardPix), we = gaus(dst + 2.0, hardPix);
  return (a * wa + b * wb + c * wc + d * wd + e * we) / (wa + wb + wc + wd + we);
}
vec3 horz7(vec2 pos, float off){
  vec3 a = fetch(pos, vec2(-3.0, off)); vec3 b = fetch(pos, vec2(-2.0, off)); vec3 c = fetch(pos, vec2(-1.0, off));
  vec3 d = fetch(pos, vec2(0.0, off)); vec3 e = fetch(pos, vec2(1.0, off)); vec3 f = fetch(pos, vec2(2.0, off)); vec3 g = fetch(pos, vec2(3.0, off));
  float dst = dist2(pos).x;
  float wa = gaus(dst - 3.0, hardBloomPix), wb = gaus(dst - 2.0, hardBloomPix), wc = gaus(dst - 1.0, hardBloomPix), wd = gaus(dst, hardBloomPix);
  float we = gaus(dst + 1.0, hardBloomPix), wf = gaus(dst + 2.0, hardBloomPix), wg = gaus(dst + 3.0, hardBloomPix);
  return (a * wa + b * wb + c * wc + d * wd + e * we + f * wf + g * wg) / (wa + wb + wc + wd + we + wf + wg);
}
float scanW(vec2 pos, float off){ return gaus(dist2(pos).y + off, hardScan); }
float bloomScanW(vec2 pos, float off){ return gaus(dist2(pos).y + off, hardBloomScan); }
vec2 warp(vec2 pos){
  pos = pos * 2.0 - 1.0;
  pos *= vec2(1.0 + pos.y * pos.y * warpX, 1.0 + pos.x * pos.x * warpY);
  return pos * 0.5 + 0.5;
}
vec3 tri(vec2 pos){
  vec3 a = horz3(pos, -1.0), b = horz5(pos, 0.0), c = horz3(pos, 1.0);
  return a * scanW(pos, -1.0) + b * scanW(pos, 0.0) + c * scanW(pos, 1.0);
}
vec3 bloomPass(vec2 pos){
  vec3 a = horz5(pos, -2.0), b = horz7(pos, -1.0), c = horz7(pos, 0.0), d = horz7(pos, 1.0), e = horz5(pos, 2.0);
  return a * bloomScanW(pos, -2.0) + b * bloomScanW(pos, -1.0) + c * bloomScanW(pos, 0.0) + d * bloomScanW(pos, 1.0) + e * bloomScanW(pos, 2.0);
}
vec3 mask3(vec2 p){
  vec3 m = vec3(maskDark);
  p.x += p.y * 3.0;
  p.x = fract(p.x * 0.166666666);
  if (p.x < 0.333) m.r = maskLight; else if (p.x < 0.666) m.g = maskLight; else m.b = maskLight;
  return m;
}
bool outside(vec2 p){ return p.x < 0.0 || p.y < 0.0 || p.x > 1.0 || p.y > 1.0; }
vec3 lottes(){
  vec2 pos = warp(vUv);
  if (outside(pos)) return vec3(0.0);
  vec3 o = tri(pos) + bloomPass(pos) * bloomAmount;
  o *= mask3(gl_FragCoord.xy);
  return toSrgb(o);
}
vec3 geomLite(){
  vec2 d = vUv * 2.0 - 1.0;
  d *= 1.0 + 0.08 * dot(d, d);
  vec2 uv = d * 0.5 + 0.5;
  if (outside(uv)) return vec3(0.0);
  vec3 c = texture2D(tDiffuse, uv).rgb;
  c *= 0.72 + 0.28 * cos(6.2831853 * uv.y * uRes.y);
  c *= mix(vec3(1.0), mask3(gl_FragCoord.xy), 0.6);
  float v = uv.x * uv.y * (1.0 - uv.x) * (1.0 - uv.y);
  c *= clamp(pow(v * 16.0, 0.2), 0.0, 1.0);
  return c;
}
void main(){
  vec3 src = texture2D(tDiffuse, vUv).rgb;
  vec3 crt = uMode < 1.5 ? lottes() : geomLite();
  gl_FragColor = vec4(mix(src, crt, uAmt), 1.0);
}`;
function crtInit(){
  const v = new THREE.Vector2(); renderer.getSize(v);
  CRT.rt = new THREE.WebGLRenderTarget(v.x, v.y, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: true });
  CRT.mat = new THREE.ShaderMaterial({
    uniforms: { tDiffuse: { value: CRT.rt.texture }, uRes: { value: new THREE.Vector2(v.x, v.y) }, uMode: { value: 0 }, uAmt: { value: 0.6 } },
    vertexShader: CRT_VS, fragmentShader: CRT_FS, depthTest: false, depthWrite: false
  });
  CRT.scene = new THREE.Scene();
  CRT.scene.add(new THREE.Mesh(new THREE.PlaneBufferGeometry(2, 2), CRT.mat));
  CRT.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
}
function crtResize(){
  if (!CRT.rt) return;
  const v = new THREE.Vector2(); renderer.getSize(v);
  CRT.rt.setSize(v.x, v.y); CRT.mat.uniforms.uRes.value.set(v.x, v.y);
}
function crtApply(){
  if (!CRT.mat) return;
  const c = Settings.cur || {};
  CRT.mode = c.crt || 0;
  CRT.amt = (typeof c.crtAmt === 'number' ? c.crtAmt : 60) / 100;
  CRT.mat.uniforms.uMode.value = CRT.mode; CRT.mat.uniforms.uAmt.value = CRT.amt;
}

const Settings = {'''
    rep("const Settings = {", CRT_CODE, "crt-block")

    rep("  blobUpdate();\n  renderer.render(scene, camera);\n}\n\ninit();\nboot();",
        "  blobUpdate();\n  if (CRT.mode > 0){\n    renderer.setRenderTarget(CRT.rt);\n    renderer.render(scene, camera);\n    renderer.setRenderTarget(null);\n    renderer.render(CRT.scene, CRT.cam);\n  } else renderer.render(scene, camera);\n}\n\ninit();\nboot();", "render")

    rep("  renderer.setSize(w, h, false);", "  renderer.setSize(w, h, false);\n  crtResize();", "resize")
    rep("  grainInit();", "  grainInit();\n  crtInit();\n  crtApply();", "init")
    rep("gamma: 1, bright: 1,", "gamma: 1, bright: 1, crt: 0, crtAmt: 60,", "defaults")
    rep("    this.cur = Object.assign({}, p, keep);",
        "    keep.crt = this.cur.crt; keep.crtAmt = this.cur.crtAmt;\n    this.cur = Object.assign({}, p, keep);", "preset-keep")
    rep("    if (GRAIN) updateGrain(0.5);", "    if (GRAIN) updateGrain(0.5);\n    crtApply();", "apply")
    rep("    set('s-gamma', c.gamma); set('s-bright', c.bright);",
        "    set('s-gamma', c.gamma); set('s-bright', c.bright);\n    set('s-crt', c.crt || 0); set('s-crtAmt', typeof c.crtAmt === 'number' ? c.crtAmt : 60);", "sync")
    rep("  bind('s-scale',  'scale',  v => parseFloat(v));",
        "  bind('s-scale',  'scale',  v => parseFloat(v));\n  bind('s-crt', 'crt', v => parseInt(v, 10));\n  bind('s-crtAmt', 'crtAmt', v => parseInt(v, 10));", "bind")
    rep("    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';",
        "    const eCa = $('v-crtAmt'); if (eCa) eCa.textContent = (typeof c.crtAmt === 'number' ? c.crtAmt : 60) + '%';\n    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';", "label")
    rep("      </div><!-- /pane-gfx -->", """        <div class="row"><label>Эффект CRT</label>
          <select id="s-crt">
            <option value="0">выкл</option>
            <option value="1">CRT-Lottes (порт)</option>
            <option value="2">CRT-Geom (упрощённый)</option>
          </select></div>
        <div class="row"><label>Сила CRT</label>
          <input type="range" id="s-crtAmt" min="0" max="100" step="5"><span class="val" id="v-crtAmt"></span></div>
      </div><!-- /pane-gfx -->""", "ui")

    rep("const VERSION = 'v0.1.289';", "const VERSION = 'v0.1.290';", "ver")
    rep("<title>PS1 City Walker — v0.1.289</title>", "<title>PS1 City Walker — v0.1.290</title>", "title")
    rep("<h3>PS1 City Explorer — v0.1.289</h3>", "<h3>PS1 City Explorer — v0.1.290</h3>", "h3")
