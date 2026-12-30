"""El empaquetado de un atlas (SPEC-WORLD-SPRITES §4.1) y las hojas de contactos (§4.2).

Sólo numpy y la biblioteca estándar: el PNG se escribe a mano (zlib, filtros por fila) para que
el resultado no dependa de la gestión de color de Blender y sea determinista byte a byte.
"""
import json
import os
import struct
import zlib

import numpy as np

PAD = 2  # margen transparente entre recortes
GRASS = '#70884a'  # PALETTE.grass[0] de apps/web/src/render/art/draw.ts
TEAM = {'blue': '#2f6fc0', 'red': '#b03a34'}  # PALETTE.own y PALETTE.other
SHADOW_ALPHA = 0.35


# ── PNG ──

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = np.abs(p - a), np.abs(p - b), np.abs(p - c)
    return np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))


def write_png(path, rgba):
    """Un PNG RGBA de 8 bits. Elige el filtro de cada fila con la heurística habitual."""
    rgba = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, _ = rgba.shape
    raw = rgba.reshape(h, w * 4).astype(np.int16)
    left = np.zeros_like(raw)
    left[:, 4:] = raw[:, :-4]
    up = np.zeros_like(raw)
    up[1:] = raw[:-1]
    ul = np.zeros_like(raw)
    ul[1:, 4:] = raw[:-1, :-4]
    cands = [raw, raw - left, raw - up, raw - ((left + up) >> 1), raw - _paeth(left, up, ul)]
    cands = [(c % 256).astype(np.uint8) for c in cands]
    scores = np.stack([np.abs(c.astype(np.int8).astype(np.int16)).sum(axis=1) for c in cands])
    best = scores.argmin(axis=0)
    out = bytearray()
    for y in range(h):
        out.append(int(best[y]))
        out += cands[best[y]][y].tobytes()

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(bytes(out), 9)) + chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)


# ── La paleta (SPEC-UNIT-SPRITES Q5: el peso) ──

def quantize(rgba, colors=256, rounds=8):
    """Reduce un RGBA de 8 bits a una paleta de `colors` entradas. Devuelve (índices, paleta).

    Determinista: corte por la mediana ponderada en el espacio premultiplicado (un color casi
    transparente pesa poco) y unas vueltas de k-medias. La entrada 0 es el transparente.
    """
    rgba = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, _ = rgba.shape
    packed = rgba.reshape(-1, 4).view(np.uint32).ravel()
    uniq, inverse, counts = np.unique(packed, return_inverse=True, return_counts=True)
    cols = uniq.view(np.uint8).reshape(-1, 4).astype(np.float64)
    solid = cols[:, 3] > 0
    index_of = np.zeros(len(uniq), dtype=np.int64)
    pts = cols[solid]
    wts = counts[solid].astype(np.float64)
    alpha = pts[:, 3:4] / 255.0
    space = np.concatenate([pts[:, :3] * alpha, pts[:, 3:4]], axis=1)  # premultiplicado
    n = colors - 1
    if len(pts) <= n:
        palette = np.zeros((colors, 4), dtype=np.uint8)
        palette[1:len(pts) + 1] = pts.astype(np.uint8)
        index_of[solid] = np.arange(1, len(pts) + 1)
        return index_of[inverse].reshape(h, w).astype(np.uint8), palette

    # Corte por la mediana: se parte la caja con más error (peso × rango²) por su canal más ancho.
    boxes = [np.arange(len(pts))]
    while len(boxes) < n:
        best, score = None, 0.0
        for i, b in enumerate(boxes):
            if len(b) < 2:
                continue
            rng = space[b].max(axis=0) - space[b].min(axis=0)
            s = wts[b].sum() * float(rng.max()) ** 2
            if s > score:
                best, score = i, s
        if best is None:
            break
        b = boxes.pop(best)
        ch = int((space[b].max(axis=0) - space[b].min(axis=0)).argmax())
        order = b[np.argsort(space[b, ch], kind='stable')]
        acc = np.cumsum(wts[order])
        cut = int(np.searchsorted(acc, acc[-1] / 2.0))
        cut = min(max(cut, 1), len(order) - 1)
        boxes += [order[:cut], order[cut:]]
    centers = np.stack([(space[b] * wts[b, None]).sum(axis=0) / wts[b].sum() for b in boxes])

    def nearest(c):
        out = np.empty(len(space), dtype=np.int64)
        for i in range(0, len(space), 16384):
            d = ((space[i:i + 16384, None, :] - c[None, :, :]) ** 2).sum(axis=2)
            out[i:i + 16384] = d.argmin(axis=1)
        return out

    for _ in range(rounds):
        near = nearest(centers)
        tot = np.bincount(near, weights=wts, minlength=len(centers))
        for ch in range(4):
            s = np.bincount(near, weights=space[:, ch] * wts, minlength=len(centers))
            centers[:, ch] = np.where(tot > 0, s / np.maximum(tot, 1e-9), centers[:, ch])
    near = nearest(centers)
    a = np.clip(np.round(centers[:, 3]), 1, 255)
    rgb = np.clip(np.round(centers[:, :3] * 255.0 / a[:, None]), 0, 255)
    palette = np.zeros((colors, 4), dtype=np.uint8)
    palette[1:len(centers) + 1] = np.concatenate([rgb, a[:, None]], axis=1).astype(np.uint8)
    index_of[solid] = near + 1
    return index_of[inverse].reshape(h, w).astype(np.uint8), palette


