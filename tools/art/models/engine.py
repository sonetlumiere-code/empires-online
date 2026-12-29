"""Las máquinas: el ariete y la caravana, por piezas, con el acumulador de `mount.py`.

Miran a -Y y pisan z = 0. El ancla (el origen de `root`) es el centro del tile.

    A = Ariete();    A.caer(q); A.pose(golpe=0.0, rueda=0.0)   # golpe: -0.4 (atrás) a 1 (el tronco, adelantado del todo)
    V = Caravana();  V.pose(t=None)                  # t: la fase del paso (0 a 1); None, parada
    S.face(A.root, 'sw')

El ariete: bastidor con cuatro ruedas, cobertizo a dos aguas de tablas y pieles, y el tronco herrado colgado de sogas.
La caravana es la de siempre: una mula y detrás un carro con toldo. El color del dueño: en el ariete, el paño
echado sobre el caballete y su estandarte; en la caravana, las franjas del toldo y la manta de la mula.
"""
import math

import bpy
from mathutils import Euler, Matrix, Vector

from models import common as C
from models import mount
from models.mount import Montura, Piezas


def _rueda(parent, mats, c, r, seed, ancho=.045, radios=6):
    """Una rueda de radios con llanta de hierro, en su propio eje para que gire."""
    e = C.empty('rueda', c, parent)
    P = Piezas(seed)
    n = 16
    for i in range(n):
        a, b = (2 * math.pi * q / n for q in (i, i + 1))
        for rr, g, m, w in ((r - .021, .036, 'timber', ancho), (r - .003, .010, 'iron', ancho + .008)):
            p, q = (Vector((0, math.cos(w_) * rr, math.sin(w_) * rr)) for w_ in (a, b))
            mid = (p + q) / 2
            P.box(m, (w, (q - p).length * 1.12, g), mid, (a + b) / 2 + math.pi / 2, axis='X', tint=None if m == 'timber' else .4)
    for i in range(radios):
        a = 2 * math.pi * i / radios
        P.beam('plank', (0, 0, 0), (0, math.cos(a) * (r - .025), math.sin(a) * (r - .025)), .026)
    P.bar('timber', (-ancho * .75, 0, 0), (ancho * .75, 0, 0), .036, 10, tint=.8)
    P.bar('iron', (-ancho * .9, 0, 0), (ancho * .9, 0, 0), .017, 8, tint=.6)
    P.volcar(mats, e)
    return e


