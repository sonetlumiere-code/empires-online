"""Las casas distintas (SPEC-BUILDING-VARIANTS §4.1): la de corredor, la de la parra y la del palomar.

Tres casas de 2 × 2 para el mismo hueco que la de siempre (`town.py`), de la arquitectura popular (la casa de corredor,
la casa baja con parra y horno, la casa con palomar y corral) y con sus mismos materiales: valen para las cuatro
civilizaciones. Cada una trae sus estados entera (`ok`), dañada (`worn`) y en ruinas (`ruin`); en obras se ve la de
siempre (RN-LOOK-036). El daño quita siempre un trozo del volumen, no sólo pone manchas.

Todas llevan un mástil desnudo del que el cliente cuelga la enseña (`flag_at`). Ejes, como en `town.py`: -X es la cara
a la luz (abajo a la izquierda) y -Y la de sombra (abajo a la derecha).
"""
import math

from mathutils import Matrix, Vector

from models import kit, town
from models.kit import UP
from models.kit_extra import LEFT, RIGHT, Kit2, begin, project, render

SOURCE = 'tools/art/models/houses.py'
STATES = ('ok', 'worn', 'ruin')
EDGE = 0.985  # hasta dónde llegan los escombros: el hueco mide 1 a cada lado


class House(Kit2):
    """El kit, con los escombros sujetos al hueco y un tejado a medio caer."""

    def rubble(self, *a, **kw):
        old, self.warp = self.warp, lambda v: Vector((min(EDGE, max(-EDGE, v.x)), min(EDGE, max(-EDGE, v.y)), v.z))
        super().rubble(*a, **kw)
        self.warp = old

    def heap_at(self, x, y, z, r, n, mats, high):
        """Escombros sobre un piso alto."""
        old, self.pre = self.pre, Matrix.Translation((0, 0, z))
        self.rubble(x, y, r, n, mats, high)
        self.pre = old

    def pole(self, p, h, mat='timber', lean=(0.0, 0.0)):
        """El mástil de la enseña; con `lean`, vencido."""
        p = Vector(p)
        tip = p + Vector((lean[0], lean[1], h))
        self.bar(mat, p, tip, 0.018)
        self.blob('gold', 0.03, tip + UP * 0.012)
        self.flag_at = tuple(tip + UP * 0.03)

    def half_roof(self, c, span, length, z, rise, axis, cut, rafters, **kw):
        """Un tejado a dos aguas al que le falta su extremo de delante, `cut` tiles: la armadura quemada queda al aire.
        `rafters`: por cada par, (a cuánto del corte, cuánto queda del lado de la luz, cuánto del otro)."""
        k = 0 if axis == 'X' else 1
        front = c[k] - length / 2
        edge = front + cut
        mid = list(c)
        mid[k] = (edge + front + length) / 2
        self.gable_roof(mid, span, length - cut, z, rise, axis, over=0.07, sag=0.09, **kw)

        def at(a, q, h):
            return Vector((a, c[1] + q, h)) if axis == 'X' else Vector((c[0] + q, a, h))
        # El tímpano del corte, negro: es el hueco de la casa.
        self.gable(self.face(at(edge + 0.04, 0, 0), LEFT if axis == 'X' else RIGHT), span, z, rise * 0.96, mat='dark')
        for d, near, far in rafters:
            for s, q in ((-1, near), (1, far)):
                if q:
                    foot = at(edge - d, s * (span / 2 + 0.05), z - 0.07)
                    self.beam('char', foot, foot.lerp(at(edge - d, 0, z + rise), q), 0.048, tint=self.rnd.uniform(0.2, 1))
        self.beam('char', at(edge + 0.1, 0, z + rise - 0.03), at(edge - cut * 0.55, 0.02, z + rise - 0.12), 0.055)


def _drape(K, F, u, z, w, h, y=0.03):
    """Un paño del dueño doblado sobre una baranda."""
    K.add('cloth', [(u - w / 2, y, z), (u + w / 2, y, z), (u + w / 2, y + 0.01, z - h), (u, y + 0.01, z - h * 1.12), (u - w / 2, y + 0.01, z - h)], [(0, 1, 2, 3, 4)], F, tint=0.5)


# ── La casa de corredor ──

X0, X1, Y0, Y1, G = -0.3, 0.8, -0.5, 0.74, 0.3  # el cuerpo, y lo que vuela el corredor
ZS, ZW, RISE = 0.7, 1.34, 0.56


