"""Las texturas del suelo (SPEC-GROUND §4.1, ADR-056 §4): una por terreno, continua y sin costuras.

Todo sale de numpy: ruido periódico (hecho en frecuencias, así que casa consigo mismo por los cuatro lados), un
sombreado leve con la luz de la escena (desde la izquierda) y briznas, piedras y vetas que dan la vuelta en los bordes.
Se piensan en el espacio de la pantalla, ya aplastadas 2:1 como el suelo isométrico. Las semillas son fijas: dos
ejecuciones dan los mismos píxeles antes de codificar. Ninguna imagen de fuera.

Se pintan a 1024 × 1024 y se reducen a la mitad: 512 px de textura son 512 px de escena, 8 tiles de ancho. Las
manchas de varios tiles no van aquí, las pone el cliente (§4.2): una mancha grande en la textura delataría cada
cuánto se repite. Lo lanza `render.py --ground`.
"""
import os

import bpy
import numpy as np

import pack

SOURCE = 'tools/art/ground.py'
PAINTED = 1024  # el lado al que se pinta
SIZE = 512      # el lado del fichero (densidad 1)
QUALITY = 85
# Terreno → semilla. El orden es el de las hojas.
KINDS = {'grass': 32, 'dry': 11, 'forest': 25, 'earth': 18, 'hill': 39, 'mountain': 74, 'sand': 53, 'water': 60}


# ── Las piezas ──

def periodic(lo, hi, seed, squash=2.0):
    """Ruido periódico entre dos longitudes de onda (en píxeles), aplastado en vertical `squash` veces.
    Media 0 y desviación 1."""
    n = PAINTED
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((n, n)))
    ky, kx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing='ij')
    k = np.sqrt(kx ** 2 + (ky / squash) ** 2) + 1e-9
    band = np.exp(-(k * lo) ** 2) * (1 - np.exp(-(k * hi) ** 2)) / k
    a = np.real(np.fft.ifft2(f * band))
    return (a - a.mean()) / (a.std() + 1e-9)


def _spread(n, rng):
    """`n` posiciones repartidas: una por casilla de una rejilla, movida al azar dentro de ella. Al azar puro saldrían
    corros y claros, que se reconocen al repetirse la textura."""
    side = int(np.ceil(np.sqrt(n)))
    cell = PAINTED / side
    gy, gx = np.divmod(rng.permutation(side * side)[:n], side)
    x = ((gx + rng.random(n)) * cell).astype(int) % PAINTED
    y = ((gy + rng.random(n)) * cell).astype(int) % PAINTED
    return x, y


def _strokes(tex, n, length, colors, alpha, seed, lean=0.35):
    """Briznas: trazos cortos hacia arriba."""
    rng = np.random.default_rng(seed)
    x, y = _spread(n, rng)
    ln = rng.integers(length[0], length[1] + 1, n)
    dx = rng.uniform(-lean, lean, n)
    col = np.stack([pack._rgb(c) for c in colors])[rng.integers(0, len(colors), n)]
    for i in range(length[1]):
        on = ln > i
        yy, xx = (y[on] - i) % PAINTED, np.rint(x[on] + dx[on] * i).astype(int) % PAINTED
        k = alpha * (1 - i / (length[1] + 1))
        tex[yy, xx] = tex[yy, xx] * (1 - k) + col[on] * k


def _stones(tex, n, radius, colors, alpha, seed):
    """Piedras y motas: óvalos aplastados, con el lado de la luz más claro."""
    rng = np.random.default_rng(seed)
    col = np.stack([pack._rgb(c) for c in colors])
    for cx, cy in zip(*_spread(n, rng)):
        r = rng.uniform(*radius)
        c = col[rng.integers(0, len(col))]
        ry = max(1.0, r * 0.55)
        ys, xs = np.mgrid[-int(ry) - 1:int(ry) + 2, -int(r) - 1:int(r) + 2]
        k = np.clip(1.2 - (xs / r) ** 2 - (ys / ry) ** 2, 0, 1)[..., None] * alpha
        lit = (1.0 - 0.22 * (xs / r) - 0.18 * (ys / ry))[..., None]
        yy, xx = (cy + ys) % PAINTED, (cx + xs) % PAINTED
        tex[yy, xx] = tex[yy, xx] * (1 - k) + c * lit * k


