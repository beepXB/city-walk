#!/usr/bin/env python3
"""Характеристики домов в базу (v0.1.294 data).

Правило отбора: в базу идёт только то, что видно в игре или влияет на вид.
Бухгалтерия ЖКХ (УК, помещения, кадастровый номер, «исправный/аварийный»)
выброшена.

ЗАПОЛНЯЕТСЯ из источников по адресу:
  gkh2.csv          -> year_built, series
  zheleznogorsk_fund -> area_house
  series (правило)  -> material

ПУСТО, задел на будущее (данных пока нет ни в одном источнике):
  height_m, roof_shape, roof_color, wall_color,
  entrances, windows_per_floor, basement, heritage, renovated
Колонки заведены сразу, чтобы не менять схему базы третий раз.
Где данные появятся — заполнять здесь, приоритет по lv_src.

ТЕХНИЧЕСКОЕ:
  flags — пометки о качестве данных, чтобы мусор не уехал в игру.

Порядок сборки:
  python3 tools/lv_resolve.py    # OSM + gkh2 + manual -> база
  python3 tools/db_enrich.py     # характеристики -> новые колонки
Оба идемпотентны. Обратный порядок бессмысленен: lv_resolve пересобирает файл.

Запуск: python3 tools/db_enrich.py [--dry]
"""
import csv, io, os, re, sys, zipfile, collections

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB   = os.path.join(ROOT, 'map', 'building_db.csv')
GKH  = os.path.join(ROOT, 'data', 'gkh2.csv')
FUND = os.path.join(ROOT, 'data', 'zheleznogorsk_fund.zip')
FUND_IN = 'zheleznogorsk_fund.csv'

COLS = ['osm_type', 'osm_id', 'lat', 'lon', 'area_m2', 'building', 'cat', 'name',
        'street', 'housenumber', 'osm_levels', 'gkh_levels', 'final_levels', 'lv_src',
        # --- играбельные свойства ---
        'year_built', 'series', 'material', 'area_house',
        # --- задел: колонки есть, данных нет ---
        'height_m', 'roof_shape', 'roof_color', 'wall_color',
        'entrances', 'windows_per_floor', 'basement', 'heritage', 'renovated',
        # --- техника ---
        'flags',
        'manual_levels', 'osm_note', 'comment']

FILLED = ['year_built', 'series', 'material', 'area_house']
EMPTY  = ['height_m', 'roof_shape', 'roof_color', 'wall_color',
          'entrances', 'windows_per_floor', 'basement', 'heritage', 'renovated']
EXTRA  = FILLED + EMPTY + ['flags']          # что lv_resolve обязан протащить

# --- материал стен по серии ----------------------------------------------
# Только то, в чём уверен. Всё остальное (БШ/БМ/СМ/РМ/ПШ, «индивидуальный
# проект», «спец.проект», фамилии проектировщиков) остаётся пустым: угадывать
# материал дома по неясному коду — хуже, чем не иметь поля.
PANEL = ['1-335', '335', '83-эл', '83', 'iii-83', '111-83', '111л', '97']
BRICK = ['1-447', '1-419', '1-418', '1-404', '1-148', '244']
BLOCK = ['1-528']


def material_of(series):
    """Серия -> панель | кирпич | блок | дерево | '' (не знаю)."""
    s = (series or '').lower().replace('ё', 'е').strip()
    if not s or s in ('-', '..', 'нет', '1'):
        return ''
    if 'панел' in s:
        return 'панель'
    if 'кирпич' in s:
        return 'кирпич'
    if 'дерев' in s:
        return 'дерево'
    if 'железобетон' in s or 'жб' in s:
        return 'панель'
    head = s.split('-')[0].strip()
    for p in BRICK:
        if s.startswith(p) or head == p:
            return 'кирпич'
    for p in PANEL:
        if s.startswith(p) or head == p:
            return 'панель'
    for p in BLOCK:
        if s.startswith(p):
            return 'блок'
    return ''


def norm(s):
    """Улица -> ключ сравнения: снимает тип улицы, ё→е, всё кроме букв/цифр."""
    s = s.lower().replace('ё', 'е')
    s = re.sub(r'(^|\s)(ул\.?|улица|пр-кт\.?|пр-т|проспект|пр-д|проезд|пер\.?|переулок'
               r'|бульвар|мкр\.?|тер\.?|пос\.?|поселок|д\.|дом)(?=\s|$)', ' ', s)
    return re.sub(r'[^а-яa-z0-9]', '', s)