def _corredor(state):
    """Dos plantas, con el hastial a la luz y un corredor de madera volado en todo su ancho, sobre soportal."""
    K = House(841)
    if state == 'ruin':
        return _corredor_ruin(K)
    worn = state == 'worn'
    x0, x1, y0, y1, g, zs, zw, rise = X0, X1, Y0, Y1, G, ZS, ZW, RISE
    cy, wl, wr = (y0 + y1) / 2, y1 - y0, x1 - x0
    xc = 0.12  # hasta dónde se vino abajo la planta alta
    if worn:
        kit.SOOT += [(xc, 0.1, zw + 0.1, 0.36), (0.1, y0, zw - 0.2, 0.26), (x0, 0.5, zs + 0.3, 0.2)]
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(xc if worn else x0, x1, y0, y1, zs, zw, 'plaster')
    FL, FR = K.face((x0, cy, 0), LEFT), K.face(((x0 + x1) / 2, y0, 0), RIGHT)
    K.masonry(FL, wl, 0, zs, [(-0.24, 0.24, 0, 0.62)])
    K.masonry(FR, wr, 0, zs)
    K.quoins(x0, y0, 0, zs)
    K.door(FL, 0, 0.32, 0.56)
    K.window(FR, 0.12, 0.42, 0.14, 0.2, shutters=False)
    G_ = K.face((x0 - g, cy, 0), LEFT)
    if worn:
        _corredor_worn(K, G_, FR, xc, cy, wl)
        return K
    K.timbering(FR, wr, zs, zw, 5)
    for u in (0.27, -0.27):
        K.window(FR, u, 1.04, 0.17, 0.25)
    K.timbering(FL, wl, zs, zw, 5, [(-0.2, 0.2, 0, 9)], rise=rise, brace=False)
    K.gable(FL, wl, zw, rise)
    K.box('dark', (0.28, 0.05, 0.48), (0, 0.0, zs + 0.27), M=FL)
    K.box('plank', (0.13, 0.03, 0.46), (0.2, 0.04, zs + 0.27), M=FL)
    # El corredor: pies derechos sobre basas, piso de tablas, baranda y dintel.
    posts = 4
    for i in range(posts):
        u = -wl / 2 + 0.04 + (wl - 0.08) * i / (posts - 1)
        K.box('pale', (0.12, 0.12, 0.1), (u, -0.03, 0.05), M=G_)
        K.box('timber', (0.062, 0.062, zw - 0.1), (u, -0.03, 0.1 + (zw - 0.1) / 2), M=G_)
        for s in (-1, 1):
            if abs(u + s * 0.13) < wl / 2:
                K.beam('timber', G_ @ Vector((u, -0.03, zw - 0.16)), G_ @ Vector((u + s * 0.13, -0.03, zw - 0.02)), 0.036)
    K.box('timber', (wl, 0.07, 0.07), (0, -0.03, zs), M=G_)
    K.box('timber', (wl, 0.07, 0.07), (0, -0.03, zw), M=G_)
    for i in range(12):
        K.box('plank', (wl / 12 - 0.008, g, 0.035), (-wl / 2 + (i + 0.5) * wl / 12, -g / 2, zs + 0.04), M=G_)
    K.box('timber', (wl, 0.05, 0.036), (0, -0.02, zs + 0.29), M=G_)
    for i in range(15):
        K.box('plank', (0.028, 0.028, 0.24), (-wl / 2 + 0.05 + (wl - 0.1) * i / 14, -0.02, zs + 0.16), M=G_)
    K.gable_roof(((x0 - g + x1) / 2, cy), wl, wr + g, zw, rise, 'X', sag=0.03, over=0.1)
    K.pole((x0 - g + 0.02, cy, zw + rise), 0.4)
    _drape(K, G_, 0.27, zs + 0.31, 0.3, 0.3)
    _drape(K, G_, -0.32, zs + 0.31, 0.2, 0.24)
    K.chimney(0.52, 0.42, zw * 0.9, zw + rise + 0.06)
    K.barrel(x0 - 0.13, 0.62)
    K.barrel(x0 - 0.13, 0.38, 0.9)
    K.sack(x0 - 0.12, -0.36)
    K.woodpile(FR, -0.3, 0.42, 4, 0.2)
    K.crate(-0.78, 0.5, 0.2, 0.2, load='yellow')
    K.amphora(-0.74, -0.52)
    K.amphora(-0.6, -0.66, 0.85)
    K.cart(0.0, -0.74, 0.0, None)
    return K


