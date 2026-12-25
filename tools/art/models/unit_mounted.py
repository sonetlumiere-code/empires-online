"""Los atlas del catafracto y del arquero a caballo (SPEC-UNIT-SPRITES §4.2 a §4.5): los jinetes de `figure.py`, en la
proporción C, sobre los caballos de `mount.py`.

El ancla es el centro del tile. `walk`, 8 fotogramas: un ciclo del trote. `attack`, 8: 0 la guardia (la misma imagen que el
reposo), 1-3 prepara, 4-5 el golpe, 6-7 recoge. `die`, 6: al caballo se le doblan las patas y se tiende; el jinete sale por
el lado del lomo y queda en el suelo, a su lado.
"""
import math

from mathutils import Vector

from models import common as C
from models import figure, mount
from models.figure import TAU, _bar, _join, _loft, _orb
from models.unit_engines import tirada

SOURCE = 'tools/art/models/unit_mounted.py'
ANIMS = {'idle': 1, 'walk': 8, 'attack': 8, 'die': 6}
W, H, OX, OY = 480, 420, 230, 250
CRUZ = .606         # la cruz de la montura a escala 1
ALZADA = .87        # la cruz, en altos de hombre de pie


def escala(prop):
    """(ancho, largo, alto): el caballo crece con la figura, pero menos a lo ancho, para que el jinete lo abarque."""
    e = figure.PROPORTIONS[prop]['total'] * ALZADA / CRUZ
    return e * .90, e, e


# ── Los trajes de los jinetes ──

def lamelar(f, mat='iron'):
    """La coraza de laminillas: hileras al tresbolillo sobre un forro de cuero, con el ribete de latón."""
    b, T, x = f.b, f.trunk, f.sx
    f.add('forro', f._torso(1.05), 'leather', 'chest')
    vs, fs, ts = [], [], []
    filas, n = 6, 20
    for j in range(filas):
        z = -.02 + T * .92 * (j + 1) / filas
        k = min(1, max(0, z / T))
        rx, ry = (.100 + (x * .98 / b - .100) * min(1, k * 1.4)) * b + .012, (.084 + .012 * k) * b + .012
        if j == filas - 1:
            rx, ry = rx * .9, ry * .92
        alto = T * .92 / filas * 1.3
        for i in range(n):
            a0, a1 = (TAU * (i + q + .5 * (j % 2)) / n for q in (.03, .97))
            base = len(vs)
            for a, r, dz in ((a0, 0, 0), (a1, 0, 0), (a1, .006, -alto * .75), ((a0 + a1) / 2, .009, -alto), (a0, .006, -alto * .75)):
                vs.append((math.sin(a) * (rx + r), .004 - math.cos(a) * (ry + r), z + dz))
            fs.append(tuple(range(base, base + 5)))
            ts += [.35 + .6 * ((i * 7 + j * 3) % 5) / 4] * 5
    f.add('lamelas', (vs, fs, ts), mat, 'chest', False)
    f.add('gorjal', _loft([(T * .90, x * .80, .080 * b, .004), (T * .92, x * .84, .086 * b, .004), (T * .98, x * .74, .076 * b, .004), (T * 1.05, .05 * b, .052 * b, .004)], 20, tint=.7), 'brass', 'chest')
    for k in 'LR':      # las hombreras, de tres launas
        rs = []
        for i in range(3):
            z, r = (.034 - i * .034) * b, (.046 + .005 * i) * b
            rs += [(z, r, r * 1.05, 0, 0, .95), (z - .029 * b, r + .006, r * 1.05 + .006, 0, 0, .6), (z - .031 * b, r - .002, r, 0, 0, 0.0)]
        f.add('hombrera', _loft([(.048 * b, .02 * b, .02 * b, 0, 0, .9)] + rs, 16), mat, 'upper' + k)


def catafracto(f):
    """El jinete acorazado: coraza de laminillas sobre cota, casco con penacho, capa corta y lanza larga con gallardete."""
    f.leggings('mail')
    f.boots('boot', .30)
    f.greaves('iron')
    f.long_sleeves('mail')
    f.mail(True, 0.0)
    f.bracers('iron')
    f.skirt('team', .50, 'trim')
    f.add('faldar', f._mesh_tint(_loft([(.03 - (f.leg * .30 + .03) * i / 5, (.100 + .026 * i / 5) * f.b, (.089 + .023 * i / 5) * f.b) for i in range(6)], 32), 32), 'mail', 'pelvis', skin=True)
    lamelar(f)
    f.belt(pouch=False)
    f.beard()
    f.helm_conical()
    h, z = f.hh, f._hz
    # El penacho: un mechón que nace en la punta del casco y cae hacia atrás.
    pl = []
    for i in range(7):
        a = (i - 3) * .16
        p = [Vector((0, .01 * h, z(1.26))), Vector((math.sin(a) * .16 * h, .16 * h, z(1.55 - .03 * abs(i - 3)))), Vector((math.sin(a) * .45 * h, .52 * h, z(1.42 - .05 * abs(i - 3)))), Vector((math.sin(a) * .6 * h, .78 * h, z(1.10)))]
        r = (.06 * h, .115 * h, .10 * h, .02 * h)
        pl += [_bar(p[q], p[q + 1], r[q], r[q + 1], 6, .4 + .5 * (i % 2)) for q in range(3)]
    f.add('penacho', _join(pl), 'team', 'head')
    f.cape('team', .46)
    f.spear(down=.36, up=.66, r=.0135)
    # El gallardete: dos puntas, detrás de la moharra.
    u = .62
    vs = [(0, 0, u), (.014, .08, u - .01), (-.008, .21, u - .02), (0, .13, u - .075), (-.008, .20, u - .135), (.014, .08, u - .155), (0, 0, u - .16)]
    f.add('gallardete', (vs, [(0, 1, 5, 6), (1, 3, 5), (1, 2, 3), (3, 4, 5)], [.8] * 7), 'team', 'heldR', False)
    f.style = 'spear'


