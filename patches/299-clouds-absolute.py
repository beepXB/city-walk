"""v0.1.299: облака — плоский слой на абсолютной высоте, а не купол вокруг камеры.

Что было: `cloudy` — сфера радиусом max(180, camera.far * 0.90), и каждый кадр
`cloudy.position.copy(camera.position)` — то есть купол ехал за камерой вместе с
её ВЫСОТОЙ. Плюс `discard` при vDir.y ниже порога — жёсткая отсечка чуть выше
уровня глаз. Отсюда два симптома, которые владелец и описал:

  * на холме облака поднимались вместе с игроком (купол привязан к камере, а не
    к миру);
  * между горизонтом и слоем облаков открывалась щель: с холма смотришь вниз,
    реальный горизонт уходит ниже, а отсечка остаётся на уровне глаз.

И третье, про «кламп»: радиус купола = far * 0.90. На дефолтном пресете
(far 360 -> camera.far 1080) это 972 м — облака физически жили в километровом
пузыре.

Что стало: экранный квад, в шейдере луч из камеры пересекает плоскость
y = uCloudAlt (1500 м абсолютной высоты). Точка пересечения даёт UV. Отсюда:
слой висит в мире и не едет за игроком; подъём на холм облака не поднимает;
к горизонту плоскость уходит в бесконечность, поэтому щели нет по построению —
её нечем закрывать, она не возникает. Ни far, ни кламп в этом больше не
участвуют: расстояние до слоя считается аналитически, а не геометрией.

Стоимость — один draw call и одно деление на пиксель, то есть дешевле сферы.

Заодно текстура переведена с NearestFilter без мипмапов на мипмапы с
анизотропией: у горизонта плоскость сжимается в тысячи раз, и без мипмапов там
была бы рябь вместо дымки.
"""

from patchlib import PatchError, sub_once

OLD_MAT_START = "  CLOUD_MAT = new THREE.ShaderMaterial({"
OLD_MAT_END = "  // v0.1.252: дождь."

NEW_MAT = r"""  // v0.1.299: облака — плоскость на АБСОЛЮТНОЙ высоте, а не купол вокруг камеры.
  // Луч из камеры пересекает y = uCloudAlt; точка пересечения — это UV. Слой
  // не едет за игроком, к горизонту сходится сам, far и кламп не участвуют.
  CLOUD_MAT = new THREE.ShaderMaterial({
    uniforms: {
      map:      { value: makeCloudTexture() },
      uOffset:  { value: new THREE.Vector2(0, 0) },
      uCoverage:{ value: 0.45 },
      uThreshold:{ value: 0.55 },     // порог из CDF, v0.1.255
      uLit:     { value: new THREE.Vector3(1.0, 0.98, 0.94) },
      uShade:   { value: new THREE.Vector3(0.55, 0.58, 0.66) },
      uSunDir:  { value: new THREE.Vector3(0, 1, 0) },
      uSunLow:  { value: 0 },
      uNight:   { value: 0 },
      uCam:     { value: new THREE.Vector3() },
      uCloudAlt:{ value: 1500 },      // v0.1.299: теперь настоящая высота, м
      uInvProj: { value: new THREE.Matrix4() },
      uCamMat:  { value: new THREE.Matrix4() }
    },
    // depthTest включён по-прежнему: квад рисуется на дальней плоскости (глубина
    // ровно 1.0), поэтому где есть геометрия — облака за ней, где неба нет
    // геометрии — проходят по LEQUAL. depthWrite false, иначе затрёт всё.
    side: THREE.DoubleSide, transparent: true, depthWrite: false, depthTest: true, fog: false,
    vertexShader: `
      varying vec2 vNdc;
      void main(){
        vNdc = position.xy;
        gl_Position = vec4(position.xy, 1.0, 1.0);   // z = 1 -> дальняя плоскость
      }`,
    fragmentShader: `
      uniform sampler2D map; uniform vec2 uOffset;
      uniform float uCoverage; uniform float uThreshold;
      uniform vec3 uLit; uniform vec3 uShade; uniform float uNight;
      uniform vec3 uSunDir; uniform float uSunLow;
      uniform vec3 uCam; uniform float uCloudAlt;
      uniform mat4 uInvProj; uniform mat4 uCamMat;
      varying vec2 vNdc;
      void main(){
        float ocF = smoothstep(0.55, 1.0, uCoverage);

        // луч из камеры в мир
        vec4 vv = uInvProj * vec4(vNdc, 1.0, 1.0);
        vec3 dv = normalize(vv.xyz / vv.w);
        vec3 dw = normalize((uCamMat * vec4(dv, 0.0)).xyz);
        if (abs(dw.y) < 1e-4) discard;              // строго вдоль слоя

        // пересечение с плоскостью слоя; t <= 0 — луч уходит от неё, там небо
        float t = (uCloudAlt - uCam.y) / dw.y;
        if (t <= 0.0) discard;
        t = min(t, 40000.0);
        vec2 p = uCam.xz + dw.xz * t;

        // 0.13 / H — тот же масштаб рисунка, что был у купола при H = 1500
        vec2 uv = p * (0.13 / uCloudAlt) + uOffset;

        float n  = texture2D(map, uv).r;
        float n2 = texture2D(map, uv * 1.7 + uOffset * 1.6 + 0.37).r;
        float dens = n * 0.62 + n2 * 0.38;

        float a = smoothstep(uThreshold - 0.055, uThreshold + 0.055, dens);
        // к горизонту слой уходит в дымку плавно: отсечки нет, есть сход
        a *= 1.0 - smoothstep(15000.0, 40000.0, t);
        a *= mix(0.82, 1.0, uCoverage);
        if (a < 0.004) discard;

        vec3 vh = normalize(vec3(dw.x, 1e-5, dw.z));
        vec3 sh = normalize(vec3(uSunDir.x, 1e-5, uSunDir.z));
        float toward = pow(max(dot(vh, sh), 0.0), 2.0);
        float edgeN = texture2D(map, uv + vec2(0.008, 0.008)).r;
        float edge  = clamp((dens - (edgeN * 0.62 + texture2D(map, (uv + vec2(0.008,0.008)) * 1.7 + uOffset * 1.6 + 0.37).r * 0.38)) * 9.0, 0.0, 1.0);

        float elev = clamp(dw.y, 0.0, 1.0);
        float lit = clamp(0.35 + dens * 0.9 + elev * 0.35, 0.0, 1.0);
        vec3 c = mix(uShade, uLit, lit);
        // при полной облачности небо свинцовое, а не белое (v0.1.257)
        c *= mix(1.0, 0.62, smoothstep(0.55, 1.0, uCoverage));

        // низкое солнце: подбрюшье ловит свет, к солнцу — сильнее (v0.1.255)
        vec3 warmLow = vec3(1.00, 0.52, 0.24);
        c = mix(c, warmLow, toward * uSunLow * 0.72);
        c += vec3(1.0, 0.92, 0.78) * edge * toward * uSunLow * 0.55;

        c *= (1.0 - uNight * 0.88);
        gl_FragColor = vec4(c, a);
      }`
  });
"""