def _corredor_worn(K, G_, FR, xc, cy, wl):
    """La mitad de delante de la planta alta, caída con su corredor: quedan dos pies derechos y un trozo de baranda."""
    x0, x1, y0, zs, zw = X0, X1, Y0, ZS, ZW
    # Lo que sigue en pie de la planta alta, por su cara de sombra, y sus muñones quemados por delante.
    R = K.face(((xc + x1) / 2, y0, 0), RIGHT)
    K.timbering(R, x1 - xc, zs, zw, 4)
    K.window(R, 0.04, 1.04, 0.17, 0.25, shutters=False)
    K.block(xc - 0.01, xc + 0.02, y0, Y1, zs, zw, 'dark')
    K.block(x0, xc, y0, Y1, zs, zs + 0.03, 'ash')
    K.block(x0, x0 + 0.06, 0.4, Y1, zs, zs + 0.52, 'plaster')
    K.block(x0, x0 + 0.06, 0.16, 0.4, zs, zs + 0.27, 'plaster')
    K.block(x0, xc, y0, y0 + 0.06, zs, zs + 0.16, 'plaster')
    for x, y, h in ((x0, y0, 0.44), (-0.06, y0, 0.22), (x0, -0.16, 0.3), (x0, 0.16, 0.5), (x0, 0.46, 0.62), (x0, Y1 - 0.03, 0.64)):
        K.beam('char', (x, y, zs), (x + K.rnd.uniform(-0.03, 0.03), y, zs + h), 0.055, tint=K.rnd.uniform(0.2, 1))
    K.heap_at(-0.08, 0.05, zs, 0.3, 50, ('tile', 'tile', 'char', 'plaster', 'plank'), 0.2)
    K.wear, K.tone = 0.6, 0.5
    K.half_roof(((x0 - G + x1) / 2, cy), wl, x1 - x0 + G, zw, RISE, 'X', xc - x0 + G, ((0.1, 0.9, 0.6), (0.26, 0.4, 0.3)), holes=[(0.35, 0.4, 0.3, 0.24)])
    K.pole((0.5, cy, zw + RISE - 0.05), 0.4)
    # La chimenea, partida.
    K.block(0.42, 0.62, 0.32, 0.52, zw * 0.9, zw + RISE * 0.7)
    for o, n in (((0.42, 0.42, 0), LEFT), ((0.52, 0.32, 0), RIGHT)):
        K.masonry(K.face(o, n), 0.2, zw * 0.9, zw + RISE * 0.86, size=0.8, top=lambda u: zw + RISE * 0.78 + u * 0.5)
    # El corredor: en pie, la punta del fondo; lo demás, vencido hasta el suelo.
    for u, h, lean in ((wl / 2 - 0.04, zw - 0.05, 0.0), (0.19, zw - 0.3, 0.03), (-0.2, 0.42, 0.06), (-wl / 2 + 0.04, 0.3, -0.05)):
        K.box('pale', (0.12, 0.12, 0.1), (u, -0.03, 0.05), M=G_)
        K.beam('timber' if h > 0.5 else 'char', G_ @ Vector((u, -0.03, 0.08)), G_ @ Vector((u + lean, -0.03, h)), 0.062)
    K.beam('timber', G_ @ Vector((0.15, -0.03, zs)), G_ @ Vector((wl / 2, -0.03, zs)), 0.07)
    for i in range(4):
        K.box('plank', (0.098, G, 0.035), (0.21 + i * 0.106, -G / 2, zs + 0.04), M=G_)
    K.beam('timber', G_ @ Vector((0.17, -0.02, zs + 0.27)), G_ @ Vector((wl / 2, -0.02, zs + 0.29)), 0.04)
    for i in range(5):
        K.box('plank', (0.028, 0.028, 0.24), (0.22 + 0.09 * i, -0.02, zs + 0.16), M=G_)
    K.beam('timber', G_ @ Vector((0.16, -0.05, zs)), G_ @ Vector((-0.36, 0.04, 0.06)), 0.06)
    for i in range(5):
        a = 0.04 - i * 0.1
        K.box('plank', (0.085, G * 0.8, 0.03), (a, -G * 0.42, zs - 0.13 - i * 0.12), -0.86, M=G_, axis='Y')
    _drape(K, G_, 0.42, zs + 0.31, 0.24, 0.26)
    K.crack(FR, 0.02, 0.02, zs * 0.98, 0.034)
    K.rubble(0.05, y0 - 0.2, 0.22, 44, ('stone', 'tile', 'tile', 'plaster', 'char'), 0.12)
    K.rubble(-0.66, -0.4, 0.24, 40, ('tile', 'tile', 'plank', 'stone'), 0.08)
    K.beam('char', (-0.82, -0.2, 0.03), (-0.5, -0.5, 0.34), 0.05)
    K.barrel(x0 - 0.13, 0.6)
    K.tipped(-0.72, 0.2, 2.4, lambda: K.barrel(0, 0))
    K.rag((-0.76, 0.52), 0.5, (0.04, 0.03))


def _corredor_ruin(K):
    """Quedan los muros de piedra del rincón del fondo, con el hueco de su ventana alta, y los pies derechos quemados."""
    x0, x1, y0, y1 = X0, X1, Y0, Y1
    kit.SOOT += [(0.3, 0.3, 0.1, 0.5), (x1, 0.2, 0.9, 0.3), (0.2, y1, 0.8, 0.3)]
    K.block(x0, x1, y0, y1, 0, 0.02, 'ash')
    prof = town._profile(K.rnd, 1.0, l=[0.3, 0.44, 0.7, 0.62, 1.0, 1.3], r=[0.42, 0.66, 0.6, 0.98, 1.3], L=[0.5, 0.42, 0.0, 0.0, 0.34, 0.6, 0.66], R=[0.5, 0.24, 0.14, 0.3, 0.36])
    K.shell(x0, x1, y0, y1, prof, 0.1)
    K.quoins(x0, y0, 0, 0.46)
    # El entramado de la planta alta que aguanta en el rincón.
    for x, y, z, h in ((x1 - 0.06, y1 - 0.06, 1.2, 1.58), (0.42, y1 - 0.06, 0.6, 1.4), (x1 - 0.06, 0.36, 0.6, 1.34)):
        K.beam('char', (x, y, z), (x, y, h), 0.06, tint=0.8)
    K.beam('char', (x1 - 0.06, y1 + 0.02, 1.38), (0.3, y1 - 0.06, 1.3), 0.06)
    K.beam('char', (x1 - 0.06, y1 + 0.02, 1.36), (x1 - 0.06, 0.26, 1.26), 0.06)
    # Las viguetas del piso, caídas de un lado.
    for i, y in enumerate((0.5, 0.26, 0.02, -0.22)):
        K.beam('char', (x1 - 0.08, y, 0.62 - 0.05 * i), (0.04 + 0.05 * i, y - 0.1, 0.05), 0.05, tint=K.rnd.uniform(0.2, 1))
    # Lo que fue el corredor: sus basas y sus pies derechos.
    for i, (h, dx, dy) in enumerate(((0.36, 0.03, 0.04), (0.7, -0.03, 0.05), (0.2, 0.0, 0.0), (0.92, 0.05, -0.03))):
        y = y0 + 0.04 + (y1 - y0 - 0.08) * i / 3
        K.box('pale', (0.12, 0.12, 0.1), (x0 - G + 0.03, y, 0.05))
        K.beam('char', (x0 - G + 0.03, y, 0.1), (x0 - G + 0.03 + dx, y + dy, h), 0.062, tint=0.7)
    K.beam('char', (x0 - G + 0.08, y1 - 0.06, 0.84), (x0 - G + 0.02, 0.3, 0.1), 0.055)
    K.wear, K.tone = 1.0, 0.45
    K.slope((-0.08, -0.12, 0.07), (0.3, 1, 0), (0.34, -0.12, 0.2), 0.5, 0.34, 'tile')
    mats = ('stone', 'stone', 'tile', 'tile', 'char', 'mortar')
    K.rubble(0.3, 0.16, 0.38, 70, mats, 0.24)
    K.rubble(-0.44, 0.1, 0.22, 34, ('tile', 'tile', 'plank', 'char', 'stone'), 0.1)
    K.rubble(0.2, -0.72, 0.22, 34, mats, 0.09)
    K.rubble(-0.62, -0.6, 0.2, 16, mats, 0.03)
    K.pole((0.24, 0.1, 0), 1.3, 'char', (0.05, -0.03))
    K.tipped(-0.78, -0.1, 0.6, lambda: K.barrel(0, 0))
    K.rag((-0.3, -0.62), 0.55, (-0.1, 0.05))

    return K