def arquero(f):
    """El arquero de la estepa: sin armadura; gorro de fieltro con vuelta de piel, túnica del dueño, arco y aljaba."""
    f.leggings('hide')
    f.boots('boot', .50)
    f.long_sleeves('linen')
    f.bracers('leather')
    f.tunic('team', .50, trim='trim')
    f.belt(pouch=True, knife=True)
    f.hair_cap()
    f.beard()
    h, z = f.hh, f._hz
    f.add('gorro', _loft([(z(.66), .42 * h, .45 * h, .02 * h, 0, .2), (z(.80), .45 * h, .48 * h, .02 * h), (z(1.0), .36 * h, .39 * h, .04 * h, 0, .8), (z(1.2), .19 * h, .20 * h, .09 * h, 0, .9), (z(1.34), .05 * h, .05 * h, .15 * h, 0, 1.0)], 18), 'leather', 'head')
    f.add('vuelta', _join([_orb(.115 * h, (math.sin(a) * .43 * h, .02 * h - math.cos(a) * .46 * h, z(.72)), (1, 1, 1.05), 7, 5, .35 + .6 * (i % 2)) for i, a in enumerate(TAU * q / 18 for q in range(18))]), 'fur', 'head')
    f.quiver()
    f.make_bow(.215)
    for o in f.bone['heldL'].children:      # madera oscura: la clara se pierde contra la crin
        if o.name.startswith('bow') and not o.name.startswith('bowgrip'):
            o.data.materials[0] = f.m('boot')
            o.scale = (1.35, 1, 1)
    f.style = 'bow'


# ── Las poses ──
# A caballo hacen falta más que las de `figure.py`: se dan como dicts, que `Figure.pose` admite.

def mezcla(a, b, q):
    """Entre dos poses; lo que sólo está en una, de la más cercana."""
    if isinstance(a, dict):
        out = {}
        for k in {**a, **b}:
            if k in a and k in b:
                out[k] = mezcla(a[k], b[k], q)
            elif (k in a) == (q < .5):
                out[k] = a.get(k, b.get(k))
        return out
    if isinstance(a, (tuple, list)):
        return tuple(mezcla(x, y, q) for x, y in zip(a, b))
    if isinstance(a, bool):
        return a if q < .5 else b
    return a + (b - a) * q


def _asta(alza, lado=.0):
    """Hacia dónde apunta la lanza: `alza` en radianes sobre la horizontal. El gallardete cuelga o va hacia atrás."""
    z = (lado, -math.cos(alza), math.sin(alza))
    return z, ((0, -1, -.4) if alza > .7 else (0, 0, 1))


# Al paso: la lanza casi de pie y las riendas en la izquierda.
LANZA = dict(R=(-.34, -.34, -.52), aimR=_asta(1.19, -.06), L=(-.24, -.74, -.52), lean=.0, twist=.0, blow=.10, head=(0, 0))
# La lanzada, con el asta bajo el brazo y por fuera del cuello del caballo.
LANZADA = [
    LANZA,
    dict(LANZA, R=(-.38, -.20, -.56), aimR=_asta(.72, -.05), lean=-.02, twist=-.12),
    dict(LANZA, R=(-.42, .10, -.72), aimR=_asta(.12, -.04), lean=-.04, twist=-.28),
    dict(LANZA, R=(-.44, .32, -.70), aimR=_asta(-.04, -.04), lean=-.06, twist=-.38),
    dict(LANZA, R=(-.36, -.62, -.74), aimR=_asta(-.13, -.02), lean=.24, twist=.34, blow=.42, head=(.05, -.1)),
    dict(LANZA, R=(-.36, -.67, -.73), aimR=_asta(-.15, -.02), lean=.28, twist=.38, blow=.50, head=(.08, -.1)),
    dict(LANZA, R=(-.38, -.30, -.68), aimR=_asta(.14, -.04), lean=.10, twist=.08, blow=.30),
    dict(LANZA, R=(-.36, -.30, -.58), aimR=_asta(.80, -.05), lean=.02, twist=.0, blow=.18),
]
# El arco, tendido por delante en la izquierda, donde ni el jinete ni el caballo lo tapan; las riendas, en la derecha.
ARCO = dict(L=(-.12, -.94, .06), aimL=((-.16, .10, 1), (0, -1, 0)), elbowL=(.6, .3, -.8), R=(.22, -.74, -.52), elbowR=(-.7, .6, -.5), lean=.02, twist=.0, blow=.10, head=(0, 0))
_TENSO = dict(L=(-.22, -.95, .02), aimL=((-.12, 0, 1), (0, -1, 0)), elbowL=(.6, .2, -.8), R=(.30, -.14, .05), elbowR=(-1, .6, .05), lean=-.03, twist=-.45, blow=.10, head=(0, -.05), draw=True)
_SUELTO = dict(_TENSO, R=(-.12, .12, .10), draw=False)
FLECHAZO = [
    ARCO,
    dict(mezcla(ARCO, _TENSO, .55), R=(.10, -.55, -.20), draw=False),
    dict(_TENSO, L=(-.10, -.92, -.04), R=(.44, -.62, .02), twist=-.30),
    _TENSO,
    _SUELTO,
    dict(_SUELTO, R=(-.24, .18, -.02)),
    dict(mezcla(_SUELTO, ARCO, .45), draw=False),
    dict(mezcla(_SUELTO, ARCO, .8), draw=False),
]


