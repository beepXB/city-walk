#!/usr/bin/env python3
"""build.py — сборка релиза city-walk из базы + цепочки правок.

Зачем. Раньше каждая версия собиралась своим скриптом: make282.py читал
/home/user/city_v0.1.281.html, делал точные строковые замены и писал
/home/user/city_v0.1.282.html. Двенадцать почти одинаковых скриптов,
абсолютный путь к домашнему каталогу в каждом, и никакого способа
пересобрать версию, не имея на руках предыдущую.

Теперь так:

    releases/city_v0.1.280.html   ближайшая готовая версия (база)
    patches/0281.py               правка 280 -> 281
    patches/0282.py               правка 281 -> 282

    python3 tools/build.py 282    соберёт 282 из 280, применив 281 и 282

Правка — обычный Python-модуль с тремя вещами:

    FROM = 281              из какой версии
    TO   = 282              в какую
    def apply(text):        текст HTML -> текст HTML
        ...

Команды:

    python3 tools/build.py --list          что есть, где разрывы
    python3 tools/build.py 282             собрать 282
    python3 tools/build.py 282 --out /tmp/x.html
    python3 tools/build.py 282 --check     собрать и сверить sha256 с релизом
    python3 tools/build.py --check-all     сверить всё, что вообще собирается

Проверка --check и есть приёмка сборщика: если sha256 собранного файла
совпадает с лежащим в releases/, значит цепочка правок воспроизводит
историю байт в байт. Не совпало — где-то правка потерялась или
применилась дважды.
"""
import argparse
import hashlib
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    import yaml
except ImportError:
    sys.exit('нужен pyyaml: python3 -m pip install -r requirements.txt')


class BuildError(Exception):
    pass


# ---------------------------------------------------------------- настройки

def load_config(path=None):
    path = path or os.path.join(ROOT, 'config.yaml')
    with open(path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f) or {}
    defaults = {
        'version': {'prefix': 'v0.1.'},
        'paths': {
            'releases': 'releases',
            'patches': 'patches',
            'release_pattern': 'city_{prefix}{n}.html',
        },
        'build': {'verify_js': False},
    }
    for section, values in defaults.items():
        cfg.setdefault(section, {})
        for key, val in values.items():
            cfg[section].setdefault(key, val)
    return cfg


def abs_path(cfg, key):
    return os.path.join(ROOT, cfg['paths'][key])


def release_name(cfg, version):
    return cfg['paths']['release_pattern'].format(
        prefix=cfg['version']['prefix'], n=version)


def releases(cfg):
    """{номер версии: путь к файлу} для всего, что лежит в releases/."""
    pattern = cfg['paths']['release_pattern']
    rx = re.compile('^' + re.escape(pattern)
                    .replace(re.escape('{prefix}'),
                             re.escape(cfg['version']['prefix']))
                    .replace(re.escape('{n}'), r'(\d+)') + '$')
    out = {}
    folder = abs_path(cfg, 'releases')
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        m = rx.match(name)
        if m:
            out[int(m.group(1))] = os.path.join(folder, name)
    return out


# ------------------------------------------------------------------ правки

class Patch:
    def __init__(self, path, module):
        self.path = path
        self.name = os.path.basename(path)
        self.from_ = int(getattr(module, 'FROM', -1))
        self.to = int(getattr(module, 'TO', -1))
        self.apply = getattr(module, 'apply', None)
        doc = (module.__doc__ or '').strip().splitlines()
        self.desc = doc[0].strip() if doc else ''
        if self.from_ < 0 or self.to < 0:
            raise BuildError('%s: нет FROM/TO' % self.name)
        if self.to != self.from_ + 1:
            raise BuildError('%s: TO (%d) должен быть FROM+1 (%d)'
                             % (self.name, self.to, self.from_ + 1))
        if not callable(self.apply):
            raise BuildError('%s: нет apply(text)' % self.name)

    def __repr__(self):
        return '<%s %d->%d>' % (self.name, self.from_, self.to)


