#!/usr/bin/env python3
"""Извлечь CITY / TERRAIN / FOREST из готового релиза city_vX.html.

Зачем: релизы содержат весь JSON встроенным. Значит их можно разобрать обратно
и пересобрать без DEM и WorldCover — они нужны только чтобы менять рельеф и лес.

Использование:
    python3 tools/extract_release.py releases/city_v0.1.216.html
    python3 tools/extract_release.py releases/city_v0.1.215.html --out data/intermediate/v0.1.215

Результат: <out>/CITY.json, TERRAIN.json, FOREST.json + manifest.json с хешами.

2026-11-06 11:15 · claude-haiku-5-5
"""
import argparse, hashlib, json, os, re, sys

BLOCKS = ('CITY', 'TERRAIN', 'FOREST')

# Нумерация одна: v0.1.<N>. Старые релизы писались как v1.1.<N> — читаем оба,
# но манифест всегда в каноне v0.1.
VERSION_RE = r'v(?:0\.1|1\.1)\.(\d+)'


def pick_version(text):
    m = re.search(VERSION_RE, text)
    return 'v0.1.' + m.group(1) if m else 'unknown'


def extract(html_path, out_dir):
    html = open(html_path, encoding='utf-8').read()
    version = pick_version(html)

    os.makedirs(out_dir, exist_ok=True)
    manifest = {'source': os.path.basename(html_path), 'version': version, 'blocks': {}}

    for name in BLOCKS:
        # блоки заканчиваются на '};\n' и не содержат вложенных '};'
        mm = re.search(r'const %s = (\{.*?\});\n' % name, html, re.S)
        if not mm:
            print('  %-8s НЕ НАЙДЕН' % name)
            continue
        raw = mm.group(1)
        obj = json.loads(raw)  # падает, если формат не строгий JSON
        path = os.path.join(out_dir, name + '.json')
        # пишем ровно как в HTML, чтобы сборка была побайтовой
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(raw)
        h = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        manifest['blocks'][name] = {'bytes': len(raw.encode('utf-8')), 'sha256': h}
        print('  %-8s %9d Б  sha256=%s' % (name, len(raw.encode('utf-8')), h[:16]))

    with open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('html', help='путь к релизу city_vX.html')
    ap.add_argument('--out', default=None, help='папка вывода (по умолчанию data/intermediate/<версия>)')
    a = ap.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = a.out or os.path.join(root, 'data', 'intermediate', pick_version(os.path.basename(a.html)))
    print('извлекаю', a.html, '->', out)
    extract(a.html, out)


if __name__ == '__main__':
    main()