class Ariete:
    """Se arma por grupos (`g`), cada uno en su vacío, para poder deshacerlo al caer (`caer`)."""
    L = .46         # medio largo del cobertizo
    W = .245        # medio ancho del bastidor
    ALERO, CABALLETE = .47, .80

    def __init__(self):
        self.mats = M = mount.materiales()
        self.root = C.empty('ariete')
        self.g = {n: C.empty(n, parent=self.root) for n in ('base', 'costado-1', 'costado1', 'agua-1', 'agua1', 'tijera0', 'tijera1', 'tijera2', 'viga', 'estandarte', 'tronco', 'astillas')}
        self.radio = .125
        self.sitio = [(s * (self.W + .045), y, self.radio) for s in (-1, 1) for y in (-.31, .31)]
        self.ruedas = [_rueda(self.root, M, c, self.radio, 40 + i) for i, c in enumerate(self.sitio)]
        self._bastidor()
        self._cubierta()
        self._pano()
        self.tronco = self.g['tronco']
        self._tronco()
        self._astillas()
        self.sogas = []
        self.pose()

    def _bastidor(self):
        P = Piezas(5)
        L, W = self.L, self.W
        for s in (-1, 1):
            P.box('timber', (.05, 2 * L + .04, .05), (s * W, 0, self.ALERO - .01), tint=.5)
            for y in (-L + .03, -.15, .15, L - .03):
                P.box('timber', (.048, .048, .32), (s * W, y, .32), tint=None)
            # El costado: tablas de pie, desiguales, con su travesaño y sus clavos.
            n = 13
            for i in range(n):
                y = -L + .06 + (2 * L - .12) * i / (n - 1)
                h = P.rnd.uniform(.20, .225)
                P.box('plank', (.018, .062, h), (s * (W + .03), y, .235 + h / 2))
            P.box('timber', (.018, 2 * L, .034), (s * (W + .044), 0, .37), tint=.9)
            for i in range(0, n, 2):
                P.blob('iron', .010, (s * (W + .056), -L + .06 + (2 * L - .12) * i / (n - 1), .37), tint=.9)
            P.volcar(self.mats, self.g[f'costado{s}'])
        for s in (-1, 1):
            P.box('timber', (.055, 2 * L + .06, .065), (s * W, 0, .17), tint=.7)
        for y in (-L + .02, -.31, .31, L - .02):
            P.box('timber', (2 * W + .06, .05, .05), (0, y, .15), tint=.4)
        for y in (-.31, .31):
            P.bar('iron', (-W - .08, y, self.radio), (W + .08, y, self.radio), .016, 6)
        P.volcar(self.mats, self.g['base'])
        # Los hastiales: tijera, puntal y la viga del caballete.
        for i, y in enumerate((-L, 0, L)):
            for s in (-1, 1):
                P.beam('timber', (s * (W + .06), y, self.ALERO - .04), (0, y, self.CABALLETE - .015), .046)
            P.box('timber', (2 * W, .04, .04), (0, y, self.ALERO + .10), tint=.4)
            P.volcar(self.mats, self.g[f'tijera{i}'])
        P.bar('timber', (0, -L - .07, self.CABALLETE - .03), (0, L + .07, self.CABALLETE - .03), .03, 8, tint=.8)
        P.volcar(self.mats, self.g['viga'])

    def _astillas(self):
        """Tablas rotas por el suelo, que sólo se ven en los restos."""
        P = Piezas(12)
        for x, y, a, l in ((-.30, -.40, .5, .20), (.36, -.12, 1.2, .24), (.12, -.44, -.5, .18), (-.42, .08, 1.9, .20), (.30, .40, .2, .22), (-.12, .44, -.9, .16)):
            P.box('plank', (.055, l, .016), (x, y, .012), a)
            P.box('plank', (.026, l * .5, .015), (x + .05, y + .06, .010), a + .5)
        self.sueltas = P.volcar(self.mats, self.g['astillas'])

    def _agua(self, s, v, y, off):
        """Un punto del faldón `s`: v = 0 en el caballete, 1 en el alero."""
        a, b = Vector((0, 0, self.CABALLETE)), Vector((s * (self.W + .115), 0, self.ALERO - .055))
        n = Vector((s * (a.z - b.z), 0, abs(b.x))).normalized()
        return a.lerp(b, v) + n * off + Vector((0, y, 0))

    def _cubierta(self):
        P = Piezas(6)
        rnd, L = P.rnd, self.L + .06
        for s in (-1, 1):
            n = 15
            for i in range(n):          # las tablas, del caballete al alero
                y0, y1 = (-L + 2 * L * q / n for q in (i, i + 1))
                v1 = rnd.uniform(.96, 1.03)
                q = [self._agua(s, v, y, o) for o in (0, .018) for v, y in ((0, y0 + .004), (0, y1 - .004), (v1, y1 - .004), (v1, y0 + .004))]
                P.add('plank', q, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
            # Las pieles, clavadas en dos hiladas de borde irregular; asoma la tabla en el alero.
            for j, (v0, v1) in enumerate(((.42, .90), (0.0, .52))):
                n = 3
                for i in range(n + j % 2):
                    c = -L + 2 * L * (i + .5 - .5 * (j % 2)) / n
                    y0, y1 = max(-L - .008, c - L / n - rnd.uniform(.01, .05)), min(L + .008, c + L / n + rnd.uniform(.01, .05))
                    k = 9
                    fase = rnd.uniform(0, 6)
                    lo, hi = [], []
                    o = .030 + .014 * j + rnd.uniform(0, .006)
                    for q in range(k + 1):
                        y = y0 + (y1 - y0) * q / k
                        borde = v1 - .06 * abs(2 * q / k - 1) ** 3 + .035 * math.sin(q * 1.3 + fase) + rnd.uniform(-.008, .008)
                        hi.append(self._agua(s, v0, y, o - .004))
                        lo.append(self._agua(s, borde, y, o + .012))
                    mid = [a.lerp(b, .5) + Vector((0, 0, .004 * math.sin(q * 1.9))) for q, (a, b) in enumerate(zip(hi, lo))]
                    w = k + 1
                    vs = hi + mid + lo + [v - Vector((s * .012, 0, .018)) for v in lo]
                    P.add('hide', vs, [(r * w + q, r * w + q + 1, (r + 1) * w + q + 1, (r + 1) * w + q) for r in range(3) for q in range(k)])
                    for q in (1, 4, k - 1):
                        P.blob('iron', .009, lo[q].lerp(hi[q], .08), tint=.9)
            P.volcar(self.mats, self.g[f'agua{s}'])
        P.bar('timber', (0, -L - .02, self.CABALLETE + .035), (0, L + .02, self.CABALLETE + .035), .026, 8, tint=.9)
        for i in range(7):
            y = -L + .05 + (2 * L - .1) * i / 6
            P.lathe('rope', [(.034, -.012), (.034, .012)], M=Matrix.Translation((0, y, self.CABALLETE + .035)) @ Matrix.Rotation(math.pi / 2, 4, 'X'), segs=8)
        P.volcar(self.mats, self.g['viga'])

    def _pano(self):
        """El paño del dueño, echado sobre el caballete y caído a los dos lados, y su estandarte detrás."""
        P = Piezas(8)
        y0, y1, k = -.155, .155, 8
        for s in (-1, 1):
            filas = []
            for v in (0, .2, .4, .6, .8, 1.02):
                filas.append([self._agua(s, v, y0 + (y1 - y0) * q / k, .068 + .005 * math.sin(q * 1.7 + v * 3)) for q in range(k + 1)])
            pie = [p + Vector((s * .008, 0, -.055 - .065 * abs(2 * q / k - 1))) for q, p in enumerate(filas[-1])]
            filas.append(pie)
            w = k + 1
            P.add('cloth', [p for r in filas for p in r], [(r * w + q, r * w + q + 1, (r + 1) * w + q + 1, (r + 1) * w + q) for r in range(len(filas) - 1) for q in range(k)], tint=.6)
            for e in (0, k):
                for a, b in zip(filas, filas[1:]):
                    P.beam('laton', a[e], b[e], .013, tint=.6)
            for a, b in zip(pie, pie[1:]):
                P.beam('laton', a, b, .015, tint=.6)
            # El rombo del centro.
            c = self._agua(s, .52, 0, .078)
            for a, b in (((.36, 0), (.52, .075)), ((.52, .075), (.68, 0)), ((.68, 0), (.52, -.075)), ((.52, -.075), (.36, 0))):
                P.beam('laton', self._agua(s, *a, .076), self._agua(s, *b, .076), .016, tint=.8)
            P.blob('laton', .018, c, tint=.9)
            P.volcar(self.mats, self.g[f'agua{s}'])
        # El estandarte: un mástil en el hastial de atrás, con su bandera a lo largo.
        y = self.L + .055
        P.bar('timber', (0, y, .45), (0, y, 1.13), .019, 7, tint=.8)
        P.blob('laton', .026, (0, y, 1.145), tint=.9)
        n = 6
        top = [Vector((.022 * math.sin(i * 1.25), y + .27 * i / n, 1.115 - .02 * math.sin(i * .8))) for i in range(n + 1)]
        bot = [t - Vector((0, 0, .15 - .05 * i / n)) for i, t in enumerate(top)]
        top.append(top[-1] + Vector((0, .05, -.012)))
        bot.append(bot[-1] + Vector((0, .05, .01)))
        m = top[n].lerp(bot[n], .5)
        P.add('cloth', top[:n + 1] + bot[:n + 1] + [top[-1], bot[-1], m],
              [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)] + [(n, 2 * n + 2, 2 * n + 4), (2 * n + 1, 2 * n + 4, 2 * n + 3)], tint=.8)
        P.volcar(self.mats, self.g['estandarte'])

    def _tronco(self):
        P = Piezas(9)
        z, r = .315, .068
        eje = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X')      # Z local → -Y
        P.lathe('timber', [(r * .82, -.43), (r * .95, -.30), (r, 0), (r * 1.02, .30), (r, .56)], segs=12, M=eje, tint=.95)
        P.lathe('plank', [(r * .72, -.434), (r * .72, -.431)], segs=12, M=eje, tint=.9)
        for q in (-.36, -.12, .14, .40):
            P.lathe('iron', [(r * 1.1, q - .014), (r * 1.1, q + .014)], segs=12, M=eje, tint=.5)
        # La cabeza de hierro: capuchón con aros y punta roma.
        P.lathe('iron', [(r * 1.18, .50), (r * 1.32, .53), (r * 1.32, .57), (r * 1.12, .59), (r * 1.10, .66), (r * 1.24, .675), (r * 1.24, .705), (r * .95, .73), (r * .45, .765)], segs=12, M=eje, tint=.95)
        P.volcar(self.mats, self.tronco)

    def pose(self, golpe=0.0, rueda=0.0):
        """`golpe`: adónde va el tronco (0, colgado a plomo). `rueda`: giro, en radianes."""
        for n, o in self.g.items():
            o.matrix_basis = Matrix.Identity(4)
        for o, c in zip(self.ruedas, self.sitio):
            o.location, o.rotation_euler = c, (0, 0, 0)
        for o in self.sueltas:
            o.hide_render = True
        d = -.27 * golpe
        alto = .43
        sube = alto - math.sqrt(alto * alto - d * d)
        self.tronco.location = (0, d, sube)
        for o in self.ruedas:
            o.rotation_euler.x = rueda
        for o in self.sogas:
            bpy.data.objects.remove(o)
        P = Piezas(10)
        for y in (-.26, .26):
            for s in (-1, 1):
                P.bar('rope', (s * .012, y, .745), (s * .072, y + d, .315 + sube), .0125, 6)
            for i in range(8):
                a, b = (math.pi * (1 + q / 8) for q in (i, i + 1))
                P.bar('rope', (.075 * math.cos(a), y + d, .315 + sube + .075 * math.sin(a)), (.075 * math.cos(b), y + d, .315 + sube + .075 * math.sin(b)), .0125, 6, tint=.6)
        self.sogas = P.volcar(self.mats, self.root)
        bpy.context.view_layer.update()

    # Dónde acaba cada grupo: (pivote, desplazamiento, giro XYZ).
    RESTOS = {
        'base': ((0, 0, .17), (0, 0, -.125), (0, 0, .05)),
        'costado-1': ((-.245, 0, .17), (-.02, .02, -.135), (0, -1.50, .06)),
        'costado1': ((.245, 0, .17), (.02, 0, -.10), (0, -.95, -.05)),
        'agua-1': ((0, 0, .80), (-.02, -.05, -.66), (.05, .74, .16)),
        'agua1': ((0, 0, .80), (.05, .06, -.47), (-.05, -.30, -.12)),
        'tijera0': ((0, -.46, .5), (.05, .03, -.36), (.75, .10, .2)),
        'tijera1': ((0, 0, .5), (0, 0, -.40), (.3, .2, 0)),
        'tijera2': ((0, .46, .5), (0, -.02, -.36), (-.80, -.08, -.15)),
        'viga': ((0, 0, .78), (.04, .02, -.44), (.10, 0, .30)),
        'estandarte': ((0, .515, .45), (-.02, -.02, -.40), (.95, -.12, 0)),
        'tronco': ((0, -.17, .315), (.06, .16, -.10), (.10, 0, .62)),
    }
    # Las ruedas: (lugar, giro): dos planas en el suelo y dos vencidas contra el bastidor.
    RUEDAS_ROTAS = (((-.40, -.30, .075), (0, 1.50, 0)), ((-.36, .33, .10), (0, .95, .2)), ((.37, -.33, .085), (0, -.85, -.2)), ((.42, .27, .03), (0, 1.57, 0)))

    def caer(self, q):
        """Se desarma, de 0 a 1: cede el techo, se abren los costados y el tronco queda encima."""
        self.pose()
        for n, (p, d, r) in self.RESTOS.items():
            # Lo de arriba cae antes; los costados, detrás.
            k = min(1.0, q * (1.0 if n.startswith('costado') or n == 'base' else 1.12))
            k = k * k * (3 - 2 * k) if n != 'tronco' else k * k
            p, d = Vector(p), Vector(d)
            self.g[n].matrix_basis = Matrix.Translation(p + d * k) @ Euler([a * k for a in r]).to_matrix().to_4x4() @ Matrix.Translation(-p)
        for o, c, (d, r) in zip(self.ruedas, self.sitio, self.RUEDAS_ROTAS):
            k = q * q
            o.location = Vector(c).lerp(Vector(d), k)
            o.rotation_euler = [a * k for a in r]
        for o in self.sogas:
            o.hide_render = q > .25
        for o in self.sueltas:
            o.hide_render = q < .6
        bpy.context.view_layer.update()


