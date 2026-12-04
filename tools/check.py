#!/usr/bin/env python3
"""Проверки релиза city-walk — только то, что проверяется без глаз.

Визуал оценивает владелец проекта. Здесь — структурные проверки, которые ловят
поломку раньше, чем она доедет до браузера:

    1. синтаксис всего инлайн-JS (node --check, каждый блок отдельно);
    2. данные: CITY / TERRAIN / FOREST — валидный JSON и согласованные размеры;
    3. обязательные функции на месте (buildWorld, collide, …) — их нельзя терять;
    4. внешние ссылки: с --require-offline падает, если файл тянет что-то из сети;
    5. размер файла в разумных пределах.

    python3 tools/check.py                       проверить релиз из config.yaml
    python3 tools/check.py path/to/city.html     проверить конкретный файл
    python3 tools/check.py --require-offline     потребовать полную автономность

Код выхода: 0 — всё чисто, 1 — есть ошибки.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"

# Порог «это не релиз»: 292 весит 6,85 МБ, ниже 1 МБ — обрезанный файл.
MIN_SIZE = 1_000_000
MAX_SIZE = 40_000_000

# Функции, потеря которых ломает игру мгновенно (см. AGENTS.md).
REQUIRED_MARKERS = ["buildWorld", "collide", "decodeCity", "CAT_STYLE"]

# JSON-объекты, вшитые в HTML как литералы `const NAME = {...};`
DATA_OBJECTS = ["CITY", "TERRAIN", "FOREST"]

URL_RE = re.compile(r"https?://[^\s\"'`)<>,;]+")
# То, что реально вызывает загрузку из сети: атрибуты тегов и CSS url(...)
LOAD_ATTR_RE = re.compile(r"""(?:\b(?:src|href)\s*=\s*|<url\(|url\()["']?https?://[^\s"'`)>]+""", re.I)
# Явные загрузчики в коде: fetch / importScripts / XHR-открытие по http
LOAD_CALL_RE = re.compile(
    r"""(?:\bfetch\s*\(|\bimportScripts\s*\(|\.open\s*\(\s*["'](?:GET|POST)["']\s*,\s*)["']https?://[^\s"'`)]+""",
    re.I,
)
SCRIPT_RE = re.compile(r"<script([^>]*)>(.*?)</script>", re.DOTALL)


class Result:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def ok(self, msg: str) -> None:
        print(f"  ok   {msg}")

    def warn(self, msg: str) -> None:
        print(f"  !    {msg}")
        self.warnings.append(msg)

    def fail(self, msg: str) -> None:
        print(f"  FAIL {msg}")
        self.errors.append(msg)


# ---------------------------------------------------------------- JSON из литерала

def extract_json_literal(html: str, name: str) -> str | None:
    """Найти `const NAME = {...}` и вернуть объект как текст JSON.

    Сканирование с учётом строк и экранирования: фигурные скобки внутри строк
    данных (названия улиц и т.п.) не должны сбивать подсчёт.
    """
    m = re.search(rf"\bconst\s+{name}\s*=\s*", html)
    if not m:
        return None
    i = html.find("{", m.end())
    if i < 0:
        return None

    depth = 0
    in_str = False
    quote = ""
    esc = False
    for j in range(i, len(html)):
        c = html[j]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                in_str = False
        else:
            if c in "\"'":
                in_str = True
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return html[i:j + 1]
    return None


# ---------------------------------------------------------------- проверки

def check_size(path: Path, res: Result) -> None:
    size = path.stat().st_size
    mb = size / 1024 / 1024
    if size < MIN_SIZE:
        res.fail(f"файл {size} байт ({mb:.2f} МБ) — слишком мал, похоже на обрезанный релиз")
    elif size > MAX_SIZE:
        res.fail(f"файл {size} байт ({mb:.2f} МБ) — больше {MAX_SIZE / 1024 / 1024:.0f} МБ")
    else:
        res.ok(f"размер {mb:.2f} МБ")


def check_js(html: str, res: Result) -> None:
    """Синтаксис каждого инлайн-блока через node --check."""
    node = shutil.which("node")
    if node is None:
        res.warn("node не найден — синтаксис JS не проверен (это пропуск, а не успех)")
        return

    blocks = []
    for m in SCRIPT_RE.finditer(html):
        attrs, body = m.group(1), m.group(2)
        if "src=" in attrs:
            continue
        if not body.strip():
            continue
        blocks.append((m.start(), body))

    if not blocks:
        res.fail("в файле нет инлайн-JS — это не релиз игры")
        return

    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for n, (_, body) in enumerate(blocks, 1):
            f = Path(tmp) / f"block{n}.js"
            f.write_text(body, encoding="utf-8")
            p = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
            kb = len(body.encode("utf-8")) / 1024
            if p.returncode != 0:
                bad += 1
                first = (p.stderr or "").strip().splitlines()
                detail = first[0] if first else "нет вывода"
                res.fail(f"блок JS #{n} ({kb:.0f} КБ): синтаксическая ошибка — {detail}")
            else:
                res.ok(f"блок JS #{n} ({kb:.0f} КБ): синтаксис в порядке")
    if bad == 0:
        print(f"  ok   проверено блоков: {len(blocks)}")


def check_data(html: str, res: Result) -> None:
    found = {}
    for name in DATA_OBJECTS:
        lit = extract_json_literal(html, name)
        if lit is None:
            res.fail(f"{name}: не найден литерал `const {name} = {{...}}`")
            continue
        try:
            found[name] = json.loads(lit)
        except json.JSONDecodeError as e:
            res.fail(f"{name}: невалидный JSON — {e}")
            continue
        print(f"  ok   {name}: JSON валиден, {len(lit) / 1024:.0f} КБ")

    city = found.get("CITY")
    if city:
        need = ["n", "b", "r", "a", "f", "t", "w"]
        missing = [k for k in need if k not in city]
        if missing:
            res.fail(f"CITY: нет ключей {missing}")
        else:
            res.ok(f"CITY: зданий {len(city['b'])}, дорог {len(city['r'])}, "
                   f"площадей {len(city['a'])}, имён {len(city['n'])}")

    terrain = found.get("TERRAIN")
    if terrain:
        nx, nz, h = terrain.get("n"), terrain.get("m"), terrain.get("h")
        if None in (nx, nz, h):
            res.fail("TERRAIN: нет n / m / h")
        elif len(h) != nx * nz:
            res.fail(f"TERRAIN: len(h)={len(h)}, ожидалось n*m={nx * nz}")
        else:
            res.ok(f"TERRAIN: {nx}×{nz} = {len(h)} высот, шаг {terrain.get('dx')}×{terrain.get('dz')} м")

    forest = found.get("FOREST")
    if forest:
        ch = forest.get("ch")
        if not isinstance(ch, list):
            res.fail("FOREST: нет массива ch")
        else:
            res.ok(f"FOREST: чанков {len(ch)}, chunkSize {forest.get('chunkSize')}")


def check_markers(html: str, res: Result) -> None:
    lost = [m for m in REQUIRED_MARKERS if m not in html]
    if lost:
        res.fail(f"пропали обязательные функции: {', '.join(lost)}")
    else:
        res.ok(f"обязательные функции на месте ({len(REQUIRED_MARKERS)})")


def check_external(html: str, res: Result, require_offline: bool) -> None:
    """Разделяем «тянет из сети» и «упоминает URL в тексте».

    Ссылки на спецификации внутри three.js и GLTFLoader — это комментарии,
    а `http://www.w3.org/1999/xhtml` — строковая константа-неймспейс. Ни то, ни другое
    в сеть не ходит, поэтому ошибкой не считается: иначе проверка бесполезна.
    """
    loads = sorted({m.group(0).strip() for m in LOAD_ATTR_RE.finditer(html)})
    calls = sorted({m.group(0).strip() for m in LOAD_CALL_RE.finditer(html)})
    mentions = sorted({u.rstrip(".,;") for u in URL_RE.findall(html)})

    if loads:
        for x in loads[:8]:
            res.fail(f"грузит из сети: {x[:110]}")
    else:
        res.ok("атрибуты src/href и CSS url() без внешних адресов")

    if calls:
        for x in calls[:8]:
            res.fail(f"загружает в коде: {x[:110]}")
    else:
        res.ok("fetch / importScripts / XHR на внешние адреса не найдены")

    if mentions:
        res.warn(f"упоминаний URL в тексте: {len(mentions)} "
                 f"(комментарии, лицензии, неймспейсы — в сеть не ходят)")
        for u in mentions[:3]:
            print(f"         {u[:90]}")
    else:
        res.ok("упоминаний URL нет вообще")

    if require_offline and (loads or calls):
        res.fail(f"требуется автономность, но загрузок из сети: {len(loads) + len(calls)}")


def check_tags(html: str, res: Result) -> None:
    n_src = len(re.findall(r"<script[^>]*\bsrc=", html))
    n_inline = len(SCRIPT_RE.findall(html)) - n_src
    print(f"  ..   script: {n_inline} инлайн, {n_src} внешних")
    if "<html" not in html.lower():
        res.fail("нет тега <html>")
    if "</body>" not in html.lower():
        res.warn("нет закрывающего </body> — файл может быть обрезан")


# ---------------------------------------------------------------- запуск

def default_release() -> Path | None:
    try:
        import yaml
        cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
        ver = cfg.get("version")
        if ver:
            p = ROOT / "releases" / f"city_v{ver}.html"
            if p.exists():
                return p
    except Exception:
        pass
    candidates = sorted((ROOT / "releases").glob("city_v*.html"))
    return candidates[-1] if candidates else None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Структурные проверки релиза city-walk.")
    ap.add_argument("release", nargs="?", help="путь к HTML (по умолчанию — релиз из config.yaml)")
    ap.add_argument("--require-offline", action="store_true",
                    help="считать внешние ссылки ошибкой")
    args = ap.parse_args(argv)

    path = Path(args.release) if args.release else default_release()
    if path is None or not path.exists():
        print("проверка невозможна: файл релиза не найден", file=sys.stderr)
        return 1
    if not path.is_absolute():
        path = (ROOT / path) if (ROOT / path).exists() else path

    print(f"проверяю: {path.name}\n")
    res = Result()
    check_size(path, res)

    html = path.read_text(encoding="utf-8", newline="")
    check_tags(html, res)
    check_js(html, res)
    check_data(html, res)
    check_markers(html, res)
    check_external(html, res, args.require_offline)

    print()
    if res.errors:
        print(f"итог: {len(res.errors)} ошибок, {len(res.warnings)} предупреждений")
        for e in res.errors:
            print(f"  - {e}")
        return 1
    print(f"итог: чисто ({len(res.warnings)} предупреждений)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
