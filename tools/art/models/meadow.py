"""Los adornos del prado (SPEC-FOREST-DECOR §4.3): `img.decor.meadow.<v>`.

El orden de `MEADOW` es el contrato de los nombres con el cliente: 0 mata de hierba, 1 matas bajas, 2 hierba seca,
3 amapolas, 4 botón de oro, 5 margaritas, 6 lavanda, 7 lentisco, 8 jara gris, 9 piedra y 10 guijarros. Ninguno pasa de
`TOP`, media unidad. Las piezas, la luz y el render son los de `trees.py`.

Medidas en tiles.
"""
import math

from mathutils import Vector

from models import trees
from models.trees import UP, VIEW

TOP = 0.43

# Material → (oscuro, claro, si es de hojas, opciones de kit.rich).
TONES = {
    **trees.TONES,
    'straw': ('#8c8145', '#cfc07a', True, dict(ao=0.2)),
    'shrub': ('#3b5527', '#879f4e', True, {}),
    'shrubG': ('#54684a', '#a0ae86', True, {}),
    'stem': ('#3f5a24', '#7f9a48', True, dict(ao=0.2)),
    'poppy': ('#b81f10', '#f2452a', True, dict(ao=0.4)),
    'yellow': ('#d49a14', '#ffdc4a', True, dict(ao=0.4)),
    'white': ('#d9d5c8', '#fffdf2', True, dict(ao=0.4)),
    'violet': ('#6b47a0', '#b08ade', True, dict(ao=0.4)),
    'eye': ('#3a2a18', '#4a3520', True, dict(ao=0.4)),
    'stone': ('#7f765f', '#c6bb9c', False, dict(grain=12, grain_amt=0.3, ao=0.12)),
}


def _on_disc(rnd, r):
    a, k = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random()) * r
    return math.cos(a) * k, math.sin(a) * k


def _shrub(mat, seed_lobes, h, size=0.04):
    def make(P):
        rnd = P.rnd
        lobes = [((0, 0, h * 0.5), h * 0.5, 0.95)]
        for k in range(seed_lobes):
            a = k * 2 * math.pi / seed_lobes + rnd.uniform(-0.3, 0.3)
            d = h * rnd.uniform(0.45, 0.62)
            lobes.append(((math.cos(a) * d, math.sin(a) * d, h * rnd.uniform(0.24, 0.36)), h * rnd.uniform(0.26, 0.36), 0.9))
        P.crown(mat, lobes, size, tone=0.5)
    return make


def _tufts(mat, h, n, spots, spread=0.15):
    def make(P):
        rnd = P.rnd
        for k in range(spots):
            x, y = (0, 0) if k == 0 else _on_disc(rnd, spread)
            P.tuft(mat, (x, y, 0), h * (1 if k == 0 else rnd.uniform(0.6, 0.85)), n, 0.045)
    return make


def _flowers(flower, eye, h, heads, size):
    """Un corro de flores sobre su hierba: cabezas de cinco pétalos, vueltas al sol y a la cámara, y separadas entre sí
    para que a zoom 1 se cuenten."""
    def make(P):
        rnd = P.rnd
        _tufts('stem', h * 0.9, 16, 7, 0.17)(P)
        spots, tries = [], 0
        while len(spots) < heads and tries < 2000:
            tries += 1
            x, y = _on_disc(rnd, 0.2)
            if all(math.hypot(x - a, y - b) > size * 1.15 for a, b in spots):
                spots.append((x, y))
        up = (UP - VIEW * 0.9).normalized()
        side = up.cross(Vector((1, -1, 0))).normalized()
        for x, y in spots:
            z = h * rnd.uniform(0.85, 1.35)
            c = Vector((x, y, z))
            P.limb('bark', [(x, y, 0), (x + 0.005, y, z)], 0.004, 0.004, 4, 0.2)
            tone, turn = rnd.uniform(0.35, 0.85), rnd.uniform(0, 6.28)
            for j in range(5):
                a = turn + j * 2 * math.pi / 5
                d = side.cross(up) * math.cos(a) + side * math.sin(a)
                P.leaf(flower, c + d * size * 0.24, up, d, size * 0.56, size * 0.5, tone + rnd.uniform(-0.2, 0.2))
            if eye:
                P.leaf(eye, c + up * 0.012, up, side, size * 0.36, size * 0.42, 0.7)
    return make