class Caravana:
    MULA, CARRO = -.385, .365    # dónde cae el centro de cada uno, a lo largo

    def __init__(self):
        self.root = C.empty('caravana')
        self.mula = Montura('mula', 'tiro', escala=(.90, .95, .98))
        self.mula.root.parent = self.root
        self.mula.root.location.y = self.MULA
        self.mats = self.mula.mats
        self.carro = C.empty('carro', (0, self.CARRO, 0), self.root)
        self.radio = .135
        self.sitio = [(s * .222, y, self.radio) for s in (-1, 1) for y in (-.185, .185)]
        self.ruedas = [_rueda(self.carro, self.mats, c, self.radio, 60 + i) for i, c in enumerate(self.sitio)]
        self._caja()
        self._toldo()
        self.pose()

    def _caja(self):
        P = Piezas(15)
        L, W, z = .325, .165, .225
        for y in (-.185, .185):
            P.box('timber', (.44, .04, .04), (0, y, self.radio), tint=.5)
        for s in (-1, 1):
            P.box('timber', (.04, 2 * L, .045), (s * .11, 0, .185), tint=.5)
            # Las varas, hasta la collera de la mula.
            P.beam('timber', (s * .11, -L + .02, .19), (s * .155, -L - .16, .37), .028, tint=.8)
            P.beam('timber', (s * .155, -L - .155, .365), (s * .145, self.MULA - self.CARRO - .17, .45), .028, tint=.9)
            for k in range(3):
                P.box('plank', (.02, 2 * L, .055), (s * (W + .008 * k), 0, z + .03 + .061 * k))
            for y in (-L + .03, 0, L - .03):
                P.beam('timber', (s * (W + .016), y, z - .02), (s * (W + .035), y, z + .20), .028)
        for k in range(4):
            P.box('plank', (.082, 2 * L, .02), ((k - 1.5) * .084, 0, z))
        for y in (-L, L):
            for k in range(2):
                P.box('plank', (2 * W, .02, .055), (0, y, z + .03 + .061 * k))
        # La carga que asoma: sacos, un tonel y ánforas detrás; un cajón y un saco delante.
        P.sack(-.075, L - .075, .95, z + .01)
        P.barrel(.07, L - .10, .95, z + .01)
        P.sack(-.02, L - .20, 1.2, z + .02)
        P.sack(.07, -L + .10, 1.0, z + .01)
        P.crate(-.07, -L + .11, .15, .1, z + .01)
        # Un cántaro y un farol de cuerda colgados del costado.
        for s in (-1, 1):
            P.amphora(s * .235, .0, .55, .235)
            P.bar('rope', (s * .235, 0, .40), (s * .19, 0, .44), .008, 5)
        P.volcar(self.mats, self.carro)

    def _toldo(self):
        P = Piezas(16)
        z0, W, H, y0, y1 = .40, .195, .30, -.30, .30

        def en(y, a, off=0.0):
            # Se abomba entre los aros y se vence un poco en los extremos.
            u = (y - y0) / (y1 - y0) * 5
            k = 1 + .035 * abs(math.sin(math.pi * u)) * -1 + off
            return Vector((math.copysign(abs(math.cos(a)) ** .8, math.cos(a)) * W * k, y + .035 * math.sin(a) * (2 * u / 5 - 1), z0 + math.sin(a) ** .9 * H * k))
        k = 12
        for i in range(5):      # cinco franjas: claro, dueño, claro, dueño, claro
            a0, a1 = (y0 + (y1 - y0) * q / 5 for q in (i, i + 1))
            vs = [en(a0 + (a1 - a0) * r / 4, math.pi * q / k) for r in range(5) for q in range(k + 1)]
            w = k + 1
            P.add('cloth' if i % 2 else 'cream', vs, [(r * w + q, r * w + q + 1, (r + 1) * w + q + 1, (r + 1) * w + q) for r in range(4) for q in range(k)], tint=.75)
        for i in range(6):      # los aros, que se marcan en la lona
            y = y0 + (y1 - y0) * i / 5
            pts = [en(y, math.pi * q / k, .012) for q in range(k + 1)]
            for a, b in zip(pts, pts[1:]):
                P.beam('timber' if i in (0, 5) else 'rope', a, b, .022 if i in (0, 5) else .010, tint=.8)
        for s in (0, 1):        # el dobladillo, atado a la caja
            for i in range(10):
                a, b = (en(y0 + (y1 - y0) * q / 10, math.pi * s, .02) for q in (i, i + 1))
                P.beam('rope', a, b, .014, tint=.7)
        P.volcar(self.mats, self.carro, suave=('cloth', 'cream'))

    def pose(self, t=None):
        """Parada (`None`) o en el momento `t` del paso, de 0 a 1."""
        self.mula.pose(mount.reposo() if t is None else mount.paso(t, .25, .07))
        self.carro.location, self.carro.rotation_euler = (0, self.CARRO, 0), (0, 0, 0)
        for i, (o, c) in enumerate(zip(self.ruedas, self.sitio)):
            # Media vuelta por ciclo: con seis radios cierra sin salto y no parece girar al revés.
            o.location, o.rotation_euler = c, (.3 * i + (0 if t is None else t * math.pi), 0, 0)
        if t is not None:       # el traqueteo
            self.carro.location.z = .003 * math.sin(4 * math.pi * t)
            self.carro.rotation_euler.y = .012 * math.sin(2 * math.pi * t)
        bpy.context.view_layer.update()