# ── La casa de la parra ──

def _parra(state):
    """Baja y larga: una planta con el faldón entero a la luz, emparrado delante, cobertizo y horno de pan."""
    K, worn = House(853), state == 'worn'
    if state == 'ruin':
        return _parra_ruin(K)
    K.wear, K.tone = (0.6 if worn else 0.0), 0.5
    x0, x1, y0, y1 = 0.16, 0.8, -0.72, 0.84
    zs, zw, rise = 0.3, 0.64, 0.44
    cx, cy, wl, wr = (x0 + x1) / 2, (y0 + y1) / 2, y1 - y0, x1 - x0
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(x0, x1, y0, y1, zs, zw, 'plaster')
    FL, FR = K.face((x0, cy, 0), LEFT), K.face((cx, y0, 0), RIGHT)
    ud = 0.3 - cy
    hole = (ud - 0.22, ud + 0.22, 0, 0.62)
    K.masonry(FL, wl, 0, zs, [hole])
    K.masonry(FR, wr, 0, zs)
    K.quoins(x0, y0, 0, zs)
    K.door(FL, ud, 0.28, 0.5)
    K.timbering(FL, wl, zs, zw, 8, [hole], brace=False)
    K.window(FL, 0.68 - cy, 0.46, 0.13, 0.17)
    K.timbering(FR, wr, zs, zw, 4, rise=0.0 if worn else rise)
    K.window(FR, 0, 0.47, 0.15, 0.2, shutters=not worn)
    if worn:
        # Media casa sin cubierta: el fuego entró por el hastial.
        cut = 0.74
        K.block(x0 - 0.01, x1 + 0.01, y0 - 0.01, y0 + cut + 0.06, zw - 0.02, zw + 0.014, 'ash')
        K.heap_at(cx, y0 + 0.34, zw, 0.28, 46, ('tile', 'tile', 'char', 'char', 'plaster'), 0.16)
        K.half_roof((cx, cy), wr, wl, zw, rise, 'Y', cut, ((0.14, 1.0, 0.8), (0.32, 0.5, 0.9), (0.5, 0.8, 0.3), (0.72, 0.35, 0.6)), holes=[(-0.1, 0.55, 0.2, 0.26)])
        K.pole((cx, 0.62, zw + rise - 0.04), 0.4)
    else:
        K.gable(FR, wr, zw, rise)
        K.gable_roof((cx, cy), wr, wl, zw, rise, 'Y', sag=0.05, over=0.1)
        K.pole((cx, y0 + 0.02, zw + rise), 0.4)
    # El cobertizo de los aperos, de tablilla, con su heno; dañada, con el poste de delante roto y la cubierta en el suelo.
    K.beam('timber', (-0.26, -0.14, 0), (-0.26, -0.14, 0.42), 0.055)
    if worn:
        K.beam('char', (-0.26, -0.64, 0), (-0.2, -0.6, 0.2), 0.055)
        K.slope((-0.3, -0.42, 0.1), (0.2, 1, 0), (0.48, -0.04, 0.24), 0.6, 0.56, 'shingle', [(0.1, 0.45, 0.4, 0.4)])
    else:
        K.beam('timber', (-0.26, -0.64, 0), (-0.26, -0.64, 0.42), 0.055)
        K.beam('timber', (-0.26, -0.68, 0.42), (-0.26, -0.1, 0.42), 0.055)
        K.slope((-0.34, -0.39, 0.4), (0, 1, 0), (0.5, 0, 0.2), 0.68, 0.68, 'shingle')
        for _ in range(60):
            K.box('thatch', (0.18, 0.03, 0.03), (K.rnd.uniform(-0.12, 0.1), K.rnd.uniform(-0.56, -0.2), K.rnd.uniform(0.03, 0.26)), K.rnd.uniform(-1.2, 1.2))
    # El emparrado: pies, varas y la parra encima.
    X, Y0, Y1, zp = -0.52, 0.04, 0.8, 0.62
    for y in (Y0, (Y0 + Y1) / 2, Y1):
        K.beam('timber', (X, y, 0), (X, y, zp), 0.05)
    K.beam('timber', (X, Y0 - 0.07, zp), (X, Y1 + 0.06, zp), 0.045)
    for i in range(7):
        y = Y0 + (Y1 - Y0) * i / 6
        if not (worn and i in (1, 2)):
            K.beam('plank', (X - 0.08, y, zp + 0.03), (x0, y, zp + 0.03), 0.03)
    K.bar('timber', (X + 0.05, Y0 - 0.02, 0), (X + 0.02, Y0 + 0.06, zp), 0.024)
    for _ in range(46 if worn else 130):
        x, y = K.rnd.uniform(X - 0.1, x0 - 0.06), K.rnd.uniform(Y0 - 0.06, Y1 + 0.05)
        K.blob('green', K.rnd.uniform(0.04, 0.075), (x, y, zp + K.rnd.uniform(0.05, 0.12)), 0.6, tint=K.rnd.uniform(0, 0.55))
    for i in range(6):
        y = Y0 + 0.08 + 0.13 * i
        K.blob('uva', 0.028, (X - 0.03, y, zp - 0.03), 1.3)
    # La mesa, a la sombra.
    if not worn:
        K.box('plank', (0.2, 0.4, 0.03), (-0.26, 0.42, 0.22))
        for y in (0.28, 0.56):
            K.box('timber', (0.05, 0.05, 0.21), (-0.26, y, 0.1))
        K.amphora(-0.28, 0.44, 0.5, 0.235)
    _oven(K)
    # La colada tendida, del color del dueño.
    a, b = Vector((-0.86, 0.06, 0.52)), Vector((-0.8, -0.52, 0.52))
    for p in (a, b):
        K.beam('timber', (p.x, p.y, 0), p, 0.034)
    K.beam('cream', a, b, 0.012)
    for t0, t1, h in ((0.08, 0.36, 0.26), (0.42, 0.62, 0.2), (0.68, 0.94, 0.28)):
        if worn and t0 > 0.4:
            continue
        p, q = a.lerp(b, t0), a.lerp(b, t1)
        K.add('cloth', [p, q, q - UP * h, p - UP * h * 0.96], [(0, 1, 2, 3)], tint=0.5)
    if worn:
        kit.SOOT += [(cx, y0 + 0.3, zw + 0.06, 0.34), (cx, y0, zw - 0.04, 0.2), (x0, -0.1, 0.5, 0.2)]
        K.crack(FR, -0.14, 0.02, 0.62, 0.03)
        K.rubble(0.42, y0 - 0.14, 0.2, 34, ('stone', 'tile', 'tile', 'char'), 0.1)
        K.rubble(-0.1, 0.06, 0.22, 34, ('tile', 'tile', 'char', 'plank'), 0.07)
        K.block(0.47, 0.65, 0.35, 0.53, zw * 0.9, zw + rise * 0.8)
        for o, n in (((0.47, 0.44, 0), LEFT), ((0.56, 0.35, 0), RIGHT)):
            K.masonry(K.face(o, n), 0.18, zw * 0.9, zw + rise + 0.06, size=0.8, top=lambda u: zw + rise * 0.94 + u * 0.5)
        K.tipped(-0.34, 0.3, 1.0, lambda: K.amphora(0, 0, 0.7), 0.06)
        return K
    K.chimney(0.56, 0.44, zw * 0.9, zw + rise + 0.18, 0.2)
    K.woodpile(FR, 0, 0.44, 3, 0.18)
    K.sack(0.05, 0.89, 0.85)
    return K