def _lavender(P):
    """Una mata de lavanda: espigas violetas sobre hojas grises."""
    rnd = P.rnd
    P.tuft('shrubG', (0, 0, 0), 0.18, 50, 0.1, lean=0.7)
    for _ in range(30):
        a, k = rnd.uniform(0, 6.28), rnd.random() ** 0.6
        out = Vector((math.cos(a), math.sin(a), 0))
        along = (UP + out * k * 0.8).normalized()
        P.leaf('violet', out * 0.08 * k + along * rnd.uniform(0.2, 0.28), (UP + out).normalized(), along, 0.1, 0.042, rnd.uniform(0.2, 0.95))


def _stone(P):
    rnd = P.rnd
    big = 0.15
    P.rock('stone', (0, 0, 0.02), (big, big * 0.8, big * 0.75), 18)
    for k in range(2):
        a, d, s = 2.2 + k * 1.7, big * rnd.uniform(1.15, 1.6), big * rnd.uniform(0.28, 0.5)
        P.rock('stone', (math.cos(a) * d, math.sin(a) * d, 0), (s, s * 0.85, s * 0.8), 12)
    for a in (3.4, 4.9):
        P.tuft('grass', (math.cos(a) * big * 1.05, math.sin(a) * big * 1.05, 0), 0.11, 14, 0.03)


def _pebbles(P):
    """Un puñado de guijarros: siete cantos rodados de distinto tamaño, sueltos, con una brizna entre ellos."""
    rnd = P.rnd
    for x, y, s in ((0.0, 0.03, 0.085), (0.13, -0.04, 0.062), (-0.12, 0.05, 0.06), (-0.05, -0.12, 0.068), (0.08, 0.15, 0.05), (-0.17, -0.07, 0.042), (0.09, -0.15, 0.04)):
        P.rock('stone', (x, y, 0), (s * rnd.uniform(1.0, 1.2), s * rnd.uniform(0.8, 1.0), s * 0.75), 26, tone=rnd.uniform(0.35, 0.75))
    P.tuft('grass', (-0.08, -0.03, 0), 0.1, 12, 0.025)


# Nombre → (modelo, semilla, rótulo).
MEADOW = {
    'mata': (_tufts('grass', 0.24, 48, 2), 21, 'Mata'),
    'matas': (_tufts('grass', 0.17, 30, 5), 22, 'Matas bajas'),
    'pajiza': (_tufts('straw', 0.28, 46, 2), 23, 'Hierba seca'),
    'amapolas': (_flowers('poppy', 'eye', 0.12, 9, 0.088), 24, 'Amapolas'),
    'amarillas': (_flowers('yellow', None, 0.12, 11, 0.072), 25, 'Botón de oro'),
    'margaritas': (_flowers('white', 'yellow', 0.12, 10, 0.082), 26, 'Margaritas'),
    'lavanda': (_lavender, 27, 'Lavanda'),
    'arbusto': (_shrub('shrub', 5, 0.36), 28, 'Lentisco'),
    'arbustoGris': (_shrub('shrubG', 4, 0.27), 29, 'Jara gris'),
    'piedra': (_stone, 30, 'Piedra'),
    'guijarros': (_pebbles, 31, 'Guijarros'),
}


def sprite(name):
    """Los pases de un adorno: (color, sombra, origen, alto del modelo en tiles)."""
    fn, seed, _ = MEADOW[name]
    color, shadow, origin, top = trees.render(fn, seed, 0.5, TONES)
    if top > TOP:
        raise RuntimeError(f'{name}: mide {top:.2f} tiles y no puede pasar de {TOP}')
    return color, shadow, origin, top


def generate():
    """Sus fotogramas del atlas `decor` y las filas de la hoja de contactos."""
    frames = trees.frames('meadow', [lambda n=n: sprite(n) for n in MEADOW])
    names = [(f.name, False) for f in frames]
    return frames, [names[:6], names[6:]]