def _slabs(nx, ny, seed, warp):
    """Lajas: la roca partida en `nx` × `ny` caras planas de contorno irregular, cada una inclinada a su manera.
    Devuelve la luz de cada cara (de -1 a 1, con un degradado leve) y la distancia a la grieta, en píxeles."""
    rng = np.random.default_rng(seed)
    w, h = PAINTED / nx, PAINTED / ny
    ox, oy, tone, lean = rng.uniform(0.1, 0.9, (ny, nx)), rng.uniform(0.1, 0.9, (ny, nx)), rng.uniform(-1, 1, (ny, nx)), rng.uniform(-1, 1, (ny, nx))
    y, x = np.mgrid[0:PAINTED, 0:PAINTED].astype(np.float64)
    x = x + warp * w * periodic(12, 90, seed + 1, squash=1.5)
    y = y + warp * h * periodic(12, 90, seed + 2, squash=1.5)
    cx, cy = np.floor(x / w).astype(int), np.floor(y / h).astype(int)
    first, second = np.full(x.shape, 1e9), np.full(x.shape, 1e9)
    light = np.zeros(x.shape)
    for j in range(-2, 3):
        for i in range(-2, 3):
            gx, gy = cx + i, cy + j
            at = (gy % ny, gx % nx)
            dx, dy = x - (gx + ox[at]) * w, (y - (gy + oy[at]) * h) * w / h
            d = np.hypot(dx, dy)
            near = d < first
            second = np.where(near, first, np.minimum(second, d))
            light = np.where(near, tone[at] * 0.75 + lean[at] * dx / w * 0.6, light)
            first = np.minimum(first, d)
    return light, second - first


def _shade(relief):
    """La luz sobre un relieve: claro el lado que mira a la izquierda y arriba, oscuro el contrario."""
    return (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) * 0.5 + (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) * 0.25


def _base(c0, c1, seed, patches, mid_k, fine_k, shade_k):
    """El fondo de un terreno: dos tonos en manchas suaves, un grano y su sombreado."""
    # Manchas de menos de dos tiles, con los extremos recortados: ninguna destaca sobre las demás.
    big = np.tanh(periodic(90, 260, seed) * 0.8)
    mid, fine = periodic(22, 90, seed + 1), periodic(2.2, 9, seed + 2)
    t = np.clip(0.5 + big * patches, 0, 1)[..., None]
    tex = pack._rgb(c0) * (1 - t) + pack._rgb(c1) * t
    return tex * (1 + mid_k * mid + fine_k * fine + shade_k * _shade(mid * 0.6 + fine * 0.5))[..., None]


# ── Los terrenos ──

def paint(kind):
    """La textura de un terreno, a 1024 × 1024, en sRGB de 0 a 1."""
    s = KINDS[kind]
    if kind == 'grass':
        tex = _base('#6d8648', '#7d8a4c', s, 0.18, 0.030, 0.022, 0.07)
        _strokes(tex, 5200, (4, 10), ['#8a9c5a', '#56703a', '#93a160', '#4f6835'], 0.60, s + 5)
    elif kind == 'dry':
        tex = _base('#8b8a52', '#9a9159', s, 0.22, 0.030, 0.022, 0.07)
        _strokes(tex, 4200, (4, 10), ['#a7a268', '#74733f', '#b1a86c'], 0.60, s + 5)
    elif kind == 'forest':
        tex = _base('#46592f', '#544f30', s, 0.25, 0.04, 0.03, 0.09)
        _stones(tex, 900, (1.5, 4.0), ['#6a5a34', '#5d4a2b', '#39492a', '#73663c'], 0.55, s + 6)
        _strokes(tex, 1800, (3, 8), ['#5f7a3c', '#3a4f28'], 0.50, s + 5)
    elif kind == 'earth':
        tex = _base('#9c8862', '#8c7856', s, 0.25, 0.035, 0.03, 0.10)
        _stones(tex, 700, (1.2, 3.6), ['#b3a37f', '#7c6b4c', '#bcad88', '#6d5e43'], 0.55, s + 6)
    elif kind == 'hill':
        tex = _base('#877e62', '#7a7458', s, 0.25, 0.04, 0.03, 0.11)
        _stones(tex, 1100, (1.5, 5.0), ['#9c967f', '#6a6450', '#a39d86'], 0.55, s + 6)
        _strokes(tex, 1500, (3, 6), ['#8f9558', '#6e7646'], 0.3, s + 5)
    elif kind == 'mountain':
        # Roca: lajas grandes y chicas con su luz, grietas que se abren y se cierran, y piedra suelta en gris frío.
        tex = _base('#72716f', '#65676b', s, 0.25, 0.030, 0.035, 0.10)
        broken = np.clip(0.5 + 0.5 * periodic(40, 160, s + 4), 0, 1)
        for nx, ny, light_k, crack_k, wide in ((13, 23, 0.055, 0.24, 3.0), (37, 67, 0.050, 0.12, 1.8)):
            light, gap = _slabs(nx, ny, s + 10 + nx, 0.13)
            tex *= (1 + light_k * light - crack_k * broken * np.exp(-(gap / wide) ** 2))[..., None]
        _stones(tex, 900, (1.5, 5.0), ['#85878b', '#55565a', '#8f9193', '#5c5d61'], 0.65, s + 6)
        # Un cruce de grietas da una mota negra que se ve cada vez que se repite la textura: se recorta el extremo.
        lum = tex.mean(axis=2)
        tex *= (np.clip(lum / lum.mean(), 0.86, 1.16) * lum.mean() / lum)[..., None]
    elif kind == 'sand':
        tex = _base('#b9a87e', '#ab9a72', s, 0.20, 0.020, 0.025, 0.05)
    elif kind == 'water':
        # Rizos: el mismo ruido muy aplastado, sin crestas blancas (la espuma es de la orilla, y la pinta el cliente).
        tex = _base('#3d6f85', '#356379', s, 0.14, 0.0, 0.012, 0.0)
        tex *= (1 + 0.034 * periodic(6, 60, s + 3, squash=7.0))[..., None]
    else:
        raise ValueError(kind)
    return np.clip(tex, 0, 1)