def _parra_ruin(K):
    """Muros bajos, el hastial de sombra a medio caer, el horno entero y los pies de la parra seca."""
    x0, x1, y0, y1 = 0.16, 0.8, -0.72, 0.84
    kit.SOOT += [(0.5, 0.0, 0.1, 0.5), (x1, 0.4, 0.5, 0.26), (x1, -0.4, 0.5, 0.26)]
    K.block(x0, x1, y0, y1, 0, 0.02, 'ash')
    prof = town._profile(K.rnd, 1.0, l=[0.62, 0.4, 0.3, 0.5, 0.62, 0.95], r=[0.5, 0.7, 0.95], L=[0.36, 0.3, 0.12, 0.3, 0.0, 0.0, 0.3, 0.5], R=[0.36, 0.44, 0.62])
    K.shell(x0, x1, y0, y1, prof, 0.09)
    K.quoins(x0, y0, 0, 0.34)
    K.chimney(0.6, 0.62, 0, 1.12, 0.22)
    for a, b in (((0.2, -0.5, 0.36), (0.72, -0.2, 0.06)), ((0.74, 0.1, 0.44), (0.22, 0.3, 0.06)), ((0.7, -0.66, 0.6), (0.3, -0.1, 0.1)), ((0.1, 0.5, 0.5), (0.56, 0.3, 0.05))):
        K.beam('char', a, b, 0.055, tint=K.rnd.uniform(0.2, 1))
    # El horno de pan, que aguantó, con la cúpula rajada.
    _oven(K)
    K.box('dark', (0.02, 0.012, 0.2), (0.1, 0.012, 0.24), 0.3, M=K.face((-0.42, -0.9, 0), RIGHT), axis='Y')
    # Del emparrado, los pies y unas varas; la cepa, seca.
    X, zp = -0.52, 0.62
    for y, h, d in ((0.04, 0.5, 0.05), (0.42, 0.26, -0.04), (0.8, 0.62, 0.0)):
        K.beam('char', (X, y, 0), (X + d, y - d, h), 0.05, tint=0.6)
    K.beam('char', (X, 0.82, zp), (X + 0.04, 0.3, 0.05), 0.04)
    K.beam('plank', (X - 0.06, 0.74, zp + 0.02), (0.0, 0.62, 0.06), 0.03)
    K.beam('plank', (X - 0.2, 0.16, 0.03), (0.0, 0.2, 0.05), 0.03)
    p = Vector((X + 0.1, 0.18, 0))
    for d in ((0.03, 0.05, 0.26), (0.1, -0.04, 0.42), (-0.08, 0.1, 0.4)):
        K.bar('timber', p, p + Vector(d), 0.026, r2=0.01)
    # El cobertizo, en el suelo.
    K.beam('char', (-0.26, -0.14, 0), (-0.3, -0.2, 0.36), 0.05)
    K.wear, K.tone = 1.0, 0.3
    K.slope((-0.3, -0.36, 0.05), (0.15, 1, 0), (0.42, -0.06, 0.1), 0.5, 0.4, 'shingle')
    K.tone = 0.45
    K.slope((0.3, 0.14, 0.08), (0.2, 1, 0), (0.3, 0.05, 0.2), 0.46, 0.34, 'tile')
    mats = ('stone', 'stone', 'tile', 'tile', 'char', 'mortar')
    K.rubble(0.48, 0.0, 0.3, 60, mats, 0.2)
    K.rubble(0.0, 0.3, 0.26, 34, ('tile', 'tile', 'char', 'stone'), 0.07)
    K.rubble(0.4, -0.84, 0.18, 26, mats, 0.08)
    K.rubble(-0.72, 0.1, 0.2, 10, mats, 0.02)
    K.pole((0.44, -0.24, 0), 1.24, 'char', (0.05, -0.03))
    K.rag((-0.72, -0.24), 0.5, (0.06, -0.08))
    return K


