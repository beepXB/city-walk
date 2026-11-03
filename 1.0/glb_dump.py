#!/usr/bin/env python3
"""
glb_dump.py — читает .glb без сторонних библиотек (только stdlib).
Выводит человекочитаемую структуру и может выгрузить геометрию в .obj/.csv
чтобы можно было скинуть текстом в чат.

  python3 glb_dump.py k26.glb                 # структура в консоль
  python3 glb_dump.py k26.glb --json out.json # структура в файл
  python3 glb_dump.py k26.glb --obj out.obj   # геометрия в OBJ (текст)
  python3 glb_dump.py k26.glb --csv out.csv   # вершины в CSV
  python3 glb_dump.py k26.glb --obj out.obj --decimate 20   # каждая 20-я грань
"""
import sys, os, json, struct, base64, argparse, math

CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2),
      5125: ('I', 4), 5126: ('f', 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


def load_glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, total = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF':
        raise SystemExit('это не .glb (нет магии glTF). Для .gltf запусти с --gltf')
    off, js, bin_chunk = 12, None, None
    while off < total:
        clen, ctype = struct.unpack_from('<I4s', data, off)
        body = data[off + 8: off + 8 + clen]
        if ctype == b'JSON':
            js = json.loads(body.decode('utf-8'))
        elif ctype == b'BIN\x00':
            bin_chunk = body
        off += 8 + clen + ((4 - clen % 4) % 4 if clen % 4 else 0)
    return js, bin_chunk, len(data)


def buffers(js, bin_chunk, base_dir):
    out = []
    for i, b in enumerate(js.get('buffers', [])):
        uri = b.get('uri')
        if uri is None:
            out.append(bin_chunk or b'')
        elif uri.startswith('data:'):
            out.append(base64.b64decode(uri.split(',', 1)[1]))
        else:
            with open(os.path.join(base_dir, uri), 'rb') as f:
                out.append(f.read())
    return out


def read_accessor(js, bufs, idx):
    acc = js['accessors'][idx]
    fmt, size = CT[acc['componentType']]
    n = NC[acc['type']]
    count = acc['count']
    if 'bufferView' not in acc:
        return [tuple([0] * n) for _ in range(count)]
    bv = js['bufferViews'][acc['bufferView']]
    buf = bufs[bv['buffer']]
    start = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = bv.get('byteStride') or size * n
    vals = []
    for i in range(count):
        o = start + i * stride
        vals.append(struct.unpack_from('<' + fmt * n, buf, o))
    return vals


def node_matrix(node):
    if 'matrix' in node:
        m = node['matrix']  # column-major
        return [[m[0], m[4], m[8], m[12]],
                [m[1], m[5], m[9], m[13]],
                [m[2], m[6], m[10], m[14]],
                [m[3], m[7], m[11], m[15]]]
    t = node.get('translation', [0, 0, 0])
    r = node.get('rotation', [0, 0, 0, 1])
    s = node.get('scale', [1, 1, 1])
    x, y, z, w = r
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[R[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def mmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def xform(m, v):
    x, y, z = v
    return (m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
            m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
            m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3])


def walk(js, idx=0, parent=None, depth=0):
    """Обход дерева узлов: (node_idx, node, мировая матрица, глубина)."""
    M = node_matrix(js['nodes'][idx])
    W = mmul(parent, M) if parent else M
    yield idx, js['nodes'][idx], W, depth
    for c in js['nodes'][idx].get('children', []) or []:
        yield from walk(js, c, W, depth + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--json'); ap.add_argument('--obj'); ap.add_argument('--csv')
    ap.add_argument('--decimate', type=int, default=1)
    a = ap.parse_args()

    js, bin_chunk, size = load_glb(a.path)
    base = os.path.dirname(os.path.abspath(a.path))
    bufs = buffers(js, bin_chunk, base)

    # ---------- структура ----------
    rep = {'file': a.path, 'size_mb': round(size / 1e6, 2),
           'asset': js.get('asset'), 'extensionsUsed': js.get('extensionsUsed'),
           'scenes': js.get('scenes'), 'nodes': [], 'meshes': [], 'materials': [],
           'images': len(js.get('images', [])), 'textures': len(js.get('textures', [])),
           'animations': len(js.get('animations', []))}

    lines = []
    lines.append(f"файл: {a.path}  ({size/1e6:.2f} МБ)")
    lines.append(f"генератор: {js.get('asset', {}).get('generator')}")
    if js.get('extensionsUsed'):
        lines.append(f"расширения: {js['extensionsUsed']}")
    lines.append(f"сцен: {len(js.get('scenes', []))}  узлов: {len(js.get('nodes', []))}  "
                 f"мешей: {len(js.get('meshes', []))}  материалов: {len(js.get('materials', []))}  "
                 f"текстур: {len(js.get('textures', []))}")

    roots = []
    for sc in js.get('scenes', []):
        roots += sc.get('nodes', [])
    if not roots:
        roots = [i for i in range(len(js.get('nodes', []))) if i not in
                 {c for n in js.get('nodes', []) for c in (n.get('children') or [])}]

    lines.append('\n=== УЗЛЫ ===')
    geo = []
    for r in roots:
        for idx, node, W, depth in walk(js, r):
            nm = node.get('name', f'node{idx}')
            pad = '  ' * depth
            mi = node.get('mesh')
            extra = ''
            if mi is not None:
                mesh = js['meshes'][mi]
                for pi, prim in enumerate(mesh['primitives']):
                    at = prim['attributes']
                    cnt = js['accessors'][at['POSITION']]['count']
                    acc = js['accessors'][at['POSITION']]
                    has_n = 'NORMAL' in at
                    has_uv = 'TEXCOORD_0' in at
                    mat = prim.get('material')
                    matn = js['materials'][mat]['name'] if mat is not None and mat < len(js.get('materials', [])) else '—'
                    mx, mn = acc.get('max'), acc.get('min')
                    extra += (f"\n{pad}   prim{pi}: verts={cnt} normals={'да' if has_n else 'НЕТ'} "
                              f"uv={'да' if has_uv else 'нет'} материал={matn}")
                    if mx and mn:
                        extra += (f"\n{pad}   bbox X[{mn[0]:.1f}..{mx[0]:.1f}] "
                                  f"Y[{mn[1]:.1f}..{mx[1]:.1f}] Z[{mn[2]:.1f}..{mx[2]:.1f}]")
                    geo.append((idx, nm, pi, prim, W))
            tr = node.get('translation')
            tss = f"  t={tr}" if tr else ''
            lines.append(f"{pad}[{idx}] {nm}  mesh={mi}{tss}{extra}")
            rep['nodes'].append({'i': idx, 'name': nm, 'mesh': mi,
                                 'translation': tr, 'matrix': node.get('matrix'),
                                 'has_mesh': mi is not None})

    if not geo:
        lines.append('\n!!! НИ ОДНОГО МЕША С ГЕОМЕТРИЕЙ НЕ НАЙДЕНО')

    lines.append('\n=== МАТЕРИАЛЫ ===')
    for i, m in enumerate(js.get('materials', [])):
        pbr = m.get('pbrMetallicRoughness', {})
        lines.append(f"[{i}] {m.get('name','—')} "
                     f"tex={'да' if pbr.get('baseColorTexture') else 'нет'} "
                     f"color={pbr.get('baseColorFactor')}")

    text = '\n'.join(lines)
    print(text)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(rep, f, indent=2, ensure_ascii=False)
        print(f'\nструктура → {a.json}')

    # ---------- OBJ ----------
    if a.obj:
        V, F, off = [], [], 0
        for idx, nm, pi, prim, W in geo:
            pos = [xform(W, v) for v in read_accessor(js, bufs, prim['attributes']['POSITION'])]
            V += pos
            if 'indices' in prim:
                ii = [t[0] for t in read_accessor(js, bufs, prim['indices'])]
            else:
                ii = list(range(len(pos)))
            step = max(1, a.decimate)
            for t in range(0, len(ii) - 2, 3 * step):
                F.append((off + ii[t] + 1, off + ii[t + 1] + 1, off + ii[t + 2] + 1))
            off += len(pos)
        with open(a.obj, 'w', encoding='utf-8') as f:
            f.write(f'# {os.path.basename(a.path)}  verts={len(V)} tris={len(F)}\n')
            for x, y, z in V:
                f.write(f'v {x:.3f} {y:.3f} {z:.3f}\n')
            for t in F:
                f.write(f'f {t[0]} {t[1]} {t[2]}\n')
        print(f'геометрия → {a.obj}  (вершин {len(V)}, граней {len(F)})')

    # ---------- CSV ----------
    if a.csv:
        with open(a.csv, 'w', encoding='utf-8') as f:
            f.write('node,prim,x,y,z\n')
            for idx, nm, pi, prim, W in geo:
                for v in read_accessor(js, bufs, prim['attributes']['POSITION']):
                    p = xform(W, v)
                    f.write(f'{nm},{pi},{p[0]:.3f},{p[1]:.3f},{p[2]:.3f}\n')
        print(f'вершины → {a.csv}')


if __name__ == '__main__':
    main()