class Jinete:
    """Un jinete en su montura, con sus animaciones."""

    def __init__(self, unidad, prop='C'):
        lanza = self.lanza = unidad == 'CATAPHRACT'
        self.root = C.empty('unidad')
        self.M = mount.Montura('guerra' if lanza else 'ligero', 'barda' if lanza else 'manta', escala(prop))
        self.M.root.parent = self.root
        self.f = figure.Figure(prop)
        (catafracto if lanza else arquero)(self.f)
        self.M.montar(self.f)
        self.silla, self.girth = self.f.root.parent, self.f.girth
        self.alto = self.f.root.location.copy()

    def _sentar(self):
        f = self.f
        f.girth, f.root.parent = self.girth, self.silla
        f.root.location, f.root.rotation_euler = self.alto, (0, 0, 0)

    def poner(self, anim, i):
        f, M = self.f, self.M
        if anim == 'die':
            return self._caer(i)
        self._sentar()
        M.en_pie()
        guardia = LANZA if self.lanza else ARCO
        if anim == 'walk':
            t = i / 8
            M.pose(mount.paso(t))
            s = math.sin(4 * math.pi * t - .9)      # el cuerpo cede un poco después que la silla
            p = dict(guardia, lean=guardia['lean'] + .05 + .035 * s, blow=.22 + .06 * s)
            f.pose(p)
        elif anim == 'attack' and i:
            M.pose(self._empuje(i))
            f.pose((LANZADA if self.lanza else FLECHAZO)[i])
        else:
            M.pose(mount.reposo())
            f.pose(guardia)
        suelta = not self.lanza and anim == 'attack' and i
        M.riendas_a(None if suelta else f.bone['handL' if self.lanza else 'handR'].matrix_world.translation)

    def _empuje(self, i):
        """El caballo acompaña el golpe: se recoge y luego carga el peso delante."""
        p = mount.reposo()
        k = (0, .3, .7, 1, -1, -1, -.4, -.1)[i] * (1 if self.lanza else .35)
        p.update(sube=-.010 * abs(k), cuello=-.07 * k, cabeza=.05 * k, cola=.12 * abs(k))
        if self.lanza and i in (2, 3):
            p['patas'] = dict(p['patas'], DI=(-.05, .045 * k, .7 * k))
        return p

    def _caer(self, i):
        f, M = self.f, self.M
        q = (.16, .40, .60, .82, .96, 1.0)[i]
        self._sentar()
        guardia = dict(LANZA if self.lanza else ARCO)
        M.caer(q, lado=1, centro=(-.16 if self.lanza else -.18, .02), giro=.10)
        if i < 3:
            # Todavía en la silla: se vence hacia atrás y abre los brazos.
            k = (.35, .75, 1)[i]
            golpe = dict(guardia, L=(.55, -.45, .05), R=(-.60, -.30, .0), lean=-.32, twist=.2, head=(-.25, .2), blow=.0)
            f.pose(mezcla(guardia, golpe, k))
        else:
            # Despedido por encima del lomo; lo que sigue es la caída de a pie.
            j = i - 3
            f.girth, f.root.parent = None, self.root
            f.root.location = ((.33, .38, .39)[j] - (0 if self.lanza else .05), (.06, .02, .0)[j], (.26, .05, .0)[j])
            f.root.rotation_euler = (0, 0, (.25, .10, .06)[j])
            f.pose('die', (.66, .86, 1.0)[j])
        M.riendas_a()


def generate(unit_type, dirs=None, anims=None):
    def montar():
        J = Jinete(unit_type)
        return J.root, J.poner
    return tirada(unit_type, montar, ANIMS, (W, H, OX, OY), dirs, anims)