def load_patches(cfg, verbose=False):
    """{версия_назначения: Patch}. Ошибки в одной правке не валят остальные."""
    folder = abs_path(cfg, 'patches')
    out, broken = {}, []
    if not os.path.isdir(folder):
        return out, broken
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.py') or name.startswith('_'):
            continue
        path = os.path.join(folder, name)
        try:
            spec = importlib.util.spec_from_file_location('patch_' + name[:-3], path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            patch = Patch(path, module)
        except Exception as exc:                       # noqa: BLE001
            broken.append((name, str(exc)))
            continue
        if patch.to in out:
            broken.append((name, 'дубль: %s уже собирает %d'
                           % (out[patch.to].name, patch.to)))
            continue
        patch.module = module
        out[patch.to] = patch
        if verbose:
            print('  %-14s %d -> %d  %s'
                  % (patch.name, patch.from_, patch.to, patch.desc))
    return out, broken


# ------------------------------------------------------------------ цепочка

def find_base(target, available):
    """Ближайшая готовая версия не новее target."""
    older = [v for v in available if v <= target]
    return max(older) if older else None


def build_chain(base, target, patches):
    if base is None:
        raise BuildError('нет ни одного релиза не новее %d' % target)
    if base == target:
        return []
    chain, version = [], base
    while version < target:
        patch = patches.get(version + 1)
        if patch is None:
            raise BuildError(
                'разрыв: нет правки для %d->%d (есть база %d, цель %d)'
                % (version, version + 1, base, target))
        chain.append(patch)
        version = patch.to
    return chain


def make_loader(available):
    """Правки читают соседние релизы через _load(N) вместо /home/user/..."""
    def load(version):
        if version not in available:
            raise BuildError('правке нужен релиз %d, а его нет в releases/'
                             % version)
        return open(available[version], encoding='utf-8').read()
    return load


def render(cfg, base_path, chain, loader=None):
    text = open(base_path, encoding='utf-8').read()
    if loader is None:
        loader = make_loader({})
    for patch in chain:
        patch.module._load = loader
        try:
            text = patch.apply(text)
        except AssertionError as exc:
            raise BuildError('%s: не сошлось — %s' % (patch.name, exc))
        if not isinstance(text, str):
            raise BuildError('%s: apply() вернул не строку' % patch.name)
    return text


def stamp_of(cfg, text):
    rx = re.escape(cfg['version']['prefix']) + r'(\d+)'
    m = re.search(r"const VERSION = '" + rx + r"'", text)
    return int(m.group(1)) if m else None


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ---------------------------------------------------------------- вывод/CLI

def cmd_list(cfg):
    avail = releases(cfg)
    patches, broken = load_patches(cfg)
    print('релизы в releases/: %d' % len(avail))
    if avail:
        print('  %d..%d' % (min(avail), max(avail)))
    print('правки в patches/: %d' % len(patches))
    for patch in sorted(patches.values(), key=lambda p: p.to):
        print('  %-14s %d -> %d  %s'
              % (patch.name, patch.from_, patch.to, patch.desc))
    if broken:
        print('битые правки: %d' % len(broken))
        for name, why in broken:
            print('  %s: %s' % (name, why))
    gaps = []
    for version in sorted(avail):
        if version + 1 not in avail and version + 1 in patches:
            continue
        if version + 1 not in patches and version + 1 not in avail:
            gaps.append(version + 1)
    if gaps:
        print('разрывы цепочки после: %s' % ', '.join(str(g - 1) for g in gaps[:12]))


def cmd_build(cfg, target, out, check, verify_js):
    avail = releases(cfg)
    patches, _ = load_patches(cfg)
    # при --check цель уже лежит в releases/, поэтому базу ищем строго ниже
    base = find_base(target - 1 if check else target, avail)
    chain = build_chain(base, target, patches)
    if not chain:
        path = avail.get(target)
        print('база и цель совпадают: %d уже лежит в %s' % (target, path))
        return 0
    print('база %d -> цель %d, правок: %d' % (base, target, len(chain)))
    for patch in chain:
        print('  %-14s %d -> %d  %s'
              % (patch.name, patch.from_, patch.to, patch.desc))
    text = render(cfg, avail[base], chain, make_loader(avail))

    version = stamp_of(cfg, text)
    if version != target:
        print('ВНИМАНИЕ: в HTML стоит версия %s, а собрана %d' % (version, target))

    if verify_js:
        verify_scripts(text)

    if check:
        path = avail.get(target)
        if not path:
            print('сверять не с чем: релиза %d нет' % target)
            return 1
        old = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        new = sha(text)
        same = old == new
        print('было %s' % old)
        print('стало %s' % new)
        print('ИТОГ: %s' % ('совпало байт в байт' if same else 'НЕ СОВПАЛО'))
        return 0 if same else 2

    dest = out or os.path.join(abs_path(cfg, 'releases'), release_name(cfg, target))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('записано: %s (%d байт)' % (dest, len(text.encode('utf-8'))))
    return 0


def verify_scripts(text):
    import subprocess
    import tempfile
    blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>',
                        text, flags=re.S)
    if not blocks:
        print('  js: <script> не найдены')
        return
    with tempfile.TemporaryDirectory() as tmp:
        for i, block in enumerate(blocks):
            path = os.path.join(tmp, 'block%d.js' % i)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(block)
            res = subprocess.run(['node', '--check', path],
                                 capture_output=True, text=True)
            print('  js %d: %s' % (i, 'OK' if res.returncode == 0
                                   else 'FAIL ' + res.stderr.strip()[:300]))


