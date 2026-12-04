"""293: three.js r128 и GLTFLoader вшиты в HTML вместо CDN — файл становится автономным.

До этого релиз тянул две библиотеки с cdnjs и jsdelivr при каждом открытии:
без сети (или с заблокированным CDN) игра не запускалась, хотя обещано «двойной
клик, без интернета». Здесь оба файла из vendor/ вставляются внутрь HTML.

Заодно поднимается версия в трёх местах: <title>, <h3> в загрузчике и константа
VERSION — они должны совпадать с именем файла (правило из AGENTS.md).
"""

from pathlib import Path

from patchlib import sub_all, sub_once

VENDOR = Path(__file__).resolve().parent.parent / "vendor"

OLD_VERSION = "v1.1.292"
NEW_VERSION = "v1.1.293"
VERSION_OCCURRENCES = 3  # title, h3, const VERSION

THREE_TAG = '<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>'
LOADER_TAG = '<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js"></script>'


def _inline(name: str) -> str:
    """Прочитать вендорный файл и убедиться, что он не порвёт HTML."""
    path = VENDOR / name
    if not path.exists():
        raise FileNotFoundError(f"нет vendor/{name} — вендоринг невозможен")
    js = path.read_text(encoding="utf-8")
    low = js.lower()
    if "</script" in low:
        raise ValueError(f"vendor/{name}: внутри есть '</script' — встроить в HTML нельзя")
    if "<!--" in js:
        raise ValueError(f"vendor/{name}: внутри есть '<!--' — встроить в HTML нельзя")
    return js


def apply(html: str) -> str:
    three = _inline("three.min.js")
    loader = _inline("GLTFLoader.js")

    html = sub_once(
        html, THREE_TAG, "<script>\n" + three + "</script>", "тег three.js с CDN"
    )
    html = sub_once(
        html, LOADER_TAG, "<script>\n" + loader + "</script>", "тег GLTFLoader с CDN"
    )
    html = sub_all(
        html, OLD_VERSION, NEW_VERSION, "версия в title/h3/VERSION", expect=VERSION_OCCURRENCES
    )
    return html