def _oven(K):
    """El horno de pan: cúpula de barro sobre su poyo, con la boca a la luz."""
    ox, oy = -0.42, -0.72
    K.lathe('stone', [(0.23, 0), (0.22, 0.12)], (ox, oy, 0), 12)
    K.lathe('plaster', [(0.2, 0.12), (0.2, 0.18), (0.17, 0.27), (0.1, 0.34), (0.02, 0.365)], (ox, oy, 0), 16)
    O = K.face((ox - 0.19, oy, 0), LEFT)
    K.box('pale', (0.18, 0.04, 0.15), (0, 0, 0.19), M=O)
    K.box('dark', (0.11, 0.05, 0.1), (0, 0.005, 0.175), M=O)


# ── La casa del palomar ──

def _palomar(state):
    """La casa con palomar: una nave baja al fondo, la torrecilla encalada con sus nidos y un corral con olivo."""
    K, worn = House(867), state == 'worn'
    if state == 'ruin':
        return _palomar_ruin(K)
    K.wear, K.tone = (0.6 if worn else 0.0), 0.5
    a0, a1, b0, b1 = -0.34, 0.86, 0.24, 0.84
    zs, zw, rise = 0.44, 0.86, 0.42
    K.block(a0, a1, b0, b1, 0, zs)
    K.block(a0, a1, b0, b1, zs, zw, 'plaster')
    wn, cn = a1 - a0, (a0 + a1) / 2
    FR = K.face((cn, b0, 0), RIGHT)
    hole = (-0.05, 0.37, 0, 0.66)
    K.masonry(FR, wn, 0, zs, [hole])
    K.door(FR, 0.16, 0.28, 0.54)
    K.timbering(FR, wn, zs, zw, 6, [hole], brace=False)
    K.window(FR, -0.3, 0.65, 0.17, 0.2, shutters=not worn)
    K.gable_roof((cn, (b0 + b1) / 2), b1 - b0, wn, zw, rise, 'X', sag=0.1 if worn else 0.03)
    K.gable(K.face((a1, (b0 + b1) / 2, 0), (1, 0, 0)), b1 - b0, zw, rise)
    # La torre: sillar abajo y encalado arriba, con tres filas de nidos y su repisa.
    t0, t1, u0, u1, zt = -0.84, -0.3, 0.27, 0.81, 1.46
    K.block(t0, t1, u0, u1, 0, 0.6)
    tw = t1 - t0
    c = ((t0 + t1) / 2, (u0 + u1) / 2)
    TL, TR = K.face((t0, c[1], 0), LEFT), K.face((c[0], u0, 0), RIGHT)
    for T in (TL, TR):
        K.masonry(T, tw, 0, 0.6)
        K.box('timber', (tw + 0.05, 0.05, 0.045), (0, 0.02, 0.62), M=T)
    K.quoins(t0, u0, 0, 0.6)
    if worn:
        _tower_worn(K, t0, t1, u0, u1, c, TL, TR)
    else:
        K.block(t0, t1, u0, u1, 0.6, zt, 'cream')
        for T in (TL, TR):
            K.box('plank', (tw * 0.86, 0.11, 0.025), (0, 0.05, 0.98), M=T)
            _nests(K, T, 3)
            K.box('timber', (tw + 0.04, 0.05, 0.05), (0, 0.02, zt - 0.02), M=T)
        K.tone = 0.42
        K.hip_roof(c, tw, tw, zt, 0.34, eave=0.1)
        K.pole((*c, zt + 0.32), 0.38)
    # El corral: tapia baja con albardilla de teja y un portillo en el lado de la luz.
    e, h = 0.86, 0.32
    t = 0.09
    for x in (e - t,):
        K.block(x, e, -e, b0, 0, h)
    K.masonry(K.face((e - t, (b0 - e) / 2, 0), LEFT), b0 + e, 0, h)
    if worn:
        # La tapia, con un boquete.
        def broken(u):
            return h if abs(u - 0.12) > 0.34 else 0.1 + 0.5 * abs(u - 0.12)
        for i in range(14):
            u = -e + (i + 0.5) * 2 * e / 14
            K.block(u - e / 14, u + e / 14, -e, -e + t, 0, broken(-u) - 0.03)
        K.masonry(K.face((0, -e, 0), RIGHT), 2 * e, 0, h, top=lambda u: broken(u) + 0.02)
    else:
        K.block(-e, e, -e, -e + t, 0, h)
        K.masonry(K.face((0, -e, 0), RIGHT), 2 * e, 0, h)
    gate = (-0.46, -0.12)
    for p, q in ((-e, gate[0]), (gate[1], u0)):
        K.block(-e, -e + t, p, q, 0, h)
        K.masonry(K.face((-e, (p + q) / 2, 0), LEFT), q - p, 0, h)
        K.ridge((-e + t / 2, p, h + 0.02), (-e + t / 2, q, h + 0.02))
    K.quoins(-e, -e, 0, h)
    K.ridge((e - t / 2, -e, h + 0.02), (e - t / 2, b0, h + 0.02))
    if not worn:
        K.ridge((-e, -e + t / 2, h + 0.02), (e, -e + t / 2, h + 0.02))
    for y in gate:
        K.box('pale', (0.13, 0.11, 0.62), (-e + t / 2, y, 0.31))
    K.box('timber', (0.12, gate[1] - gate[0] + 0.24, 0.06), (-e + t / 2, sum(gate) / 2, 0.64))
    # El color del dueño: el toldo de la puerta, la enseña de la torre.
    K.awning(FR, 0.16, 0.7, 0.54, 0.3, 0.1, torn=worn)
    if not worn:
        K.banner(TL, 0, 0.93, 0.18, 0.4, off=0.12)
    K.paving(-0.7, 0.2, -0.42, 0.1, skip=0.6)
    # El olivo.
    ox, oy = 0.42, -0.4
    K.bar('timber', (ox, oy, 0), (ox - 0.03, oy + 0.02, 0.4), 0.05, r2=0.035)
    if worn:
        kit.SOOT += [(c[0], c[1], 1.1, 0.34), (0.05, b0, zw, 0.2), (ox, oy, 0.4, 0.16)]
        for d in ((0.2, 0.1), (-0.18, 0.05), (0.02, -0.2)):
            K.bar('char', (ox - 0.03, oy + 0.02, 0.38), (ox + d[0], oy + d[1], 0.66), 0.022)
        K.crack(FR, -0.12, 0.02, 0.84, 0.03)
        K.rubble(-0.24, 0.02, 0.26, 50, ('stone', 'tile', 'tile', 'cream', 'char'), 0.12)
        K.rubble(-0.14, -0.86, 0.16, 22, ('stone', 'stone', 'tile'), 0.06)
        K.chimney(0.66, 0.6, zw * 0.9, zw + rise + 0.12, 0.2)
        return K
    for i in range(46):
        a, d = K.rnd.uniform(0, 6.28), math.sqrt(K.rnd.random()) * 0.24
        z = 0.52 + K.rnd.uniform(-0.08, 0.2) * (1 - d / 0.3)
        K.blob('olive', K.rnd.uniform(0.06, 0.1), (ox + math.cos(a) * d, oy + math.sin(a) * d, z), 0.8, tint=K.rnd.uniform(0.1, 1) * (0.4 + z))
    K.chimney(0.66, 0.6, zw * 0.9, zw + rise + 0.12, 0.2)
    K.barrel(-0.18, 0.1)
    K.amphora(0.7, 0.08)
    K.amphora(0.6, 0.12, 0.85)
    K.garden(-0.66, -0.2, -0.76, -0.54)
    return K