def write_png_indexed(path, indices, palette):
    """Un PNG de paleta (8 bits por píxel, con su transparencia en tRNS), sin filtro."""
    indices = np.ascontiguousarray(indices, dtype=np.uint8)
    h, w = indices.shape
    raw = np.zeros((h, w + 1), dtype=np.uint8)
    raw[:, 1:] = indices

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
    png += chunk(b'PLTE', palette[:, :3].tobytes()) + chunk(b'tRNS', palette[:, 3].tobytes())
    png += chunk(b'IDAT', zlib.compress(raw.tobytes(), 9)) + chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)


# ── Recortes ──

def bbox(alpha):
    ys, xs = np.nonzero(alpha)
    if len(xs) == 0:
        return 0, 0, 1, 1
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def clean(rgba):
    rgba = rgba.copy()
    rgba[rgba[..., 3] == 0] = 0
    return rgba


class Frame:
    """Un fotograma con sus pases a pantalla completa y el origen del modelo en (ox, oy).

    `flag`: el punto (x, y) del lienzo donde el cliente pinta la enseña del dueño (la punta del
    mástil de un edificio, SPEC-BUILDING-SPRITES §4.4); sin él, la pinta sobre lo más alto.
    """

    def __init__(self, name, origin, color, mask=None, shadow=None, shadow_flip=None, flag=None):
        self.name, self.origin = name, origin
        self.color, self.mask, self.shadow, self.shadow_flip = color, mask, shadow, shadow_flip
        self.flag = flag