def cmd_check_all(cfg):
    avail = releases(cfg)
    patches, _ = load_patches(cfg)
    ok = fail = skip = 0
    for target in sorted(avail):
        base = find_base(target - 1, avail)
        try:
            chain = build_chain(base, target, patches)
        except BuildError:
            skip += 1
            continue
        if not chain:
            skip += 1
            continue
        try:
            text = render(cfg, avail[base], chain, make_loader(avail))
        except BuildError as exc:
            fail += 1
            print('  %d  НЕ СОБРАЛОСЬ: %s' % (target, exc))
            continue
        old = hashlib.sha256(open(avail[target], 'rb').read()).hexdigest()
        if old == sha(text):
            ok += 1
            print('  %d  совпало' % target)
        else:
            fail += 1
            print('  %d  НЕ СОВПАЛО (база %d, правок %d)'
                  % (target, base, len(chain)))
    print('итого: совпало %d, не совпало %d, нечем проверить %d'
          % (ok, fail, skip))
    return 0 if fail == 0 else 2


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Сборка релиза city-walk из базы + цепочки правок.')
    ap.add_argument('version', nargs='?', type=int,
                    help='номер версии, например 293')
    ap.add_argument('--list', action='store_true', help='что есть, где разрывы')
    ap.add_argument('--check', action='store_true',
                    help='сверить собранное с лежащим релизом по sha256')
    ap.add_argument('--check-all', action='store_true',
                    help='сверить все версии, которые собираются')
    ap.add_argument('--out', help='куда писать (по умолчанию releases/)')
    ap.add_argument('--verify-js', action='store_true',
                    help='прогнать node --check по <script>')
    args = ap.parse_args(argv)

    cfg = load_config()
    try:
        if args.list:
            cmd_list(cfg)
            return 0
        if args.check_all:
            return cmd_check_all(cfg)
        if args.version is None:
            ap.print_help()
            return 1
        verify_js = args.verify_js or cfg['build'].get('verify_js', False)
        return cmd_build(cfg, args.version, args.out, args.check, verify_js)
    except BuildError as exc:
        print('ошибка сборки: %s' % exc)
        return 2


if __name__ == '__main__':
    sys.exit(main())