def _nests(K, T, rows, z=1.05):
    for r in range(rows):
        for i in range(4 - r % 2):
            K.box('dark', (0.058, 0.03, 0.07), ((i - (3 - r % 2) / 2) * 0.115, 0.0, z + 0.115 * r), M=T, tint=0)


def _tower_worn(K, t0, t1, u0, u1, c, TL, TR):
    """La torrecilla, desmochada en diagonal: sin tejado, con la esquina del fondo en pie y las vigas al aire."""
    n = 6
    s = (t1 - t0) / n
    for i in range(n):
        for j in range(n):
            if 0 < i < n - 1 and 0 < j < n - 1:
                continue
            q = (i + j) / (2 * n - 2)
            top = 0.8 + 0.62 * q + K.rnd.uniform(-0.05, 0.05)
            K.block(t0 + i * s, t0 + (i + 1) * s, u0 + j * s, u0 + (j + 1) * s, 0.6, top, 'cream')
    K.block(t0 + s, t1 - s, u0 + s, u1 - s, 0.6, 0.72, 'ash')
    _nests(K, K.face((t0 + 0.02, c[1] + 0.1, 0), LEFT), 1, 0.82)
    for a, b in (((t1 - 0.05, u1 - 0.05, 1.3), (t0 - 0.02, u1 - 0.1, 1.24)), ((t1 - 0.05, u1 - 0.05, 1.3), (t1 - 0.04, u0 + 0.02, 1.2)),
                 ((t1 - 0.05, u1 - 0.05, 1.32), (c[0] - 0.02, c[1], 1.62)), ((t0 + 0.04, u1 - 0.05, 1.18), (c[0], c[1] + 0.02, 1.6)), ((c[0] + 0.02, c[1], 0.7), (t0 + 0.06, u0 + 0.06, 1.08))):
        K.beam('char', a, b, 0.045, tint=K.rnd.uniform(0.2, 1))
    K.pole((t1 - 0.05, u1 - 0.06, 1.3), 0.62, 'char')