def texture(kind):
    """La textura definitiva: 512 × 512 × 3, de 8 bits, promediando de dos en dos."""
    a = paint(kind).reshape(SIZE, 2, SIZE, 2, 3).mean(axis=(1, 3))
    return np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)


# ── El fichero ──

def write_webp(path, rgb, quality=QUALITY):
    """Un WebP con pérdida y sin alfa, escrito por Blender sin que su gestión de color toque los tonos."""
    h, w = rgb.shape[:2]
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure, scene.view_settings.gamma = 0.0, 1.0
    scene.render.dither_intensity = 0.0
    fmt = scene.render.image_settings
    fmt.file_format, fmt.color_mode, fmt.quality = 'WEBP', 'RGB', quality
    img = bpy.data.images.new('ground', w, h, alpha=False)
    img.colorspace_settings.name = 'sRGB'
    a = np.dstack([rgb.astype(np.float32) / 255, np.ones((h, w), np.float32)])
    # Una imagen de 8 bits guarda los valores tal cual, en su espacio (sRGB): aquí no se pasa a lineal.
    img.pixels.foreach_set(a[::-1].astype(np.float32).ravel())
    img.save_render(path, scene=scene)
    bpy.data.images.remove(img)


def read(path):
    """Lo que hay en el fichero: alto × ancho × 3, de 8 bits."""
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, -1)[::-1, :, :3]
    bpy.data.images.remove(img)
    return np.rint(a * 255).astype(np.uint8)


def check(kind, rgb, back):
    """Compara lo escrito con lo pintado, y mide la costura: el salto entre bordes
    opuestos frente al que ya hay dentro entre bloques de 16 px, que son los de la compresión."""
    if back.shape != (SIZE, SIZE, 3):
        raise RuntimeError(f'{kind}: el fichero mide {back.shape}')
    a, b = rgb.astype(np.float64), back.astype(np.float64)
    drift = np.abs(a.mean(axis=(0, 1)) - b.mean(axis=(0, 1))).max()
    if drift > 1.5:
        raise RuntimeError(f'{kind}: el color medio se mueve {drift:.1f} niveles al codificar')
    seams = []
    for axis in (0, 1):
        jump = np.abs(b - np.roll(b, 1, axis)).mean(axis=(1 - axis, 2))
        seams.append(jump[0] / np.median(jump[16::16]))
    lum = b.mean(axis=2)
    return {'drift': drift, 'error': np.abs(a - b).mean(), 'seam_y': seams[0], 'seam_x': seams[1], 'contrast': lum.std(),
            'mean': '#' + ''.join(f'{int(round(c)):02x}' for c in b.mean(axis=(0, 1)))}


# ── Las hojas ──

def _save_sheet(path, rgb):
    pack.write_png(path, np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]))


def sheets(folder, done):
    """`done`: {terreno: píxeles leídos del fichero}. Por terreno, la textura repetida 2 × 2 a tamaño real y, a la mitad,
    6 × 4 (para ver si algo delata la repetición); con las ocho hechas, una hoja con todas, en el orden de KINDS."""
    os.makedirs(folder, exist_ok=True)
    for kind, a in done.items():
        _save_sheet(os.path.join(folder, f'ground-{kind}.2x2.png'), np.tile(a, (2, 2, 1)))
        small = a.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).astype(np.float32).mean(axis=(1, 3))
        _save_sheet(os.path.join(folder, f'ground-{kind}.half.png'), np.tile(np.rint(small).astype(np.uint8), (4, 6, 1)))
    if len(done) == len(KINDS):
        row = [done[k] for k in KINDS]
        _save_sheet(os.path.join(folder, 'ground-todas.png'), np.concatenate([np.concatenate(row[:4], 1), np.concatenate(row[4:], 1)], 0))
