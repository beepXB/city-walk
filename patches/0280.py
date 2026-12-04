"""v0.1.279 -> v0.1.280: каустики без aShT и гашение у берега, сваш с fbm пеной и шумом фазы вдоль берега

Перенесено из legacy/tools/make280.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 279
TO = 280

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

    NEW_CAUST = r'''  // ---------- КАУСТИКИ ----------
  // v0.1.280: направление от ветра, как в 277 (касательная у берега давала сингулярности)
  vec2 wper = vec2(-wdir.y, wdir.x);

  float i0f = floor(uPhase);
  float tt  = smoothstep(0.55, 1.0, fract(uPhase));
  float fa  = mod(i0f, 4.0);
  float fb  = mod(i0f + 1.0, 4.0);

  vec2 ruv = vec2(dot(vBase, wper), dot(vBase, wdir));
  vec2 c1 = ruv / 18.0;
  vec2 c2 = ruv / 44.0 + vec2(0.31, 0.17);
  float ca1 = mix(texture2D(uWave, vec2((fract(c1.x) + fa) * 0.25, fract(c1.y))).r,
                  texture2D(uWave, vec2((fract(c1.x) + fb) * 0.25, fract(c1.y))).r, tt);
  float ca2 = mix(texture2D(uWave, vec2((fract(c2.x) + fa) * 0.25, fract(c2.y))).r,
                  texture2D(uWave, vec2((fract(c2.x) + fb) * 0.25, fract(c2.y))).r, tt);
  float caust = ca1 * 0.70 + ca2 * 0.30;

  // каустики от метра глубины, к трём гаснут: у берега их не видно
  float camt = 0.32 * smoothstep(1.0, 3.5, vDep) * (1.0 - smoothstep(70.0, 210.0, vDepth));
  c *= 1.0 - camt * 0.45;
  c += vec3(0.86, 0.93, 0.98) * caust * camt * 0.55;

'''

    NEW_SWASH = r'''const SWASH_FS = `
uniform float uPhase, uWindSpeed, uBright, uGamma, uLevels, uDayMix;
uniform vec3 uSun, uFog;
uniform vec2 uFogRange;
varying float vOut, vAlong, vDepth, vGround, vLevel;

float vhash(vec2 p){
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p){
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(vhash(i), vhash(i + vec2(1.0, 0.0)), u.x),
             mix(vhash(i + vec2(0.0, 1.0)), vhash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm2(vec2 p){ return 0.62 * vnoise(p) + 0.38 * vnoise(p * 2.13 + 7.3); }

void main(){
  float depth = vLevel - vGround;

  // фаза и высота выбега шумом по берегу: участки прибоя не в такт
  float ph = uPhase * 0.62 + vAlong * 0.035;
  ph += (vnoise(vec2(vAlong * 0.045, 0.0)) - 0.5) * 4.0;
  ph += (vnoise(vec2(vAlong * 0.02, uPhase * 0.03)) - 0.5) * 2.0;
  float s  = sin(ph);
  float ampR = mix(0.30, 1.7, clamp(uWindSpeed / 12.0, 0.0, 1.0));
  ampR *= 0.55 + 0.9 * vnoise(vec2(vAlong * 0.03 + 3.1, uPhase * 0.015));
  float runup = mix(0.10, 1.0, 0.5 + 0.5 * s) * ampR;

  float wet = smoothstep(-runup, -runup + 0.30, depth);
  if (wet <= 0.02) discard;

  float edge = smoothstep(-runup - 0.45, -runup + 0.10, depth)
             * (1.0 - smoothstep(-0.10, 0.55, depth));
  // гладкий шум вместо floor-хеша (тот давал блоки 40 см)
  float fb = fbm2(vec2(vAlong * 2.2, depth * 4.0 + uPhase * 0.02));
  float foam = edge * mix(0.35, 1.0, smoothstep(0.30, 0.70, fb))
             * (0.5 + 0.5 * smoothstep(-0.9, 0.5, s));

  vec3 shal = mix(vec3(0.090, 0.165, 0.170), vec3(0.150, 0.275, 0.270), uDayMix);
  vec3 deep = mix(vec3(0.055, 0.115, 0.150), vec3(0.085, 0.180, 0.225), uDayMix);
  vec3 c = mix(shal, deep, smoothstep(0.25, 1.30, depth));
  vec3 foamCol = vec3(0.90, 0.93, 0.95);
  c = mix(c, foamCol, clamp(foam * 1.15, 0.0, 1.0));

  float a = wet * mix(0.30, 0.94, smoothstep(-runup, 0.25, depth));
  a = max(a, foam * 0.9);

  float f = clamp((vDepth - uFogRange.x) / (uFogRange.y - uFogRange.x), 0.0, 1.0);
  c = mix(c, uFog, f);
  c = pow(max(c, vec3(0.0)), vec3(1.0 / max(uGamma, 0.05))) * uBright;
  c = floor(c * uLevels + 0.5) / uLevels;
  gl_FragColor = vec4(c, a);
}
`;'''

    # 1. откат направления каустик: убрать aShT целиком
    rep("\nattribute vec2 aShT;", "", 'attr')
    rep(" varying vec2 vShT;", "", 'varying', cnt=2)
    rep(" vShT = aShT;", "", 'assign')
    rep("function newG(){ return { p: [], n: [], uv: [], idx: [], sht: [] }; }",
        "function newG(){ return { p: [], n: [], uv: [], idx: [] }; }", 'newg')

    pat = r"\n[ \t]*const st = shoreTangent\(x, z\);\n[ \t]*g\.sht\.push\(st\[0\], st\[1\]\);"
    assert len(re.findall(pat, s)) == 2, len(re.findall(pat, s))
    s = re.sub(pat, "", s)

    pat2 = r"\n  if \(g\.sht && g\.sht\.length\)\n    geo\.setAttribute\('aShT'[^\n]*"
    assert len(re.findall(pat2, s)) == 1
    s = re.sub(pat2, "", s)

    assert s.count("function shoreTangent") == 1
    a = s.index("// v0.1.279: касательная вдоль берега.")
    endtok = "return [tx / L, tz / L];\n}\n"
    b = s.index(endtok, a) + len(endtok)
    s = s[:a] + s[b:]

    # 2. каустики: направление от ветра, гашение от 1 до 3.5 м глубины
    assert s.count("  // ---------- КАУСТИКИ ----------") == 1
    assert s.count("  // ---------- барашки ----------") == 1
    assert s.count("vec2 wper") == 0
    a = s.index("  // ---------- КАУСТИКИ ----------")
    b = s.index("  // ---------- барашки ----------")
    s = s[:a] + NEW_CAUST + s[b:]

    # 3. сваш: гладкая пена и шум фазы/амплитуды вдоль берега
    assert s.count("const SWASH_FS = `") == 1
    i2 = s.index("const SWASH_FS = `")
    j2 = s.index("`;", i2) + 2
    s = s[:i2] + NEW_SWASH + s[j2:]

    # 4. версия
    rep("const VERSION = 'v0.1.279';", "const VERSION = 'v0.1.280';", 'ver')
    rep("<title>PS1 City Walker — v0.1.279</title>", "<title>PS1 City Walker — v0.1.280</title>", 'title')
    rep("<h3>PS1 City Explorer — v0.1.279</h3>", "<h3>PS1 City Explorer — v0.1.280</h3>", 'h3')
