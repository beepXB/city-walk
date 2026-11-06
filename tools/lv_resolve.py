#!/usr/bin/env python3
"""Сборка базы зданий с этажностью и комментарием (v1.1.216 data).

Приоритет этажности:
  1. gkh2.csv по адресу (улица + дом)                       -> lv_src = gkh2
  2. building:levels из map/map.osm                          -> lv_src = osm
  3. оценка по категории (таблица из gen_v205)              -> lv_src = оценка
Ручной комментарий/значение (manual_levels) имеет наивысший приоритет,
если заполнено поле manual_levels в map/building_db.csv (см. README в DEVLOG).

Выход: map/building_db.csv (одна строка на здание OSM).
Колонка comment — свободное поле для ручных правок.
"""
import csv, io, re, math, json, os, sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OSM = os.path.join(ROOT, 'map', 'map.osm')
_gkh_new = os.path.join(ROOT, 'data', 'gkh2.csv')
GKH = _gkh_new if os.path.exists(_gkh_new) else os.path.join(ROOT, 'legacy', 'protos', 'gkh2.csv')
OUT = os.path.join(ROOT, 'map', 'building_db.csv')
OLD = OUT  # если файл уже есть, ручные поля сохраняются

DEFAULT_LV = {0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}
BCAT = {'apartments':0,'dormitory':1,'house':2,'detached':2,'terrace':2,'bungalow':2,'semidetached_house':2,
 'garages':3,'garage':3,'shed':3,'carport':3,
 'industrial':4,'warehouse':4,'service':4,'roof':4,'construction':4,'greenhouse':4,'hut':4,'sty':4,'barn':4,'factory':4,'manufacture':4,
 'school':5,'kindergarten':6,'hospital':7,'clinic':7,
 'retail':8,'commercial':8,'kiosk':8,'supermarket':8,'office':8,'shop':8,
 'civic':9,'university':9,'public':9,'government':9,'chapel':9,'train_station':9,'college':9,'museum':9,'theatre':9}

R = 6378137.0
def ll_to_m(lat, lon):
    return (lon * math.pi/180) * R * math.cos(math.radians(56.24)), (lat * math.pi/180) * R

def norm(s):
    s = s.lower().replace('ё', 'е')
    s = re.sub(r'(^|\s)(ул\.?|улица|пр-кт\.?|пр-т|проспект|пр-д|проезд|пер\.?|переулок|бульвар|мкр\.?|тер\.?|пос\.?|поселок|д\.|дом)(?=\s|$)', ' ', s)
    return re.sub(r'[^а-яa-z0-9]', '', s)

def load_gkh():
    raw = open(GKH, 'rb').read().decode('utf-8-sig')
    idx = {}
    for r in csv.reader(io.StringIO(raw), delimiter=';'):
        if len(r) < 5: continue
        a = r[0].split(';')[0]
        m = re.search(r',\s*(?:д\.?|дом)\s*([^,]+)$', a)
        if not m: continue
        street = a[:m.start()].split(',')[-1]
        key = (norm(street), re.sub(r'[^0-9а-яa-z/]', '', m.group(1).lower()))
        try: lv = int(r[4])
        except: lv = None
        idx.setdefault(key, []).append({'lv': lv, 'year': r[2], 'series': r[3]})
    return idx