def _palomar_ruin(K):
    """El muñón de la torrecilla, con sus nidos, manda sobre la nave caída y la tapia rota del corral."""
    a0, a1, b0, b1 = -0.34, 0.86, 0.24, 0.84
    t0, t1, u0, u1 = -0.84, -0.3, 0.27, 0.81
    kit.SOOT += [(0.3, 0.5, 0.1, 0.5), (-0.57, 0.54, 0.9, 0.24), (a1, 0.5, 0.5, 0.24)]
    K.block(a0, a1, b0, b1, 0, 0.02, 'ash')
    prof = town._profile(K.rnd, 1.0, l=[0.3, 0.5, 0.86], r=[0.8, 0.5, 0.34, 0.66, 0.86], R=[0.44, 0.0, 0.0, 0.3, 0.14, 0.34])
    K.shell(a0, a1, b0, b1, prof, 0.09)
    TL, TR = K.face((t0, (u0 + u1) / 2, 0), LEFT), K.face(((t0 + t1) / 2, u0, 0), RIGHT)
    K.shell(t0, t1, u0, u1, town._profile(K.rnd, 1.0, L=[0.34, 0.5, 0.62, 0.62], R=[0.34, 0.5, 0.62], l=[0.62, 0.62], r=[0.62, 0.62]), 0.09)
    K.quoins(t0, u0, 0, 0.36)
    # De lo encalado quedan los dos lienzos del fondo, en pico, con los nidos por dentro.
    n = 7
    for i in range(n):
        q = (i + 0.5) / n
        h = 0.62 + 0.72 * q ** 0.8 + K.rnd.uniform(-0.05, 0.05)
        s = (t1 - t0) / n
        K.block(t0 + i * s, t0 + (i + 1) * s, u1 - 0.07, u1, 0.6, h, 'cream')
        K.block(t1 - 0.07, t1, u0 + i * s, u0 + (i + 1) * s, 0.6, h, 'cream')
    for F in (K.face((t1 - 0.075, u1 - 0.18, 0), LEFT), K.face((t1 - 0.18, u1 - 0.075, 0), RIGHT)):
        for z, k in ((0.76, 3), (0.89, 2), (1.02, 1)):
            for i in range(k):
                K.box('dark', (0.055, 0.03, 0.07), ((i - (k - 1) / 2) * 0.11, 0.0, z), M=F, tint=0)
    K.pole((t1 - 0.04, u1 - 0.04, 1.1), 0.62, 'char')
    # La tapia, a trozos.
    e, t, h = 0.86, 0.09, 0.3
    for side, w, top in (('R', 2 * e, lambda u: h if -0.86 < u < -0.5 else 0.2 if u > 0.4 else 0.07 + 0.05 * math.sin(u * 17)), ('L', b0 + e, lambda u: 0.26 if u < -0.28 else 0.1)):
        F = K.face((0, -e, 0), RIGHT) if side == 'R' else K.face((-e, (u0 - e) / 2, 0), LEFT)
        K.masonry(F @ Matrix.Translation((0, -0.07, 0)), w - 0.04, 0, 0.32, top=top)
        K.masonry(F @ Matrix.Translation((0, -0.03, 0)), w, 0, 0.32, top=top)
    K.block(e - t, e, -e, b0, 0, 0.2)
    K.masonry(K.face((e - t, (b0 - e) / 2, 0), LEFT), b0 + e, 0, 0.24)
    K.quoins(-e, -e, 0, 0.26)
    for a, b in (((0.1, 0.3, 0.05), (0.7, 0.72, 0.62)), ((0.7, 0.3, 0.05), (0.2, 0.76, 0.5)), ((-0.3, 0.2, 0.05), (0.1, 0.7, 0.44)), ((-0.5, 0.0, 0.03), (-0.3, 0.3, 0.5))):
        K.beam('char', a, b, 0.055, tint=K.rnd.uniform(0.2, 1))
    # El olivo, quemado.
    ox, oy = 0.42, -0.4
    K.bar('char', (ox, oy, 0), (ox - 0.03, oy + 0.02, 0.36), 0.05, r2=0.035)
    for d in ((0.2, 0.1, 0.6), (-0.18, 0.05, 0.64), (0.02, -0.2, 0.5)):
        K.bar('char', (ox - 0.03, oy + 0.02, 0.34), (ox + d[0], oy + d[1], d[2]), 0.024, r2=0.01)
    K.wear, K.tone = 1.0, 0.45
    K.slope((0.24, 0.2, 0.06), (1, 0.1, 0), (0.02, 0.3, 0.2), 0.5, 0.36, 'tile')
    mats = ('stone', 'stone', 'tile', 'tile', 'char', 'mortar')
    K.rubble(0.34, 0.5, 0.3, 60, mats, 0.2)
    K.rubble(-0.4, 0.0, 0.26, 50, ('cream', 'stone', 'tile', 'tile', 'char'), 0.12)
    K.rubble(0.0, -0.78, 0.2, 26, ('stone', 'stone', 'tile'), 0.05)
    K.rag((-0.1, -0.3), 0.55, (-0.08, 0.06))
    return K


# ── El atlas ──

HOUSES = {'houseGallery': _corredor, 'houseVine': _parra, 'houseDovecote': _palomar}


def generate(atlas_id):
    """El atlas de las casas nuevas: tres estados de cada una, con el punto de su enseña."""
    import pack
    assert atlas_id == 'house-variants'
    out = []
    for name, build in HOUSES.items():
        for state in STATES:
            begin()
            K = build(state)
            color, mask, shadow, origin = render(K, 2, f'{name}.{state}')
            out.append(pack.Frame(f'img.building.{name}.{state}', origin, color, mask, shadow, flag=project(K.flag_at, 2)))
    return out, 2