def pack(frames, image_name, max_size=2048):
    """Recorta, reparte en estantes (determinista) y devuelve (rgba, json_dict)."""
    pieces = []  # (clave, recorte, (frame, pase, x0, y0))
    for f in frames:
        x0, y0, x1, y1 = bbox(f.color[..., 3])
        pieces.append(((f.name, 'color'), clean(f.color[y0:y1, x0:x1]), (x0, y0)))
        if f.mask is not None and f.mask[..., 3].any():
            pieces.append(((f.name, 'mask'), clean(f.mask[y0:y1, x0:x1]), (x0, y0)))
        for kind, arr in (('shadow', f.shadow), ('shadowFlip', f.shadow_flip)):
            if arr is None:
                continue
            sx0, sy0, sx1, sy1 = bbox(arr[..., 3])
            pieces.append(((f.name, kind), clean(arr[sy0:sy1, sx0:sx1]), (sx0, sy0)))
    order = sorted(range(len(pieces)), key=lambda i: (-pieces[i][1].shape[0], -pieces[i][1].shape[1], pieces[i][0]))

    best = None
    for width in (512, 1024, 2048):
        if width > max_size:
            break
        pos, x, y, shelf = {}, 0, 0, 0
        ok = True
        for i in order:
            h, w = pieces[i][1].shape[:2]
            if w > width:
                ok = False
                break
            if x + w > width:
                x, y, shelf = 0, y + shelf + PAD, 0
            pos[i] = (x, y)
            x += w + PAD
            shelf = max(shelf, h)
        height = -(-(y + shelf) // 4) * 4
        if not ok or height > max_size:
            continue
        if best is None or width * height < best[0] * best[1]:
            best = (width, height, pos)
    if best is None:
        raise RuntimeError(f'{image_name}: no cabe en {max_size}×{max_size}')
    width, height, pos = best

    atlas = np.zeros((height, width, 4), dtype=np.uint8)
    entries = {f.name: {} for f in frames}
    origin = {f.name: f.origin for f in frames}
    flags = {f.name: f.flag for f in frames if getattr(f, 'flag', None) is not None}
    for i, ((name, kind), arr, (x0, y0)) in enumerate(pieces):
        px, py = pos[i]
        h, w = arr.shape[:2]
        atlas[py:py + h, px:px + w] = arr
        ox, oy = origin[name]
        e = entries[name]
        if kind == 'color':
            e.update(x=px, y=py, w=w, h=h, ax=ox - x0, ay=oy - y0)
            if name in flags:
                # En el mismo sistema que el ancla: píxeles dentro del recorte.
                e.update(fx=int(round(flags[name][0])) - x0, fy=int(round(flags[name][1])) - y0)
        elif kind == 'mask':
            e['mask'] = {'x': px, 'y': py}
        else:
            e[kind] = {'x': px, 'y': py, 'w': w, 'h': h, 'ax': ox - x0, 'ay': oy - y0}
    keys = ('x', 'y', 'w', 'h', 'ax', 'ay', 'fx', 'fy', 'mask', 'shadow', 'shadowFlip')
    ordered = {n: {k: entries[n][k] for k in keys if k in entries[n]} for n in entries}
    meta = {'version': 1, 'image': image_name, 'width': width, 'height': height, 'resolution': 2, 'frames': ordered}
    return atlas, meta


def write_atlas(out_dir, atlas_id, atlas, meta, palette=False):
    """`palette`: escribe el PNG con una paleta de 256 colores (los atlas de unidades)."""
    if palette:
        write_png_indexed(os.path.join(out_dir, f'{atlas_id}.png'), *quantize(atlas))
    else:
        write_png(os.path.join(out_dir, f'{atlas_id}.png'), atlas)
    lines = [f'    {json.dumps(n)}: {json.dumps(v, separators=(",", ":"))}' for n, v in meta['frames'].items()]
    head = {k: v for k, v in meta.items() if k != 'frames'}
    text = json.dumps(head, indent=2)[:-2] + ',\n  "frames": {\n' + ',\n'.join(lines) + '\n  }\n}\n'
    with open(os.path.join(out_dir, f'{atlas_id}.json'), 'w') as f:
        f.write(text)


def pack_split(frames, atlas_id, group, max_size=2048):
    """Como `pack`, pero si no cabe en un atlas lo reparte en varios (`<id>`, `<id>-2`…).

    `group(nombre)` da la clave que no se parte entre atlas (la dirección de una unidad): los
    grupos se reparten en orden, a partes iguales. Devuelve [(id, rgba, json_dict)].
    """
    keys = []
    for f in frames:
        k = group(f.name)
        if k not in keys:
            keys.append(k)
    for parts in range(1, len(keys) + 1):
        size = -(-len(keys) // parts)
        chunks = [keys[i:i + size] for i in range(0, len(keys), size)]
        try:
            out = []
            for n, chunk in enumerate(chunks):
                part_id = atlas_id if n == 0 else f'{atlas_id}-{n + 1}'
                atlas, meta = pack([f for f in frames if group(f.name) in chunk], f'{part_id}.png', max_size)
                out.append((part_id, atlas, meta))
            return out
        except RuntimeError:
            continue
    raise RuntimeError(f'{atlas_id}: un solo grupo no cabe en {max_size}×{max_size}')


def _read_index(out_dir):
    """El índice que hay, o uno vacío: {'atlases': {id: fila}, 'ground': {id: fila}}."""
    path = os.path.join(out_dir, 'index.json')
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    return {k: {row['id']: row for row in data.get(k, [])} for k in ('atlases', 'ground')}


def _save_index(out_dir, index):
    """Las filas, ordenadas por id. Sin texturas del suelo (una carpeta de prueba), no lleva la lista `ground`."""
    data = {'version': 1, 'atlases': [index['atlases'][k] for k in sorted(index['atlases'])]}
    if index['ground']:
        data['ground'] = [index['ground'][k] for k in sorted(index['ground'])]
    with open(os.path.join(out_dir, 'index.json'), 'w') as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def write_index(out_dir, entries, extra=None, drop=()):
    """`entries`: {id: provenance}. Conserva los atlas que ya estaban y no se regeneraron, y las texturas del suelo.

    `extra`: {id: campos de más de su fila} (el `unitType` de un atlas de unidad, SPEC-UNIT-SPRITES
    §4.6). `drop`: ids que se retiran del índice (partes que un tipo ya no necesita).
    """
    index = _read_index(out_dir)
    rows = index['atlases']
    for atlas_id in drop:
        rows.pop(atlas_id, None)
    for atlas_id, prov in entries.items():
        rows[atlas_id] = {'id': atlas_id, 'json': f'{atlas_id}.json', 'image': f'{atlas_id}.png', **(extra or {}).get(atlas_id, {}),
                          'provenance': prov}
    _save_index(out_dir, index)


def write_ground_index(out_dir, entries, size):
    """Las texturas del suelo (ADR-056). `entries`: {terreno: provenance}. Conserva los atlas y las demás texturas."""
    index = _read_index(out_dir)
    for kind, prov in entries.items():
        tex_id = f'ground-{kind}'
        index['ground'][tex_id] = {'id': tex_id, 'kind': kind, 'image': f'{tex_id}.webp', 'size': size, 'provenance': prov}
    _save_index(out_dir, index)


# ── Hojas de contactos ──

def _rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255


def _over(canvas, x, y, rgb, alpha):
    """Compone (rgb, alpha) sobre el lienzo con su esquina en (x, y)."""
    h, w = alpha.shape
    region = canvas[y:y + h, x:x + w]
    a = alpha[..., None]
    region[:] = region * (1 - a) + rgb * a


def _piece(atlas, rect, size=None):
    w, h = size or (rect['w'], rect['h'])
    return atlas[rect['y']:rect['y'] + h, rect['x']:rect['x'] + w].astype(np.float32) / 255


def _layers(atlas, e, mirror=False, tint=None):
    """Las capas que pinta el cliente para un fotograma, en orden: (dx, dy, rgb, alpha) respecto al ancla."""
    out = []
    sh = e.get('shadowFlip') if mirror else e.get('shadow')
    if mirror and sh is None:
        sh = e.get('shadow')
        if sh is not None:
            p = _piece(atlas, sh)[:, ::-1]
            out.append((-(sh['w'] - sh['ax']), -sh['ay'], np.zeros(3), p[..., 3] * SHADOW_ALPHA))
            sh = None
    if sh is not None:
        p = _piece(atlas, sh)
        out.append((-sh['ax'], -sh['ay'], np.zeros(3), p[..., 3] * SHADOW_ALPHA))
    c = _piece(atlas, e)
    ax = e['ax']
    if mirror:
        c = c[:, ::-1]
        ax = e['w'] - e['ax']
    out.append((-ax, -e['ay'], c[..., :3], c[..., 3]))
    if tint is not None and 'mask' in e:
        m = _piece(atlas, e['mask'], (e['w'], e['h']))
        if mirror:
            m = m[:, ::-1]
        out.append((-ax, -e['ay'], m[..., :3] * _rgb(tint), m[..., 3]))
    return out


def contact_sheet(path, atlas, meta, rows, tint=None, scales=(1, 3), half=True):
    """`rows`: lista de filas; cada celda es (nombre, espejo). Pinta el rombo del tile bajo
    cada ancla y un punto magenta en el ancla (sólo en la ampliación)."""
    frames = meta['frames']
    cells = [[_layers(atlas, frames[n], m, tint) for n, m in row] for row in rows]
    x0 = y0 = 0
    x1 = y1 = 0
    for row in cells:
        for layers in row:
            for dx, dy, _, a in layers:
                x0, y0 = min(x0, dx), min(y0, dy)
                x1, y1 = max(x1, dx + a.shape[1]), max(y1, dy + a.shape[0])
    x0, x1 = min(x0, -66), max(x1, 66)
    y1 = max(y1, 34)
    cw, ch = x1 - x0 + 8, y1 - y0 + 8
    ncols = max(len(r) for r in rows)
    W, H = cw * ncols, ch * len(rows)
    canvas = np.empty((H, W, 3), dtype=np.float32)
    canvas[:] = _rgb(GRASS)
    anchors = []
    for r, row in enumerate(cells):
        for c, layers in enumerate(row):
            ax, ay = c * cw + 4 - x0, r * ch + 4 - y0
            anchors.append((ax, ay))
            # El rombo del tile (128 × 64), apenas marcado.
            for t in range(-64, 64):
                yy = int(round(32 - abs(t) / 2))
                for sy in (ay - yy, ay + yy - 1):
                    if 0 <= sy < H:
                        canvas[sy, ax + t] = canvas[sy, ax + t] * 0.88
            for dx, dy, rgb, a in layers:
                _over(canvas, ax + dx, ay + dy, rgb, a)
    base = os.path.splitext(path)[0]
    img = np.clip(np.rint(canvas * 255), 0, 255).astype(np.uint8)
    full = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    for s in scales:
        big = full.repeat(s, axis=0).repeat(s, axis=1) if s > 1 else full.copy()
        if s > 1:
            for ax, ay in anchors:
                big[ay * s - 1:ay * s + 2, ax * s - 1:ax * s + 2] = (255, 0, 255, 255)
        write_png(f'{base}.x{s}.png', big)
    if half:
        h2, w2 = (H // 2) * 2, (W // 2) * 2
        small = full[:h2, :w2].reshape(h2 // 2, 2, w2 // 2, 2, 4).astype(np.float32).mean(axis=(1, 3))
        write_png(f'{base}.half.png', np.rint(small).astype(np.uint8))
