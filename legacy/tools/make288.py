import base64, json, os, re, subprocess, urllib.request

TOK = os.environ["GH_TOKEN"]
API = "https://api.github.com/repos/beepXB/city-walk"

def get(p):
    r = urllib.request.Request(API + p, headers={"Authorization": "Bearer " + TOK, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(r, timeout=300) as f:
        return json.load(f)

head = get("/git/ref/heads/main")["object"]["sha"]
tree = get("/git/trees/" + get("/git/commits/" + head)["tree"]["sha"] + "?recursive=1")["tree"]
blob = [x for x in tree if x["path"] == "releases/city_v0.1.287.html"][0]
s = base64.b64decode(get("/git/blobs/" + blob["sha"])["content"]).decode("utf-8")
open("/home/user/city_v0.1.287.html", "w", encoding="utf-8").write(s)
print("287 из репо:", len(s.encode()), "байт", head[:10])

def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, (tag, n)
    s = s.replace(old, new)

# 1. зерно линейно: 30% при полном дожде
rep("  const o = p < 0.02 ? 0 : 0.30 * Math.pow(p, 0.55);", "  const o = p < 0.02 ? 0 : 0.30 * p;", "grain")

# 2. дождь: подложка уходит в ноль на малых осадках, редкие щелчки капель
rep("""  if (pr >= 0.02){
    // v0.1.285: слабый дождь — больше отдельных капель и меньше глухой подложки
    const pw = Math.min(1, pr);
    setGain(AMB.rain.bed,  'bed',  0.50 + 0.50 * pw, t);
    setGain(AMB.rain.drop, 'drop', 1.80 - 1.20 * pw, t);
  }""", """  if (pr >= 0.02){
    const pw = Math.min(1, pr);
    const bedW = Math.min(1, Math.max(0, (pr - 0.12) / 0.25));
    const dropW = Math.min(1, Math.max(0, (pr - 0.25) / 0.35));
    setGain(AMB.rain.bed,  'bed',  bedW * (0.50 + 0.50 * pw), t);
    setGain(AMB.rain.drop, 'drop', dropW * (1.80 - 1.20 * pw), t);
    AMB.rain.dT -= dt;
    if (AMB.rain.dT <= 0){
      const rate = 0.8 + 45 * Math.pow(pr, 1.2);
      AMB.rain.dT = -Math.log(1 - Math.random()) / rate;
      rainClick(vol('volRain') * M * (0.5 + 0.8 * Math.random()));
    }
  } else AMB.rain.dT = 0;""", "rain-sched")
rep("bed: { g: rainBed, cur: -1 }, drop: { g: rainDrop, cur: -1 } },",
    "bed: { g: rainBed, cur: -1 }, drop: { g: rainDrop, cur: -1 }, dT: 0 },", "rain-obj")
rep("function sfxDrop(vol_){", """// v0.1.288: одна капля — короткий низкочастотный щелчок, без шипения.
function rainClick(v){
  if (!AC || v <= 0.002) return;
  burst({ dur: 0.045, f0: 2200 + Math.random() * 1400, f1: 1000 + Math.random() * 400,
          type: 'lowpass', Q: 1.1, gain: 0.07 * v, att: 0.002 });
}

function sfxDrop(vol_){""", "rain-click")

# 3. дороги: одна высота на тип, без сдвига по индексу (сдвиг давал мерцание)
rep("    const y = y0 + (i % 5) * 0.0003;", "    const y = y0;", "road-y")

# 4. тень персонажа
rep("function animate(", """var BLOB = null;
function blobUpdate(){
  if (!BLOB){
    const g = new THREE.CircleBufferGeometry(0.42, 20);
    g.rotateX(-Math.PI / 2);
    BLOB = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true,
      opacity: 0.42, depthWrite: false, fog: false }));
    BLOB.renderOrder = 4;
    scene.add(BLOB);
  }
  const gy = TER.get(player.x, player.z);
  const h = Math.max(0, player.y - gy);
  const k = Math.max(0.55, 1 - 0.45 * Math.min(1, h / 1.1));
  BLOB.position.set(player.x, gy + 0.05, player.z);
  BLOB.scale.set(k, 1, k);
  BLOB.material.opacity = 0.42 * k;
  BLOB.visible = !player.inWater;
}

function animate(""", "blob-fn")
rep("  renderer.render(scene, camera);\n}\n\ninit();\nboot();",
    "  blobUpdate();\n  if (CRT.mode > 0){\n    renderer.setRenderTarget(CRT.rt);\n    renderer.render(scene, camera);\n    renderer.setRenderTarget(null);\n    CRT.mat.uniforms.tDiffuse.value = CRT.rt.texture;\n    renderer.render(CRT.quad, CRT.quadCam);\n  } else renderer.render(scene, camera);\n}\n\ninit();\nboot();", "render")

# 5. CRT: четыре режима, сила регулируется
CRT_BLOCK = r'''var CRT = { mode: 0, amt: 0.6, rt: null, mat: null, quad: null, quadCam: null };
const CRT_FS = `
uniform sampler2D tDiffuse; uniform vec2 uRes; uniform int uMode; uniform float uAmt;
varying vec2 vUv;
vec3 tap(vec2 uv){ return texture2D(tDiffuse, uv).rgb; }
void main(){
  vec2 uv = vUv;
  if (uMode == 2){
    vec2 d = uv * 2.0 - 1.0;
    d *= 1.0 + 0.10 * uAmt * dot(d, d);
    uv = d * 0.5 + 0.5;
    if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0){ gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  }
  vec3 c = tap(uv);
  if (uMode == 3){
    float dx = uAmt / uRes.x;
    vec3 blur = tap(uv - vec2(2.0*dx,0.0))*0.1 + tap(uv - vec2(dx,0.0))*0.2 + tap(uv)*0.4
              + tap(uv + vec2(dx,0.0))*0.2 + tap(uv + vec2(2.0*dx,0.0))*0.1;
    vec3 sh = vec3(tap(uv + vec2(0.6*dx,0.0)).r, blur.g, tap(uv - vec2(0.6*dx,0.0)).b);
    c = mix(c, sh, 0.6);
  }
  if (uMode == 1 || uMode == 2 || uMode == 3){
    vec3 g = vec3(0.0);
    float dy = 1.2 / uRes.y, dxg = 1.2 / uRes.x;
    g += max(tap(uv + vec2(dxg,0.0)) - 0.6, 0.0);
    g += max(tap(uv - vec2(dxg,0.0)) - 0.6, 0.0);
    g += max(tap(uv + vec2(0.0,dy)) - 0.6, 0.0);
    g += max(tap(uv - vec2(0.0,dy)) - 0.6, 0.0);
    c += g * 0.25 * uAmt;
    float lum = dot(c, vec3(0.299, 0.587, 0.114));
    float scan = 0.5 + 0.5 * cos(6.2831853 * uv.y * uRes.y);
    c *= mix(1.0, 0.62 + 0.38 * scan, 0.55 * uAmt * (0.4 + 0.6 * lum));
  }
  if (uMode == 4 || uMode == 1 || uMode == 2 || uMode == 3){
    float px = mod(gl_FragCoord.x, 3.0);
    vec3 mask = vec3(px < 1.0 ? 1.0 : 0.55, (px >= 1.0 && px < 2.0) ? 1.0 : 0.55, px >= 2.0 ? 1.0 : 0.55);
    c *= mix(vec3(1.0), mask, (uMode == 4 ? 0.45 : 0.22) * uAmt);
  }
  if (uMode == 2){
    vec2 v = uv * (1.0 - uv.yx);
    c *= clamp(pow(v.x * v.y * 15.0, 0.25 * uAmt), 0.0, 1.0);
  }
  gl_FragColor = vec4(c, 1.0);
}`;
const CRT_VS = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
function crtInit(){
  const w = Math.max(160, Math.floor(window.innerWidth / CFG.renderScale)), h = Math.max(90, Math.floor(window.innerHeight / CFG.renderScale));
  CRT.rt = new THREE.WebGLRenderTarget(w, h, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: true });
  CRT.mat = new THREE.ShaderMaterial({
    uniforms: { tDiffuse: { value: null }, uRes: { value: new THREE.Vector2(w, h) }, uMode: { value: 0 }, uAmt: { value: 0.6 } },
    vertexShader: CRT_VS, fragmentShader: CRT_FS, depthTest: false, depthWrite: false
  });
  const q = new THREE.Scene();
  CRT.quad = new THREE.Mesh(new THREE.PlaneBufferGeometry(2, 2), CRT.mat);
  CRT.quad.frustumCulled = false;
  q.add(CRT.quad); CRT.quad = q;
  CRT.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
}
function crtApply(){
  const c = Settings.cur || {};
  CRT.mode = c.crt || 0;
  CRT.amt = (typeof c.crtAmt === 'number' ? c.crtAmt : 60) / 100;
  if (CRT.mat){ CRT.mat.uniforms.uMode.value = CRT.mode; CRT.mat.uniforms.uAmt.value = CRT.amt; }
}

const Settings = {'''
rep("const Settings = {", CRT_BLOCK, "crt-core")
rep("DEFAULTS: { scale: 3, snap: true, dither: 50, levels: 31, far: 360, fov: 72, gamma: 1, bright: 1,",
    "DEFAULTS: { scale: 3, snap: true, dither: 50, levels: 31, far: 360, fov: 72, gamma: 1, bright: 1, crt: 0, crtAmt: 60,", "defaults")
rep("    this.cur = Object.assign({}, p, keep);",
    "    keep.crt = this.cur.crt; keep.crtAmt = this.cur.crtAmt;\n    this.cur = Object.assign({}, p, keep);", "preset-keep")
rep("    if (GRAIN) updateGrain(0.5);", "    if (GRAIN) updateGrain(0.5);\n    crtApply();", "apply-crt")
rep("    set('s-gamma', c.gamma); set('s-bright', c.bright);",
    "    set('s-gamma', c.gamma); set('s-bright', c.bright);\n    set('s-crt', c.crt || 0); set('s-crtAmt', typeof c.crtAmt === 'number' ? c.crtAmt : 60);", "sync-crt")
rep("  bind('s-scale',  'scale',  v => parseFloat(v));",
    "  bind('s-scale',  'scale',  v => parseFloat(v));\n  bind('s-crt', 'crt', v => parseInt(v, 10));\n  bind('s-crtAmt', 'crtAmt', v => parseInt(v, 10));", "bind-crt")
rep("  renderer.setSize(w, h, false);",
    "  renderer.setSize(w, h, false);\n  if (CRT.rt){ CRT.rt.setSize(w, h); CRT.mat.uniforms.uRes.value.set(w, h); }", "resize-crt")
rep("  grainInit();", "  grainInit();\n  crtInit();\n  crtApply();", "init-crt")
rep("    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';",
    "    const eCa = $('v-crtAmt'); if (eCa) eCa.textContent = (typeof c.crtAmt === 'number' ? c.crtAmt : 60) + '%';\n    const el = $('v-scale'); if (el) el.textContent = c.scale + 'x';", "label-crt")
rep("      </div><!-- /pane-gfx -->", """        <div class="row"><label>Эффект CRT</label>
          <select id="s-crt">
            <option value="0">выкл</option>
            <option value="1">мягкий: строки + маска + свечение</option>
            <option value="2">выпуклый: кривизна + виньетка</option>
            <option value="3">ТВ: цветовой сдвиг + размытие сигнала</option>
            <option value="4">маска: только апертурная решётка</option>
          </select></div>
        <div class="row"><label>Сила CRT</label>
          <input type="range" id="s-crtAmt" min="0" max="100" step="5"><span class="val" id="v-crtAmt"></span></div>
      </div><!-- /pane-gfx -->""", "ui-crt")

rep("const VERSION = 'v0.1.287';", "const VERSION = 'v0.1.288';", "ver")
rep("<title>PS1 City Walker — v0.1.287</title>", "<title>PS1 City Walker — v0.1.288</title>", "title")
rep("<h3>PS1 City Explorer — v0.1.287</h3>", "<h3>PS1 City Explorer — v0.1.288</h3>", "h3")

open("/home/user/city_v0.1.288.html", "w", encoding="utf-8").write(s)
print("288 собран:", len(s.encode()), "байт")
for k, blk in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", s, flags=re.S)):
    fn = f"/tmp/u288_{k}.js"
    open(fn, "w", encoding="utf-8").write(blk)
    r = subprocess.run(["node", "--check", fn], capture_output=True, text=True)
    print("script", k, "OK" if r.returncode == 0 else "FAIL " + r.stderr[:300])
