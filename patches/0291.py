"""v0.1.290 -> v0.1.291: CRT убран, UV дорог откатаны к 289; объединение дорог, освещение рельефа, пена ночью не сделаны

Перенесено из legacy/tools/make291.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 290
TO = 291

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

    m = re.search(r"var CRT = \{.*?\nfunction crtApply\(\)\{.*?\n\}\n", s, flags=re.S)
    assert m, 'crt-block'
    s = s[:m.start()] + s[m.end():]

    rep("  blobUpdate();\n  if (CRT.mode > 0){\n    renderer.setRenderTarget(CRT.rt);\n    renderer.render(scene, camera);\n    renderer.setRenderTarget(null);\n    renderer.render(CRT.scene, CRT.cam);\n  } else renderer.render(scene, camera);\n}",
        "  blobUpdate();\n  renderer.render(scene, camera);\n}", "render")
    rep("  renderer.setSize(w, h, false);\n  crtResize();", "  renderer.setSize(w, h, false);", "resize")
    rep("  grainInit();\n  crtInit();\n  crtApply();", "  grainInit();", "init")
    rep("    if (GRAIN) updateGrain(0.5);\n    crtApply();", "    if (GRAIN) updateGrain(0.5);", "apply")
    rep("    keep.crt = this.cur.crt; keep.crtAmt = this.cur.crtAmt;\n", "", "keep")
    rep(" crt: 0, crtAmt: 60,", "", "defaults")
    rep("    set('s-gamma', c.gamma); set('s-bright', c.bright);\n    set('s-crt', c.crt || 0); set('s-crtAmt', typeof c.crtAmt === 'number' ? c.crtAmt : 60);",
        "    set('s-gamma', c.gamma); set('s-bright', c.bright);", "sync")
    rep("  bind('s-crt', 'crt', v => parseInt(v, 10));\n  bind('s-crtAmt', 'crtAmt', v => parseInt(v, 10));\n", "", "bind")
    rep("    const eCa = $('v-crtAmt'); if (eCa) eCa.textContent = (typeof c.crtAmt === 'number' ? c.crtAmt : 60) + '%';\n", "", "label")
    s, k = re.subn(r'        <div class="row"><label>Эффект CRT</label>.*?<span class="val" id="v-crtAmt"></span></div>\n', "", s, flags=re.S)
    assert k == 1, ('ui', k)

    rep("[l0[0] / vTile, l0[2] / vTile], [r0[0] / vTile, r0[2] / vTile], [r1[0] / vTile, r1[2] / vTile], [l1[0] / vTile, l1[2] / vTile]);",
        "[0, cum[i] / vTile], [uSpan, cum[i] / vTile], [uSpan, cum[i+1] / vTile], [0, cum[i+1] / vTile]);", "uv-revert")

    rep("const VERSION = 'v0.1.290';", "const VERSION = 'v0.1.291';", "ver")
    rep("<title>PS1 City Walker — v0.1.290</title>", "<title>PS1 City Walker — v0.1.291</title>", "title")
    rep("<h3>PS1 City Explorer — v0.1.290</h3>", "<h3>PS1 City Explorer — v0.1.291</h3>", "h3")
