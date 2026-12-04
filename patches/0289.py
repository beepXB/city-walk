"""v0.1.288 -> v0.1.289: зерно 6% при полном дожде, подпись глубины с битами, тень радиальная, дороги на одном уровне с порядком отрисовки, тротуары и тропинки тоньше, дождь как в 287; исправлены даты и статус 287–288

Перенесено из legacy/tools/make289.py (2026-12-04). Правки те же — точные
строковые замены с assert на количество совпадений. Убраны чтение
и запись /home/user/..., print и прогон node --check: вход и выход
теперь через build.py. Соседний релиз читается через _load(N).
"""
import re

FROM = 288
TO = 289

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

    rep("  const o = p < 0.02 ? 0 : 0.30 * Math.pow(p, 0.55);",
        "  const o = p < 0.02 ? 0 : 0.06 * p;", "grain")

    rep("      el2.textContent = String(n + 1);",
        "      el2.textContent = (n + 1) + ' (' + bits + ' бит)';", "levels-label")

    rep("function animate(", """var BLOB = null, BLOB_TEX = null;
function blobTexture(){
  const cv = document.createElement('canvas'); cv.width = cv.height = 64;
  const x = cv.getContext('2d');
  const gr = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(0,0,0,0.75)');
  gr.addColorStop(0.5, 'rgba(0,0,0,0.45)');
  gr.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = gr; x.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(cv);
  return t;
}
function blobUpdate(){
  if (!BLOB){
    BLOB_TEX = BLOB_TEX || blobTexture();
    const g = new THREE.PlaneBufferGeometry(0.6, 0.6);
    g.rotateX(-Math.PI / 2);
    BLOB = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: BLOB_TEX, transparent: true,
      depthWrite: false, fog: false, color: 0xffffff }));
    BLOB.renderOrder = 6;
    scene.add(BLOB);
  }
  const gy = TER.get(player.x, player.z);
  const h = Math.max(0, player.y - gy);
  const k = Math.max(0.6, 1 - 0.4 * Math.min(1, h / 1.1));
  const day = (shared && shared.uDayMix) ? shared.uDayMix.value : 1;
  BLOB.position.set(player.x, gy + 0.12, player.z);
  BLOB.scale.set(k, k, 1);
  BLOB.material.opacity = (0.25 + 0.75 * day) * (0.6 + 0.4 * (1 - h / 1.1 < 0 ? 0 : 1 - h / 1.1));
  BLOB.visible = !player.inWater;
}

function animate(""", "blob")

    rep("  renderer.render(scene, camera);\n}\n\ninit();\nboot();",
        "  blobUpdate();\n  renderer.render(scene, camera);\n}\n\ninit();\nboot();", "blob-call")

    rep("const ROAD_DEF = {", "const ROAD_DEF = {\n  // v0.1.289: все дорожные поверхности на одном уровне, порядок задаёт renderOrder\n  // (тропинка < плитка < площадка < узкая < широкая), а не разные высоты\n  // ROAD_BASE_Y — высота над рельефом", 1)
    rep("  0: ['road', 12, 0.098], 1: ['road', 10, 0.096], 2: ['road', 8, 0.094], 3: ['alley', 6.5, 0.090], 4: ['alley', 4.5, 0.088],\n  5: ['pave', 5, 0.084], 6: ['pave', 1.8, 0.080], 7: ['trail', 1.4, 0.076], 8: ['pave', 1.6, 0.082], 9: ['pave', 2.5, 0.084], 10: ['zebra', 3, 0.100]",
        "  0: ['road', 12, 0.060], 1: ['road', 10, 0.060], 2: ['road', 8, 0.060], 3: ['alley', 6.5, 0.060], 4: ['alley', 4.5, 0.060],\n  5: ['pave', 5, 0.060], 6: ['pave', 1.8, 0.060], 7: ['trail', 1.4, 0.060], 8: ['pave', 1.6, 0.060], 9: ['pave', 2.5, 0.060], 10: ['zebra', 3, 0.060]", "road-def")

    rep("    const y = y0 + (i % 5) * 0.0003;", "    const y = y0;", "road-y")

    rep("true, grp === 'trail' ? 0.05 : 0.12);",
        "true, grp === 'trail' ? 0.025 : 0.06);", "pave-skirt")

    rep("  meshFrom(G.alley, makeMat(T.alley, 0, true));\n  meshFrom(G.road,  makeMat(T.road,  0, true));",
        "  roadMesh(G.alley, T.alley, 4);\n  roadMesh(G.road,  T.road,  5);", "alley-road")
    rep("  meshFrom(G.pave,  makeMat(T.paving, 0, true));\n  meshFrom(G.trail, makeMat(T.trail, 0, true));\n  meshFrom(G.zebra, makeMat(T.zebra, 0, true));",
        "  roadMesh(G.pave,  T.paving, 2);\n  roadMesh(G.trail, T.trail, 1);\n  roadMesh(G.zebra, T.zebra, 3);", "pave-trail-zebra")

    rep("function meshFrom(g, mat, cull, indexed){",
        """function roadMesh(g, tex, order){
  const m = meshFrom(g, makeMat(tex, 0, true));
  if (m){ m.renderOrder = order; m.material.depthFunc = THREE.LessEqualDepth; }
  return m;
}
function meshFrom(g, mat, cull, indexed){""", "roadmesh-fn")

    rep("const VERSION = 'v0.1.287';", "const VERSION = 'v0.1.289';", "ver")
    rep("<title>PS1 City Walker — v0.1.287</title>", "<title>PS1 City Walker — v0.1.289</title>", "title")
    rep("<h3>PS1 City Explorer — v0.1.287</h3>", "<h3>PS1 City Explorer — v0.1.289</h3>", "h3")
