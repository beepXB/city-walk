#!/usr/bin/env python3
"""Сборка релиза city-walk: база + патчи → releases/city_v<версия>.html

Заменяет вереницу make280.py … make292.py. Один скрипт на все версии,
никаких абсолютных путей: корень репозитория считается от расположения файла.

    python3 tools/build.py            собрать релиз по config.yaml
    python3 tools/build.py --verify   проверить базу: пустые патчи → байт-в-байт
    python3 tools/build.py --list     показать, какие патчи будут применены

Выход — обычный одиночный HTML. Формат файла не меняется: скачал, открыл в браузере.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
PATCH_DIR = ROOT / "patches"
RELEASES_DIR = ROOT / "releases"


class BuildError(Exception):
    """Сборка невозможна. Печатается без трейсбека."""


# ---------------------------------------------------------------- утилиты

def read_text(path: Path) -> str:
    """Читать без преобразования переводов строк — файл должен вернуться байт-в-байт."""
    return path.read_text(encoding="utf-8", newline="")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def human(n: int) -> str:
    return f"{n / 1024 / 1024:.2f} МБ"


def rel(path: Path) -> str:
    """Путь относительно корня — для читаемого вывода. Вне репозитория печатается целиком."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def load_config(path: Path) -> dict:
    try:
        import yaml
    except ImportError:
        raise BuildError("нужен pyyaml: pip install -r requirements.txt")
    if not path.exists():
        raise BuildError(f"нет {rel(path)}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if "base" not in data:
        raise BuildError("в config.yaml не задан base")
    return data


# ---------------------------------------------------------------- патчи

def load_patch(name: str):
    """Импортировать patches/<name> и вернуть модуль."""
    path = PATCH_DIR / name
    if not path.exists():
        raise BuildError(f"патч не найден: patches/{name}")
    sys.path.insert(0, str(ROOT / "tools"))  # чтобы работал `from patchlib import ...`
    spec = importlib.util.spec_from_file_location(f"_patch_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise BuildError(f"не импортируется: patches/{name}")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:
        raise BuildError(f"patches/{name}: ошибка при импорте — {e}")
    if not callable(getattr(mod, "apply", None)):
        raise BuildError(f"patches/{name}: нет функции apply(html) -> str")
    return mod


def apply_patches(html: str, names: list[str]) -> str:
    """Применить патчи по порядку. Патч, который ничего не изменил, — ошибка."""
    if not names:
        print("  патчей нет")
        return html
    out = html
    for name in names:
        mod = load_patch(name)
        before = out
        try:
            out = mod.apply(out)
        except BuildError:
            raise
        except Exception as e:
            raise BuildError(f"patches/{name}: {type(e).__name__}: {e}")
        if not isinstance(out, str):
            raise BuildError(f"patches/{name}: apply() вернула {type(out).__name__}, нужна str")
        if out == before:
            raise BuildError(
                f"patches/{name}: файл не изменился — якорь не совпал.\n"
                f"  Патч, который «прошёл» без изменений, — самая частая причина "
                f"молча потерянной правки."
            )
        delta = len(out) - len(before)
        print(f"  ok  {name}   {delta:+d} байт")
    return out


# ---------------------------------------------------------------- команды

def cmd_list(cfg: dict) -> int:
    names = cfg.get("patches") or []
    print(f"база:   {cfg['base']}")
    print(f"версия: {cfg.get('version', '?')}")
    if not names:
        print("патчи:  нет (сборка вернёт базу без изменений)")
        return 0
    print(f"патчи ({len(names)}):")
    for name in names:
        mod = load_patch(name)
        doc = (mod.__doc__ or "").strip().splitlines()
        first = doc[0] if doc else ""
        print(f"  {name:<34} {first}")
    return 0


def cmd_verify(cfg: dict) -> int:
    """Доказательство, что пайплайн ничего не портит: база + пустые патчи = база."""
    base = ROOT / cfg["base"]
    if not base.exists():
        raise BuildError(f"нет базы: {cfg['base']}")
    original = read_text(base)
    rebuilt = apply_patches(original, [])
    ok = rebuilt.encode("utf-8") == base.read_bytes()
    n = len(rebuilt.encode("utf-8"))

    print(f"база:     {cfg['base']}  ({human(n)})")
    print(f"sha256:   {sha256(base)[:16]}…")
    if ok:
        print("результат: байт-в-байт совпадает ✓")
        return 0
    print("результат: РАСХОЖДЕНИЕ ✗")
    print(f"  пересобрано {len(rebuilt.encode('utf-8'))} байт против {base.stat().st_size} в файле")
    return 1


def cmd_build(cfg: dict, out_dir: str, version: str | None) -> int:
    base = ROOT / cfg["base"]
    if not base.exists():
        raise BuildError(f"нет базы: {cfg['base']}")

    ver = version or cfg.get("version")
    if not ver:
        raise BuildError("не задана версия: добавьте version в config.yaml или передайте --version")

    out = Path(out_dir)
    if not out.is_absolute():
        out = ROOT / out
    target = out / f"city_v{ver}.html"
    if target.resolve() == base.resolve():
        raise BuildError(
            f"цель совпадает с базой ({cfg['base']}).\n"
            f"  Поменяйте version в config.yaml — перезаписывать базу нельзя."
        )

    base_bytes = base.read_bytes()
    print(f"база:   {cfg['base']}  ({human(len(base_bytes))})")
    print(f"версия: {ver}")

    html = apply_patches(read_text(base), cfg.get("patches") or [])

    if len(html) < 100_000:
        raise BuildError(
            f"на выходе {len(html)} байт — это не похоже на релиз (ожидались мегабайты). "
            f"Патч, скорее всего, вернул обрезанный текст."
        )

    write_text(target, html)
    size = target.stat().st_size
    print(f"\nготово: {rel(target)}  ({human(size)}, {size} байт)")
    if size == len(base_bytes) and target.read_bytes() == base_bytes:
        print("файл побайтово равен базе — изменений нет")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Сборка релиза city-walk: база + патчи → один HTML.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--verify", action="store_true",
                    help="проверить, что база воспроизводится байт-в-байт (без патчей)")
    ap.add_argument("--list", action="store_true", help="показать план применения патчей")
    ap.add_argument("--out-dir", default="releases", help="куда писать (по умолчанию releases)")
    ap.add_argument("--version", default=None, help="версия вместо указанной в config.yaml")
    ap.add_argument("--config", default=str(CONFIG_PATH), help="путь к config.yaml")
    args = ap.parse_args(argv)

    try:
        cfg = load_config(Path(args.config))
        if args.list:
            return cmd_list(cfg)
        if args.verify:
            return cmd_verify(cfg)
        return cmd_build(cfg, args.out_dir, args.version)
    except BuildError as e:
        print(f"\nсборка остановлена: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
