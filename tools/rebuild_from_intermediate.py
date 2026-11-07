#!/usr/bin/env python3
"""Пересобрать HTML из шаблона + JSON в data/intermediate/<версия>/.

Заменяет блоки const CITY / TERRAIN / FOREST в HTML-шаблоне на содержимое
соответствующих .json. Всё остальное (движок, стили, звук) не трогает.

Использование:
    # проверить roundtrip: собрать 216 обратно и сравнить с оригиналом
    python3 tools/rebuild_from_intermediate.py --check

    # собрать новый релиз
    python3 tools/rebuild_from_intermediate.py \
        --template releases/city_v1.1.216.html \
        --data data/intermediate/v1.1.217 \
        --out releases/city_v1.1.217.html

2026-11-06 11:18 · claude-haiku-5-5
"""
import argparse, hashlib, os, re, sys

BLOCKS = ('CITY', 'TERRAIN', 'FOREST')


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def rebuild(template_path, data_dir, out_path):
    html = open(template_path, encoding='utf-8').read()
    replaced = []
    for name in BLOCKS:
        jp = os.path.join(data_dir, name + '.json')
        if not os.path.exists(jp):
            print('  %-8s пропущен (нет %s)' % (name, jp))
            continue
        payload = open(jp, encoding='utf-8').read()
        pat = re.compile(r'(const %s = )\{.*?\};(\n)' % name, re.S)
        if not pat.search(html):
            print('  %-8s НЕ НАЙДЕН в шаблоне' % name)
            continue
        html = pat.sub(lambda m: m.group(1) + payload + ';' + m.group(2), html, count=1)
        replaced.append(name)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8', newline='') as f:
        f.write(html)
    print('собрано: %s  блоки: %s' % (out_path, ', '.join(replaced) or 'нет'))
    return out_path


def check():
    """Собрать 215 и 216 из их же данных и сравнить с оригиналами байт-в-байт."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ok = True
    for ver in ('v1.1.215', 'v1.1.216', 'v1.1.217', 'v1.1.218', 'v1.1.219', 'v1.1.220', 'v1.1.221', 'v1.1.222', 'v1.1.223', 'v1.1.224', 'v1.1.225', 'v1.1.226', 'v1.1.227', 'v1.1.228', 'v1.1.229', 'v1.1.230', 'v1.1.231', 'v1.1.232', 'v1.1.233'):
        src = os.path.join(root, 'releases', 'city_%s.html' % ver)
        data = os.path.join(root, 'data', 'intermediate', ver)
        tmp = '/tmp/rebuild_%s.html' % ver
        if not (os.path.exists(src) and os.path.isdir(data)):
            print('%-9s пропуск (нет файлов)' % ver)
            continue
        rebuild(src, data, tmp)
        a, b = sha(src), sha(tmp)
        same = a == b
        ok = ok and same
        print('%-9s %s  %s' % (ver, 'СОВПАЛО' if same else 'РАЗОШЛОСЬ', a[:16]))
    print('\nИТОГ:', 'roundtrip чистый' if ok else 'ЕСТЬ РАСХОЖДЕНИЯ')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='проверить roundtrip 215 и 216')
    ap.add_argument('--template')
    ap.add_argument('--data')
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if not (a.template and a.data and a.out):
        ap.error('нужны --template, --data, --out (или --check)')
    rebuild(a.template, a.data, a.out)


if __name__ == '__main__':
    main()