def house_key(hn):
    return re.sub(r'[^0-9а-яa-z/]', '', hn.lower())


def split_addr(a):
    """'662973, край Красноярский, г Железногорск, ул. Ленина, д. 39' -> ('ленина','39')"""
    a = re.sub(r'^\d{6},\s*', '', a.strip())
    m = re.search(r',\s*д\.?\s*([^,]+)$', a)
    if not m:
        return None
    return norm(a[:m.start()].split(',')[-1]), house_key(m.group(1))


def load_gkh():
    """gkh2.csv: Адрес;Кадастровый;Год;Серия;Этажей;Состояние;УК;Помещений"""
    idx = collections.defaultdict(list)
    raw = open(GKH, 'rb').read().decode('utf-8-sig')
    for r in csv.reader(io.StringIO(raw), delimiter=';'):
        if len(r) < 5 or r[0].lower().startswith('адрес'):
            continue
        k = split_addr(r[0])
        if not k:
            continue
        idx[k].append({'year': r[2].strip(), 'series': r[3].strip(), 'lv': r[4].strip()})
    return idx


def load_fund():
    """Реестр жилфонда: строка = помещение, дом склеиваем по адресу."""
    idx = collections.defaultdict(list)
    with zipfile.ZipFile(FUND) as z:
        raw = z.read(FUND_IN).decode('utf-8-sig', errors='replace')
    for r in csv.reader(io.StringIO(raw), delimiter='|'):
        if len(r) < 11:
            continue
        k = split_addr(r[0])
        if k:
            idx[k].append(r[10].strip())
    return idx


def _int(s):
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return 0


def main():
    dry = '--dry' in sys.argv
    gkh, fund = load_gkh(), load_fund()

    with open(DB, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))

    st = collections.Counter()
    for r in rows:
        for c in COLS:
            r.setdefault(c, '')
        key = None
        if r.get('street') and r.get('housenumber'):
            key = (norm(r['street']), house_key(r['housenumber']))

        g = gkh.get(key) if key else None
        if g:
            best = max(g, key=lambda x: _int(x['lv']))
            r['year_built'] = best['year']
            r['series']     = best['series']
            st['gkh2'] += 1

        f = fund.get(key) if key else None
        if f:
            areas = [float(x) for x in f if re.fullmatch(r'\d+(\.\d+)?', x)]
            if areas:
                r['area_house'] = f'{max(areas):.1f}'
                st['fund'] += 1

        r['material'] = material_of(r.get('series'))

        # --- пометки о качестве данных ---
        fl = []
        y = _int(r.get('year_built'))
        if y and (y < 1920 or y > 2026):
            fl.append(f'год{y}')
        lv = _int(r.get('final_levels'))
        a, ah = _int(r['area_m2']), _int(r.get('area_house'))
        if lv and a > 100 and ah:
            ratio = ah / a
            if abs(ratio - lv * 0.78) > max(1.5, lv * 0.5):
                fl.append('этажи≠площадь')
        if key and not g and not f:
            fl.append('нет в реестрах')
        if not key:
            fl.append('без адреса')
        r['flags'] = ';'.join(fl)

    st['нет в реестрах'] = sum(1 for r in rows if 'нет в реестрах' in r['flags'])
    st['без адреса'] = sum(1 for r in rows if 'без адреса' in r['flags'])

    print('зданий:', len(rows))
    print(f'  из gkh2   {st["gkh2"]}')
    print(f'  из фонда  {st["fund"]}')
    print(f'  нет в реестрах {st["нет в реестрах"]}, без адреса {st["без адреса"]}')
    print('  заполнено:')
    for c in FILLED + ['flags']:
        print(f'    {c:<13} {sum(1 for r in rows if (r.get(c) or "").strip()):>5}')
    print('  материал:', dict(collections.Counter(r['material'] for r in rows)))
    print('  флаги:', dict(collections.Counter(
        f for r in rows for f in (r['flags'].split(';') if r['flags'] else []))))

    if dry:
        print('--dry: файл не тронут')
        return

    tmp = DB + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, DB)
    print('->', DB)


if __name__ == '__main__':
    main()