def load_old_manual():
    if not os.path.exists(OLD): return {}
    out = {}
    with open(OLD, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            out[r['osm_id']] = {k: r.get(k, '') for k in ('manual_levels', 'comment')}
    return out

def main():
    gkh = load_gkh()
    manual = load_old_manual()
    nodes = {}; ways = {}; rels = []; rows = []
    for ev, el in ET.iterparse(OSM, events=('end',)):
        if el.tag == 'node':
            try: nodes[el.get('id')] = (float(el.get('lat')), float(el.get('lon')))
            except: pass
            el.clear()
        elif el.tag == 'way':
            t = {x.get('k'): x.get('v') for x in el.findall('tag')}
            ways[el.get('id')] = [n.get('ref') for n in el.findall('nd')]
            if 'building' in t: rows.append(('way', el.get('id'), ways[el.get('id')], t))
            el.clear()
        elif el.tag == 'relation':
            t = {x.get('k'): x.get('v') for x in el.findall('tag')}
            mem = [(m.get('type'), m.get('ref'), m.get('role')) for m in el.findall('member')]
            if 'building' in t: rows.append(('relation', el.get('id'), mem, t))
            el.clear()

    def ring_pts(node_ids):
        return [nodes[n] for n in node_ids if n in nodes]

    final_rows = []
    for kind, oid, geom, t in rows:
        if kind == 'way':
            pts = ring_pts(geom)
        else:
            pts = []
            for typ, ref, role in geom:
                if typ == 'way' and role == 'outer' and ref in ways:
                    pts += ring_pts(ways[ref])
        if len(pts) < 3: continue
        la = sum(p[0] for p in pts)/len(pts); lo = sum(p[1] for p in pts)/len(pts)
        xs = [ll_to_m(p[0], p[1]) for p in pts]
        a = 0
        for i in range(len(xs)-1):
            a += xs[i][0]*xs[i+1][1] - xs[i+1][0]*xs[i][1]
        bt = t.get('building', '')
        final_rows.append({'osm_type': kind, 'osm_id': oid, 'lat': round(la,6), 'lon': round(lo,6),
                           'area_m2': round(abs(a)/2,1), 'building': bt, 'cat': BCAT.get(bt),
                           'name': t.get('name',''), 'street': t.get('addr:street',''),
                           'housenumber': t.get('addr:housenumber',''), 'osm_levels': t.get('building:levels',''),
                           # v1.1.220: комментарии из JOSM (теги note / description)
                           'osm_note': (t.get('note') or t.get('description') or '')})
    rows = final_rows

    # v1.1.226: максимальная площадь по каждому адресу — для определения пристроек
    addr_max_area = {}
    for r in rows:
        if not r.get('street') or not r.get('housenumber'): continue
        k2 = (norm(r['street']), re.sub(r'[^0-9а-яa-z/]', '', r['housenumber'].lower()))
        addr_max_area[k2] = max(addr_max_area.get(k2, 0), float(r.get('area_m2') or 0))

    counts = {'gkh2': 0, 'osm': 0, 'оценка': 0, 'manual': 0}
    for r in rows:
        r['gkh_levels'] = ''
        key = (norm(r['street']), r['housenumber'].lower().replace(' ', '')) if r['street'] and r['housenumber'] else None
        g = gkh.get(key) if key else None
        if g and g[0]['lv'] is not None:
            # v1.1.226: gkh2 — реестр ЖИЛФОНДА, сопоставление по адресу (улица+дом).
            # Если по адресу есть жилой дом и пристройка, ОБА получают его этажность.
            # Курчатова 2: жилой 530 м² / 9 эт. + сарай 26.9 м² — сарай получал 9 эт.
            # Правило: пристройка = площадь меньше 45% от самого крупного здания
            # по тому же адресу. Такие gkh2 не берут.
            bt226 = r.get('building', '')
            area226 = float(r.get('area_m2') or 0)
            max_area226 = addr_max_area.get(key, 0) if key else 0
            is_outbuilding = max_area226 > 0 and area226 < max_area226 * 0.45
            жилое = bt226 in ('apartments', 'house', 'dormitory', 'detached', 'terrace')
            if (жилое or bt226 in ('yes', '')) and not is_outbuilding:
                r['gkh_levels'] = g[0]['lv']; final = g[0]['lv']; src = 'gkh2'
        else:
            try: lv_osm = int(float(r['osm_levels']))
            except: lv_osm = 0
            if lv_osm > 0:
                final = lv_osm; src = 'osm'
            else:
                cat = r['cat'] if r['cat'] is not None else 10
                final = DEFAULT_LV.get(cat, 2); src = 'оценка'
        man = manual.get(r['osm_id'], {})
        r['manual_levels'] = man.get('manual_levels', '')
        # v1.1.220: если ручного комментария нет — берём note/description из OSM (ставится в JOSM)
        r['comment'] = man.get('comment', '') or r.get('osm_note', '')
        if r['manual_levels']:
            try:
                final = int(r['manual_levels']); src = 'manual'
            except: pass
        r['final_levels'] = final; r['lv_src'] = src
        counts[src] = counts.get(src, 0) + 1

    cols = ['osm_type','osm_id','lat','lon','area_m2','building','cat','name','street','housenumber',
            'osm_levels','gkh_levels','final_levels','lv_src','manual_levels','osm_note','comment']
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader(); w.writerows(rows)
    print('зданий:', len(rows), counts, '->', OUT)

if __name__ == '__main__':
    main()