NEW_MESH_OLD = """  cloudy = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), CLOUD_MAT);
  cloudy.scale.setScalar(180); cloudy.renderOrder = -9; cloudy.frustumCulled = false;
  scene.add(cloudy);"""

NEW_MESH = """  // v0.1.299: экранный квад вместо купола-сферы
  cloudy = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), CLOUD_MAT);
  cloudy.renderOrder = -9; cloudy.frustumCulled = false;
  cloudy.matrixAutoUpdate = false;
  scene.add(cloudy);"""

OLD_UPDATE = """  if (cloudy){
    cloudy.position.copy(camera.position);
    // v0.1.258: было 0.72 от far = 403 м при земле до 760 м — облака
    // оказывались ВНУТРИ мира и наезжали на дальние дома. Теперь 0.90.
    cloudy.scale.setScalar(Math.max(180, camera.far * 0.90));
    cloudy.visible = true;      // v0.1.273: купол снова включён — он закрывает горизонт
    const sc = CLOUD_MAT.uniforms;"""

NEW_UPDATE = """  if (cloudy){
    // v0.1.299: ни позиции, ни масштаба — квад экранный, слой в мире
    cloudy.visible = true;
    const sc = CLOUD_MAT.uniforms;
    camera.updateMatrixWorld();
    sc.uInvProj.value.copy(camera.projectionMatrixInverse);
    sc.uCamMat.value.copy(camera.matrixWorld);"""

OLD_TEX = """  t.magFilter = t.minFilter = THREE.NearestFilter;
  t.generateMipmaps = false;"""

NEW_TEX = """  // v0.1.299: мипмапы обязательны — у горизонта плоскость сжимается в тысячи
  // раз, без мипмапов там рябь вместо дымки. Маг-фильтр оставлен Nearest,
  // вблизи облака остаются пиксельными, как весь остальной кадр.
  t.magFilter = THREE.NearestFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 8;"""


def apply(html: str) -> str:
    html = sub_once(html,
        "<title>PS1 City Walker \u2014 v0.1.298</title>",
        "<title>PS1 City Walker \u2014 v0.1.299</title>",
        "версия в title")
    html = sub_once(html,
        "<h3>PS1 City Explorer \u2014 v0.1.298</h3>",
        "<h3>PS1 City Explorer \u2014 v0.1.299</h3>",
        "версия в h3")
    html = sub_once(html,
        "const VERSION = 'v0.1.298';",
        "const VERSION = 'v0.1.299';",
        "версия в VERSION")

    if html.count(OLD_MAT_START) != 1:
        raise PatchError("CLOUD_MAT: якорь не уникален")
    if html.count(OLD_MAT_END) != 1:
        raise PatchError("конец CLOUD_MAT: якорь не уникален")
    a = html.index(OLD_MAT_START)
    b = html.index(OLD_MAT_END)
    if not (a < b):
        raise PatchError("CLOUD_MAT: границы в неверном порядке")
    html = html[:a] + NEW_MAT + html[b:]

    html = sub_once(html, NEW_MESH_OLD, NEW_MESH, "меш облаков")
    html = sub_once(html, OLD_UPDATE, NEW_UPDATE, "обновление облаков")
    html = sub_once(html, OLD_TEX, NEW_TEX, "фильтр текстуры облаков")
    return html
