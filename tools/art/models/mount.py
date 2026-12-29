"""Las monturas: un caballo (o una mula) con esqueleto, arreos y barda, hecho por código.

`root` no lleva escala: de él cuelga `caida` (que tiende al animal, `caer`) y de ella `cuerpo`, con la escala.
La PIEL es una sola malla: lomo, cuello, cabeza y patas se levantan como tubos sobre las articulaciones y se
funden con un remallado por vóxeles, así no se ven las juntas; se rehace en cada pose. Los arreos y el pelo son
piezas rígidas que cuelgan de su articulación, con un tono por pieza como las de `kit.py`.
Diseño propio; referencia: los caballos, las sillas y las bardas de escamas de la Antigüedad tardía.

El modelo mira a -Y, su izquierda es +X y pisa z = 0. Medidas en tiles: la cruz a 0,60 (el aldeano mide 0,74).

Uso:
    M = Montura(tipo='guerra', arreo='barda')     # tipos: PELAJES; arreos: '', 'silla', 'manta', 'barda', 'tiro'
    M.pose(paso(2 / 8))                            # o reposo(); las patas, por cinemática inversa
    jinete.parent = M.asiento                      # ver abajo
    S.face(M.root, 'sw')

El anclaje `asiento`: un empty hijo de `tronco` (sube y baja con el paso), en el punto donde se apoya la figura:
(0, 0.02, 0.645), encima de la silla (0,66 con la barda). Está sin girar: -Y es el frente del caballo y Z, arriba. A esa altura el
caballo mide 0,145 a cada lado (0,17 con la barda): las rodillas van a |x| ≈ 0,17, por delante y por debajo del asiento, y
los pies, a |x| ≈ 0,18 y z ≈ -0,30. `rienda` es otro empty, donde iría la mano que lleva las riendas.
Para una figura de `figure.py`: `M.montar(fig)`, y tras cada pose `M.riendas_a(mano)`. `escala` puede ser (x, y, z).
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import scene as S
from models import common as C
from models import kit
from models.kit import UP, _g, _mix, _node, _ramp

# ── Materiales y piezas ──


def rico(name, dark, light, grain=30.0, grain_amt=0.22, ao=0.2, dist=0.12, rough=0.9, metal=0.0, mask=False, white=None):
    """Como `kit.rich`, para cosas que se mueven: el grano va en coordenadas del objeto (no se desliza al andar) y la
    oclusión es de corto alcance. Con `white`, un tono de más de 0,75 es la mancha blanca del pelaje."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Specular IOR Level'].default_value = 0.5 if metal else 0.12
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'tint'
    pos = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    a, b = S.hex_rgb(dark) + (1,), S.hex_rgb(light) + (1,)
    if white:
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = 0, a
        e[1].position, e[1].color = 1, S.hex_rgb(white) + (1,)
        for q, c in ((0.6, b), (0.78, b), (0.86, S.hex_rgb(white) + (1,))):
            e.new(q).color = c
        nt.links.new(at.outputs['Fac'], ramp.inputs[0])
        col = ramp.outputs[0]
    else:
        col = _ramp(nt, at.outputs['Fac'], [(0, a), (1, b)])
    noise = _node(nt, 'ShaderNodeTexNoise', Scale=grain, Detail=4.0)
    nt.links.new(pos, noise.inputs['Vector'])
    col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, noise.outputs[0], [(0.3, _g(1 - grain_amt)), (0.7, _g(1.0))]))
    occ = _node(nt, 'ShaderNodeAmbientOcclusion', Distance=dist)
    col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, occ.outputs['AO'], [(0.2, _g(ao * 2)), (0.9, _g(1.0))]))
    nt.links.new(col, p.inputs['Base Color'])
    if mask:
        m['eo_mask'] = True
    return m


# Pelajes: crines y cabos, capa, y de qué tamaño y porte es la bestia.
PELAJES = {
    'guerra': dict(dark='#2c211a', light='#80644c', hair=('#1c1410', '#3a2a20')),
    'ligero': dict(dark='#4a2c18', light='#b27a45', hair=('#d3b27a', '#ead2a0')),
    'mula': dict(dark='#4a4038', light='#968574', hair=('#2e2620', '#4c4037')),
}


def materiales(pelaje='guerra'):
    q = PELAJES[pelaje]
    return {
        'piel': rico('piel', q['dark'], q['light'], grain=14, grain_amt=0.16, ao=0.24, rough=0.62, white='#eadfca'),
        'pelo': rico('pelo', *q['hair'], grain=60),
        'casco': rico('casco', '#2b221b', '#4b3d30'),
        'ojo': rico('ojo', '#120c08', '#120c08', rough=0.25),
        'cuero': rico('cuero', '#4a2c18', '#7a4c2a', rough=0.7),
        'cueroD': rico('cueroD', '#2a1a10', '#3a2616', rough=0.8),
        'escama': rico('escama', '#5f676e', '#aeb6ba', grain_amt=0.15, ao=0.08, rough=0.68, metal=0.1),
        'bronce': rico('bronce', '#5a4326', '#b3884a', grain_amt=0.18, ao=0.08, rough=0.62, metal=0.1),
        'fieltro': rico('fieltro', '#b9a67e', '#d9c9a2', grain_amt=0.16),
        'laton': rico('laton', '#a87b2c', '#e0b654', rough=0.4, metal=0.2),
        'iron': rico('iron', '#4b4e52', '#7f8488', rough=0.45, metal=0.2),
        'cloth': rico('cloth', '#bcbcbc', '#d8d8d8', grain_amt=0.1, ao=0.25, mask=True),
        'cream': rico('cream', '#cdb98c', '#efe2bf', grain_amt=0.12),
        'timber': rico('timber', '#4c3320', '#74512f', grain=24),
        'plank': rico('plank', '#74502f', '#b98b54', grain=24),
        'hide': rico('hide', '#5a3b25', '#b48e62', grain=7, grain_amt=0.5),
        'sack': rico('sack', '#a98c5c', '#d8c08c'),
        'clay': rico('clay', '#a35531', '#cf7f4c'),
        'rope': rico('rope', '#8d7446', '#c0a266', grain=60),
        'dark': rico('dark', '#1d140d', '#2a1d13'),
        'skin': rico('skin', '#b98058', '#cf9c74', grain_amt=0.08),
        'hair': rico('hair', '#33231a', '#4a3424'),
    }


class Piezas(kit.Kit):
    """El acumulador de `kit.Kit`, que vuelca sus mallas colgadas de una articulación y con estos materiales."""

    def __init__(self, seed=1, m=1.0):
        super().__init__(seed, m)

    def volcar(self, mats, parent, suave=()):
        out = []
        for name, (vs, fs, ts) in self.data.items():
            me = bpy.data.meshes.new(name)
            me.from_pydata([tuple(v) for v in vs], [], fs)
            me.attributes.new('tint', 'FLOAT', 'FACE').data.foreach_set('value', ts)
            me.materials.append(mats[name])
            if name in suave:
                me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            o = bpy.data.objects.new('mt_' + name, me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = parent
            out.append(o)
        self.data = {}
        return out

    def tubo(self, mat, anillos, segs=12, tint=None):
        """Un tubo cerrado sobre anillos (x, y, z, rx, rn): `rx`, medio ancho; `rn`, medio grueso en el plano YZ."""
        self.add(mat, *_tubo(anillos, segs), tint=tint)

    def tira(self, mat, pts, ancho, eje=(1, 0, 0), alza=0.0, tint=None):
        """Una cinta por `pts`, de ancho `ancho` según `eje`."""
        e = Vector(eje).normalized() * ancho / 2
        vs = []
        for q in pts:
            vs += [Vector(q) - e, Vector(q) + e]
        self.add(mat, vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], tint=tint)


def _tubo(anillos, segs):
    vs, fs = [], []
    P = [Vector(a[:3]) for a in anillos]
    n = len(P)
    for i, a in enumerate(anillos):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        ex = Vector((1, 0, 0))
        ex = (ex - t * ex.dot(t)).normalized()
        en = t.cross(ex)
        for k in range(segs):
            w = 2 * math.pi * k / segs
            vs.append(P[i] + ex * (math.cos(w) * a[3]) + en * (math.sin(w) * a[4]))
    for i in range(n - 1):
        for k in range(segs):
            j = (k + 1) % segs
            fs.append((i * segs + k, i * segs + j, (i + 1) * segs + j, (i + 1) * segs + k))
    fs += [tuple(range(segs))[::-1], tuple(range((n - 1) * segs, n * segs))]
    return vs, fs


def suelo(objs):
    """La altura del punto más bajo de unas mallas, en el mundo."""
    bpy.context.view_layer.update()
    low = 1e9
    for o in objs:
        n = len(o.data.vertices)
        co = np.empty(n * 3)
        o.data.vertices.foreach_get('co', co)
        m = np.array(o.matrix_world)
        low = min(low, float((co.reshape(n, 3) @ m[2, :3]).min() + m[2, 3]))
    return low


# ── La forma ──

# El tronco, de la cola al pecho: y, centro z, medio ancho, medio alto.
TRONCO = [(.335, .515, .032, .035), (.305, .505, .092, .085), (.24, .500, .134, .118), (.16, .496, .136, .120), (.06, .482, .130, .118),
          (-.04, .472, .136, .126), (-.12, .474, .135, .132), (-.19, .480, .128, .134), (-.25, .478, .102, .112), (-.295, .475, .052, .06)]
CRUZ = Vector((0, -.165, .535))     # de donde sale el cuello
# En coordenadas del cuello (origen en la cruz) y de la cabeza (origen en la nuca).
CUELLO = [(.03, -.055, .076, .125), (-.035, .02, .068, .112), (-.09, .105, .054, .086), (-.135, .185, .046, .068), (-.162, .25, .042, .054)]
NUCA = Vector((0, -.168, .268))
CABEZA = [(.02, .012, .036, .036), (-.018, -.012, .047, .054), (-.055, -.052, .046, .056), (-.092, -.10, .035, .044),
          (-.126, -.146, .031, .036), (-.150, -.182, .033, .035), (-.163, -.203, .022, .024)]
# Las patas: arranque (y, z), menudillo en reposo, tramos, hacia dónde dobla la articulación (+1, atrás).
DELANTE = dict(x=.076, piv=(-.175, .425), pie=(-.18, .078), l=(.19, .172), dobla=-1)
DETRAS = dict(x=.080, piv=(.175, .395), pie=(.268, .078), l=(.185, .172), dobla=1)
PATAS = {'DI': (DELANTE, 1), 'DD': (DELANTE, -1), 'TI': (DETRAS, 1), 'TD': (DETRAS, -1)}


def reposo():
    """Quieto: apoyado en las cuatro, con una pata trasera descansada."""
    return {'cuello': 0.06, 'cabeza': 0.0, 'cola': 0.0, 'patas': {'DI': (-.035, 0, 0), 'DD': (.025, 0, 0), 'TI': (.03, 0, 0), 'TD': (-.055, .012, .35)}}


def paso(t, zancada=0.27, alza=0.08):
    """El trote: las patas van en diagonal. `t`, la fase del ciclo (0 a 1)."""
    patas = {}
    for k, f in (('DI', 0), ('TD', 0), ('DD', .5), ('TI', .5)):
        u = (t + f) % 1
        if u < .5:      # en el suelo, de delante atrás
            patas[k] = (zancada * (u * 2 - .5), 0, 0)
        else:           # en el aire, hacia delante
            v = (u - .5) * 2
            patas[k] = (zancada * (.5 - v), alza * math.sin(math.pi * v) * (1 if k[0] == 'D' else .75), .9 * math.sin(math.pi * v))
    s = math.sin(4 * math.pi * t)
    return {'sube': -.006 + .011 * s, 'cuello': -.04 + .035 * s, 'cabeza': .04 - .02 * s, 'cola': .42 + .08 * math.sin(2 * math.pi * t), 'patas': patas}


class Montura:
    def __init__(self, tipo='guerra', arreo='silla', escala=1.0, mats=None):
        self.tipo, self.arreo = tipo, arreo
        self.mats = M = mats or materiales(tipo)
        E = C.empty
        self.root = E('montura')
        self.escala = tuple(escala) if hasattr(escala, '__len__') else (escala,) * 3
        self.caida = E('caida', parent=self.root)
        self.cuerpo = E('cuerpo', parent=self.caida)
        self.cuerpo.scale = self.escala
        self._soga = []
        self.kc = .84 if tipo == 'mula' else 1.0      # el largo del cuello
        self.tronco = E('tronco', parent=self.cuerpo)
        self.cuello = E('cuello', CRUZ, self.tronco)
        self.cabeza = E('cabeza', NUCA * self.kc, self.cuello)
        self.cola = E('cola', (0, .33, .545), self.tronco)
        self.asiento = E('asiento', (0, .02, .66 if arreo == 'barda' else .645), self.tronco)
        self.rienda = E('rienda', (0, -.17, .745), self.tronco)
        self.cascos = {k: E('casco' + k, parent=self.cuerpo) for k in PATAS}
        self.piel = None
        self._pelo()
        for k in PATAS:
            P = Piezas(7)
            P.lathe('casco', [(.036, -.038), (.026, .004)], segs=10)
            P.volcar(M, self.cascos[k])
        {'': lambda: None, 'silla': self._silla, 'manta': self._manta, 'barda': self._barda, 'tiro': self._tiro}[arreo]()
        self.pose(reposo())
        if arreo not in ('', 'tiro'):
            self.riendas_a()

    # ── El pelo y la cabeza ──

    def _pelo(self):
        mula, M = self.tipo == 'mula', self.mats
        P = Piezas(3)
        rnd = P.rnd
        # La cola: mechones que caen del maslo.
        for i in range(9):
            a = i * 2.4
            ox, oy = .02 * math.cos(a), .016 * math.sin(a)
            k = rnd.uniform(.85, 1.05) * (.8 if mula else 1)
            P.tubo('pelo', [(ox * .5, .0 + oy * .4, .0, .014, .014), (ox * 1.2, .055 + oy, -.02, .02, .02), (ox * 1.7, .085 + oy * 1.5, -.11 * k, .022, .024),
                            (ox * 1.7, .078 + oy * 1.6, -.22 * k, .018, .02), (ox * 1.2, .065 + oy * 1.2, -.32 * k, .005, .006)], 6)
        P.volcar(M, self.cola, suave=('pelo',))
        # La crin: mechones de la cresta a los dos lados, más largos a la izquierda.
        if self.arreo != 'barda':
            n = 11
            for i in range(n):
                t = i / (n - 1)
                y, z = .045 - .2 * t + .07 * t * t, .085 + .21 * t
                y, z = y + .012, z - .008
                if mula:
                    y, z = y * self.kc, z * self.kc
                    P.tubo('pelo', [(0, y + .02, z - .02, .012, .02), (0, y + .045, z + .018, .008, .012)], 6)
                    continue
                for s, largo in ((1, 1.0), (-1, .7)):
                    l = largo * rnd.uniform(.85, 1.15) * (.13 - .03 * t)
                    x = .012 * s
                    P.tubo('pelo', [(x, y + .024, z + .012, .012, .022), (x + s * .046, y + .016, z - .012, .013, .026),
                                    (x + s * .066, y + .010, z - .06, .011, .024), (x + s * .070, y + .004, z - .06 - l * .6, .004, .008)], 6, tint=.45 + .2 * (i % 2))
            P.volcar(M, self.cuello, suave=('pelo',))
        # Las orejas, los ojos, los ollares y el copete.
        oreja = .105 if mula else .062
        for s in (-1, 1):
            a = Vector((s * .024, .012, .03))
            b = a + Vector((s * (.022 if mula else .012), .012, oreja))
            P.bar('piel', a, (a + b) / 2, .016, 6, r2=.018, tint=.42)
            P.bar('piel', (a + b) / 2, b, .018, 6, r2=.003, tint=.36)
            P.blob('ojo', .0125, (s * .043, -.05, -.030))
            P.blob('ojo', .008, (s * .024, -.171, -.178))
        if not mula and self.arreo != 'barda':
            for s in (-1, 0, 1):
                P.tubo('pelo', [(s * .008, .01, .045, .010, .012), (s * .013, -.03, .035, .012, .01), (s * .014, -.064, -.012, .004, .005)], 6)
        P.volcar(M, self.cabeza, suave=('ojo',))

    # ── La pose ──

    def pose(self, p):
        if self.tipo == 'mula':      # lleva la cabeza baja, a la altura del tiro
            p = {**p, 'cuello': p.get('cuello', 0) + .36, 'cabeza': p.get('cabeza', 0) - .22}
        self.tronco.location.z = p.get('sube', 0)
        self.cuello.rotation_euler.x = p.get('cuello', 0)
        self.cabeza.rotation_euler.x = p.get('cabeza', 0)
        self.cola.rotation_euler.x = p.get('cola', 0)
        tr = Matrix.Translation((0, 0, p.get('sube', 0)))
        cu = tr @ Matrix.Translation(CRUZ) @ Matrix.Rotation(p.get('cuello', 0), 4, 'X')
        ca = cu @ Matrix.Translation(NUCA * self.kc) @ Matrix.Rotation(p.get('cabeza', 0), 4, 'X')
        vs, fs = [], []

        def junta(anillos, mat, segs=16):
            v, f = _tubo([(0, *a) if len(a) == 4 else a for a in anillos], segs)
            base = len(vs)
            vs.extend(mat @ q for q in v)
            fs.extend(tuple(base + i for i in q) for q in f)
        junta(TRONCO, tr, 20)
        fino = {'ligero': .95, 'mula': 1.1}.get(self.tipo, 1.05)
        junta([(y * self.kc, z * self.kc, a * fino, b * fino) for y, z, a, b in CUELLO], cu)
        junta(CABEZA, ca)
        # La quijada, que da el perfil.
        for s in (-1, 1):
            junta([(s * .02, -.005, -.05, .02, .03), (s * .022, -.03, -.085, .022, .03), (s * .016, -.07, -.125, .016, .02)], ca, 8)
        I = Matrix.Identity(4)
        for k, (q, s) in PATAS.items():
            dy, dz, giro = p['patas'][k]
            x = s * q['x']
            A = Vector((q['piv'][0], q['piv'][1] + p.get('sube', 0)))
            B = Vector((q['pie'][0] + dy, q['pie'][1] + dz))
            l1, l2 = q['l']
            d = B - A
            if d.length > (l1 + l2) * .995:
                B = A + d * ((l1 + l2) * .995 / d.length)
                d = B - A
            c = (l1 * l1 - l2 * l2 + d.length_squared) / (2 * d.length)
            h = math.sqrt(max(0, l1 * l1 - c * c))
            u = d.normalized()
            R = A + u * c + Vector((-u.y, u.x)) * h * q['dobla']     # la rodilla o el corvejón
            m1, m2 = A.lerp(R, .5), R.lerp(B, .5)
            # La cuartilla y el casco siguen al menudillo; en el aire, la punta mira abajo y atrás.
            e = Matrix.Rotation(giro * (1 if q is DELANTE else .8), 2) @ Vector((-.016, -.04))
            K = B + e
            if q is DELANTE:
                junta([(x * .9, A.x + .02, A.y + .09, .042, .062), (x, A.x, A.y, .047, .060), (x, m1.x, m1.y, .035, .042), (x, *A.lerp(R, .85), .0275, .031),
                       (x, *R, .0285, .031), (x, *R.lerp(B, .22), .0225, .025), (x, *m2, .0205, .0225), (x, *B, .025, .0275), (x, *K, .0235, .025)], I, 12)
            else:
                junta([(x * .8, A.x + .045, A.y + .10, .055, .092), (x, A.x + .02, A.y + .02, .056, .085), (x, *A.lerp(R, .33), .044, .058), (x, *A.lerp(R, .72), .030, .036),
                       (x, *R, .028, .034), (x, *R.lerp(B, .22), .0235, .027), (x, *m2, .021, .0235), (x, *B, .025, .0275), (x, *K, .0235, .025)], I, 12)
            o = self.cascos[k]
            o.location = (x, K.x, K.y)
            o.rotation_euler = (giro * (1 if q is DELANTE else .8), 0, 0)
        self._remallar(vs, fs, ca)
        bpy.context.view_layer.update()

    def _remallar(self, vs, fs, ca):
        me = bpy.data.meshes.new('piel0')
        me.from_pydata([tuple(v) for v in vs], [], fs)
        o = bpy.data.objects.new('piel0', me)
        bpy.context.scene.collection.objects.link(o)
        r = o.modifiers.new('r', 'REMESH')
        r.mode, r.voxel_size = 'VOXEL', .0085
        s = o.modifiers.new('s', 'SMOOTH')
        s.factor, s.iterations = .5, 5
        bpy.context.view_layer.update()
        out = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        n = len(out.vertices)
        co = np.empty(n * 3)
        out.vertices.foreach_get('co', co)
        co = co.reshape(n, 3)

        def rampa(a, b, q):
            return np.clip((q - a) / (b - a), 0, 1)
        # La capa: el lomo algo más claro que el vientre, los cabos y el hocico oscuros.
        t = .42 + .18 * rampa(.36, .6, co[:, 2])
        t *= .12 + .88 * rampa(.15, .34, co[:, 2])
        q = np.array(ca.inverted())
        h = co @ q[:3, :3].T + q[:3, 3]
        baja = -h[:, 1] * .66 - h[:, 2] * .75        # a lo largo de la cara
        cara = (h[:, 1] < .03) & (baja > -.04) & (np.abs(h[:, 0]) < .06) & (h[:, 2] > -.23)
        t = np.where(cara, t * (1 - .8 * rampa(.17, .24, baja)), t)
        if self.tipo == 'mula':
            t = np.where(cara & (baja > .2), .7, t)
        else:
            # El lucero y dos calces blancos.
            frente = -h[:, 1] * .75 + h[:, 2] * .66
            t = np.where(cara & (np.abs(h[:, 0]) < .017) & (frente > .012) & (baja > .035) & (baja < .20), 1, t)
            t = np.where((co[:, 2] < .115) & (co[:, 1] > .08), 1, t)
        out.attributes.new('tint', 'FLOAT', 'POINT').data.foreach_set('value', t)
        out.polygons.foreach_set('use_smooth', [True] * len(out.polygons))
        out.materials.clear()
        out.materials.append(self.mats['piel'])
        if self.piel is None:
            self.piel = bpy.data.objects.new('piel', out)
            bpy.context.scene.collection.objects.link(self.piel)
            self.piel.parent = self.cuerpo
        else:
            old, self.piel.data = self.piel.data, out
            bpy.data.meshes.remove(old)

    # ── La caída ──

    def caer(self, q, lado=1, centro=(0, 0), giro=0.0):
        """Se le doblan las patas y se tiende sobre el costado. `q`, de 0 a 1; `lado`, hacia dónde cae el lomo (+1, su
        izquierda); `centro`, dónde queda el centro del cuerpo tendido, y `giro`, cuánto se tuerce al caer."""
        r = q * q * (3 - 2 * q)
        dobla = min(1.0, q * 2.2)
        self.caida.location = (0, 0, 0)
        self.caida.rotation_euler = (0, 0, 0)
        self.pose({'sube': -.13 * dobla * (1 - .7 * r), 'cuello': .30 * dobla + .30 * r, 'cabeza': -.25 * r, 'cola': .35 * r, 'patas': {
            'DI': (-.10 * r - .02, .10 * dobla, 1.2 * dobla), 'DD': (.07 * r, .05 * r, .9 * r), 'TI': (-.13 * r, .07 * r, .7 * r), 'TD': (.03 * r, .02 * r, .3 * r)}})
        fi = lado * 1.47 * r
        self.caida.rotation_euler = (0, fi, giro * r)
        medio = .33 * self.escala[2]
        d = Matrix.Rotation(giro * r, 2) @ Vector((-math.sin(fi) * medio, 0))
        self.caida.location = (centro[0] * r + d.x, centro[1] * r + d.y, 0)
        self.caida.location.z = -suelo([self.piel, *(h for c in self.cascos.values() for h in c.children)]) + .012 * r
        bpy.context.view_layer.update()

    def en_pie(self):
        """Deshace la caída."""
        self.caida.location = self.caida.rotation_euler = (0, 0, 0)

    # ── Los arreos ──

    @staticmethod
    def lomo(y, s, off=0.0, cae=1.75):
        """Un punto sobre el tronco: `y`, a lo largo; `s`, la distancia desde el espinazo hacia un lado (con signo). Lo que
        pasa de `cae` radianes deja el cuerpo y cuelga a plomo."""
        for a, b in zip(TRONCO, TRONCO[1:]):
            if b[0] <= y <= a[0]:
                k = (a[0] - y) / (a[0] - b[0])
                zc, rx, rz = (a[i] + (b[i] - a[i]) * k for i in (1, 2, 3))
                break
        else:
            zc, rx, rz = (TRONCO[0] if y > 0 else TRONCO[-1])[1:]
        rx, rz = rx + off, rz + off
        r = (rx + rz) / 2
        w = abs(s) / r
        g = 1 if s >= 0 else -1
        if w <= cae - .18:
            return Vector((g * rx * math.sin(w), y, zc + rz * math.cos(w)))
        w0 = cae - .18
        return Vector((g * (rx * math.sin(min(w0, math.pi / 2)) + .05 * (w - w0) * r), y, zc + rz * math.cos(w0) - (w - w0) * r))

    def _pano(self, P, mat, y0, y1, largo, off, ny=10, ns=24, borde=None, cae=1.45, tint=None):
        """Un paño echado sobre el lomo. `borde(t)`: cuánto se alarga o acorta la caída a lo largo de y."""
        grid = []
        for i in range(ny + 1):
            y = y0 + (y1 - y0) * i / ny
            l = largo * (borde(i / ny) if borde else 1)
            grid.append([self.lomo(y, l * (2 * k / ns - 1), off, cae) for k in range(ns + 1)])
        vs = [v for r in grid for v in r]
        w = ns + 1
        P.add(mat, vs, [(i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k) for i in range(ny) for k in range(ns)], tint=tint)
        return grid

    def _ribete(self, P, mat, grid, ancho=.02, off=.004):
        """Un ribete por el borde de un paño."""
        n, w = len(grid), len(grid[0])
        for k0, dk in ((0, 1), (w - 1, -1)):
            g = 1 if k0 else -1
            P.add(mat, [q + Vector((g * off, 0, z)) for r in grid for q, z in ((r[k0], -.004), (r[k0], ancho))],
                  [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)], tint=.6)
        for r, dy in ((grid[0], -1), (grid[-1], 1)):
            vs = []
            for q in r:
                c = Vector((q.x, 0, q.z - .47))
                o = c.normalized() * off if q.z > .42 else Vector((math.copysign(off, q.x), 0, 0))
                vs += [q + o + Vector((0, dy * .003, 0)), q + o - Vector((0, dy * ancho, 0))]
            P.add(mat, vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(w - 1)], tint=.6)

    def _montar_silla(self, P, off):
        """La silla de madera y cuero, con arzón delante y detrás, y la cincha."""
        self._pano(P, 'cuero', -.075, .125, .115, off + .012, 6, 12, cae=3)
        for y, alto, incl in ((-.085, .058, -.02), (.125, .066, .03)):
            n = 8
            pts = [self.lomo(y, .10 * (2 * i / n - 1), off + .02, 3) for i in range(n + 1)]
            top = [q + Vector((0, incl, alto * (1 - (2 * i / n - 1) ** 2) ** .5)) for i, q in enumerate(pts)]
            for d in (0, .018):
                P.add('cuero', [q + Vector((0, d, 0)) for r in zip(pts, top) for q in r], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], tint=.35)
            for a, b in zip(top, top[1:]):
                P.bar('laton', a + Vector((0, .009, 0)), b + Vector((0, .009, 0)), .0095, 6, tint=.6)

    def _correa(self, P, y0, y1, z0, z1, mat='cuero', ancho=.024, colgantes=0, w=.142):
        """Una correa horizontal que rodea el pecho (y1 < 0) o la grupa, de costado a costado, con colgantes."""
        n = 16
        pts = []
        for i in range(n + 1):
            a = math.pi * i / n
            k = math.sin(a)
            pts.append(Vector((w * math.cos(a), y0 + (y1 - y0) * k ** .8, z0 + (z1 - z0) * k)))
        P.add(mat, [q + Vector((0, 0, h)) for q in pts for h in (-ancho / 2, ancho / 2)],
              [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], tint=.5)
        for i in range(1, n) if colgantes else ():
            if i % colgantes == 0:
                q = pts[i] * 1
                P.blob('laton', .0125, q + Vector((0, math.copysign(.006, y1), -.012)), tint=.8)
                P.tubo('cream', [(q.x, q.y, q.z - .02, .008, .008), (q.x, q.y, q.z - .06, .013, .013), (q.x, q.y, q.z - .066, .003, .003)], 6)

    def _bridas(self, P, metal='laton', riendas=True):
        """La cabezada, en coordenadas de la cabeza."""
        u = Vector((0, -.66, -.75))
        n = Vector((0, -.75, .66))
        for along, rx, rn, c in ((.065, .050, .058, 0), (.165, .0365, .042, 0)):
            o = u * along + n * c
            pts = [o + Vector((rx * math.cos(a), 0, 0)) + n * (rn * math.sin(a)) for a in [2 * math.pi * i / 14 for i in range(15)]]
            for a, b in zip(pts, pts[1:]):
                P.beam('cueroD', a, b, .014, tint=.3)
        for s in (-1, 1):
            P.beam('cueroD', Vector((s * .049, 0, 0)) + u * .06, Vector((s * .037, 0, 0)) + u * .165, .013, tint=.3)
            P.blob(metal, .012, Vector((s * .040, 0, 0)) + u * .168 - n * .01, tint=.8)

    def riendas_a(self, mano=None):
        """Lleva las riendas de la boca a `mano` (coordenadas del mundo, con la pose ya puesta) o, sin ella, las deja
        anudadas sobre la cruz. Cuelgan del cuello."""
        for o in self._soga:
            bpy.data.objects.remove(o)
        bpy.context.view_layer.update()
        fin = Vector((0, .015, .165)) if mano is None else self.cuello.matrix_world.inverted() @ Vector(mano)
        P = Piezas(14)
        for s in (-1, 1):
            a = NUCA * self.kc + Vector((s * .04, -.108, -.135))
            b = fin + Vector((s * .010, 0, 0))
            pts = [a]
            for i in range(1, 6):       # una comba suave, por fuera del cuello
                t = i / 5
                pts.append(a.lerp(b, t) + Vector((s * .085 * math.sin(math.pi * t) ** .8, 0, -.03 * math.sin(math.pi * t))))
            for q, r in zip(pts, pts[1:]):
                P.bar('cueroD', q, r, .0065, 5, tint=.6)
        self._soga = P.volcar(self.mats, self.cuello)

    def montar(self, fig, girth=None, alto=.045):
        """Sienta una `figure.Figure` a su tamaño, sin heredar la escala del caballo. `alto`: la cadera sobre la silla."""
        e = C.empty('sentado', parent=self.asiento)
        e.scale = [1 / q for q in self.escala]
        fig.mount(e, (0, 0, alto), girth if girth is not None else self.medio_ancho())
        return fig

    def medio_ancho(self):
        """El medio ancho del animal, con lo que lleva puesto, a la altura de la pierna."""
        return self.escala[0] * (.180 if self.arreo == 'barda' else .148)

    def _silla(self):
        """Silla sobre una manta del color del dueño, con pretal."""
        P = Piezas(11)
        g = self._pano(P, 'cloth', -.14, .24, .245, .010, borde=lambda t: 1 + .06 * math.sin(math.pi * t))
        self._ribete(P, 'cream', g)
        self._montar_silla(P, .012)
        self._correa(P, -.12, -.306, .50, .47, colgantes=4)
        self._correa(P, .20, .335, .53, .47)
        P.volcar(self.mats, self.tronco)
        self._bridas(P)
        P.volcar(self.mats, self.cabeza)

    def _manta(self):
        """El arreo del jinete de la estepa: manta larga hasta la grupa, con flecos, y correas con colgantes."""
        P = Piezas(12)
        g = self._pano(P, 'fieltro', -.15, .285, .27, .010, ny=14, borde=lambda t: .86 + .30 * t)
        self._ribete(P, 'cloth', g, .032)
        # Los flecos del borde de abajo.
        for k0, s in ((0, -1), (-1, 1)):
            for i in range(len(g) - 1):
                for f in (.25, .75):
                    q = g[i][k0].lerp(g[i + 1][k0], f)
                    P.box('cream', (.012, .017, .034), q + Vector((s * .004, 0, -.016)))
        # Una greca de rombos claros en la caída de atrás.
        for s in (-1, 1):
            for y in (.17, .245):
                q = self.lomo(y, s * .175, .017, 1.45)
                P.box('cuero', (.006, .034, .034), q, math.pi / 4, axis='X', tint=.4)
        self._montar_silla(P, .012)
        self._correa(P, -.12, -.308, .50, .47, colgantes=2)
        self._correa(P, .24, .345, .52, .46, colgantes=3)
        P.volcar(self.mats, self.tronco)
        self._bridas(P)
        P.volcar(self.mats, self.cabeza)

    # ── La barda ──

    @staticmethod
    def _vuelta(z, off=0.0, n=44, hueco=0.0):
        """El contorno de la barda a la altura `z`: lados rectos y extremos redondos. Devuelve [(punto, normal)]."""
        k = 1.0 if z <= .49 else math.sqrt(max(0.0, 1 - ((z - .49) / .142) ** 2))
        vuelo = max(0.0, .47 - z) * .11
        w = .151 * k + vuelo + off
        yd, yt = -.175, .205
        ld, lt = .138 * k + vuelo + off, .145 * k + vuelo + off
        largo = [yt - yd, math.pi * (w + lt) / 2, yt - yd, math.pi * (w + ld) / 2]
        tot = sum(largo)
        out = []
        for i in range(n):
            s = tot * (i + hueco) / n % tot
            if s < largo[0]:
                p, q = (w, yd + s), (1, 0)
            elif s < largo[0] + largo[1]:
                a = math.pi * (s - largo[0]) / largo[1]
                p, q = (w * math.cos(a), yt + lt * math.sin(a)), (math.cos(a) / max(w, .01), math.sin(a) / max(lt, .01))
            elif s < largo[0] + largo[1] + largo[2]:
                p, q = (-w, yt - (s - largo[0] - largo[1])), (-1, 0)
            else:
                a = math.pi * (s - largo[0] - largo[1] - largo[2]) / largo[3]
                p, q = (-w * math.cos(a), yd - ld * math.sin(a)), (-math.cos(a) / max(w, .01), -math.sin(a) / max(ld, .01))
            out.append((Vector((*p, z)), Vector((*q, 0)).normalized()))
        return out

    def _placa(self, P, mat, a, b, c, d, n, vuelo, punta=.28, tint=None):
        """Una escama: (a, b) arriba, (c, d) abajo, con la punta redonda y despegada del cuerpo."""
        baja = (c + d) / 2 - (a + b) / 2
        o = n * vuelo
        P.add(mat, [a, b, b.lerp(d, 1 - punta) + o * .7, d.lerp(c, .28) + o, c.lerp(d, .28) + o, a.lerp(c, 1 - punta) + o * .7], [(0, 1, 2, 3, 4, 5)], tint=tint)

    def _barda(self):
        """La barda de escamas del catafracto: gualdrapa, cuello y testera. El faldón y la manta, del color del dueño."""
        P = Piezas(21)
        rnd = P.rnd
        # El forro de cuero, que tapa lo que quede entre escamas.
        zs = [.628, .60, .56, .49, .42, .34, .265]
        n = 44
        vs = [p for z in zs for p, _ in self._vuelta(z, -.007, n)]
        P.add('cueroD', vs, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(zs) - 1) for k in range(n)] + [tuple(range(n))], tint=.3)
        # Las escamas, de abajo arriba y al tresbolillo.
        filas = [.622, .600, .570, .535, .498, .461, .424, .387, .350, .318]
        n = 34
        for j, z in enumerate(filas):
            z1 = z - .046
            A, B = self._vuelta(z, .001, 2 * n), self._vuelta(z1, .003, 2 * n)
            for i in range(n):
                k = 2 * i + j % 2
                a, b = A[k % (2 * n)][0], A[(k + 2) % (2 * n)][0]
                c, d = B[k % (2 * n)][0], B[(k + 2) % (2 * n)][0]
                m = A[(k + 1) % (2 * n)][1]
                self._placa(P, 'cloth' if j == 6 else 'laton' if j in (5, 7) else 'bronce', a, b, c, d, m, .012, tint=rnd.uniform(.2, .95))
        # El faldón: lengüetas del color del dueño bajo un galón de latón.
        n = 30
        for z, m, off in ((.283, 'laton', .010), ):
            A, B = self._vuelta(z + .008, off, 60), self._vuelta(z - .010, off, 60)
            for i in range(60):
                j = (i + 1) % 60
                P.add(m, [A[i][0], A[j][0], B[j][0], B[i][0]], [(0, 1, 2, 3)], tint=.5)
        A, B = self._vuelta(.282, .006, 2 * n), self._vuelta(.195, .014, 2 * n)
        for i in range(n):
            a, b, c, d = A[2 * i][0], A[(2 * i + 2) % (2 * n)][0], B[2 * i][0], B[(2 * i + 2) % (2 * n)][0]
            c, d = c.lerp(d, .08), d.lerp(c, .08)
            self._placa(P, 'cloth', a, b, c, d, A[2 * i + 1][1], .004, .2)
        # La manta, encima de las escamas, y la silla.
        g = self._pano(P, 'cloth', -.13, .25, .25, .047, cae=1.5)
        self._ribete(P, 'laton', g, .02)
        for s in (-1, 1):
            for y in (.19,):
                P.box('laton', (.006, .046, .046), self.lomo(y, s * .19, .055, 1.5), math.pi / 4, axis='X', tint=.7)
        self._montar_silla(P, .044)
        P.volcar(self.mats, self.tronco)
        # La loriga del cuello: aros de escamas, abiertos por la garganta.
        N = [Vector((0, a[0], a[1])) for a in CUELLO]

        def en(t, w, off):
            i = min(int(t * 4), 3)
            f = t * 4 - i
            c = N[i].lerp(N[i + 1], f)
            u = (N[i + 1] - N[i]).normalized()
            nn = Vector((0, -u.z, u.y))     # hacia la garganta
            rx = CUELLO[i][2] + (CUELLO[i + 1][2] - CUELLO[i][2]) * f + off
            rn = CUELLO[i][3] + (CUELLO[i + 1][3] - CUELLO[i][3]) * f + off
            return c + Vector((1, 0, 0)) * rx * math.sin(w) - nn * rn * math.cos(w), (Vector((1, 0, 0)) * math.sin(w) - nn * math.cos(w)).normalized()
        W = 2.75
        for i in range(12):
            for k in range(12):
                w0, w1 = (-W + 2 * W * q / 12 for q in (k, k + 1))
                P.add('cueroD', [en(i / 12, w0, .004)[0], en(i / 12, w1, .004)[0], en((i + 1) / 12, w1, .004)[0], en((i + 1) / 12, w0, .004)[0]], [(0, 1, 2, 3)], tint=.3)
        for j in range(8):
            t = 1 - j * .118
            m = 12
            for k in range(m + j % 2):
                w0, w1 = (-W + 2 * W * (q - .5 * (j % 2)) / m for q in (k, k + 1))
                t1 = max(0, t - .175)
                (a, u), (b, _), (c, _), (d, _) = en(t, w0, .007), en(t, w1, .007), en(t1, w0, .010), en(t1, w1, .010)
                self._placa(P, 'cloth' if j == 7 else 'bronce', a, b, c, d, en(t, (w0 + w1) / 2, 0)[1], .012, tint=rnd.uniform(.2, .95))
        P.volcar(self.mats, self.cuello)
        # La testera: una chapa sobre la cara, con el nervio de latón, y un penacho del color del dueño.
        rows = []
        CA = CABEZA
        for i, f in ((0, .9), (1, 1.15), (2, 1.1), (3, 1.05), (4, .95), (5, .6)):
            y, z, rx, rn = CA[i]
            q = Vector((0, y, z))
            nn = Vector((0, -.77, .64))
            rows.append([q + Vector(((rx + .008) * math.sin(w), 0, 0)) + nn * (rn + .008) * math.cos(w) for w in [f * (2 * k / 8 - 1) for k in range(9)]])
        P.add('escama', [v for r in rows for v in r], [(i * 9 + k, i * 9 + k + 1, i * 9 + k + 10, i * 9 + k + 9) for i in range(5) for k in range(8)], tint=.7)
        for a, b in zip(rows, rows[1:]):
            P.beam('laton', a[4], b[4], .013, tint=.6)
        for e in (0, 8):
            for a, b in zip(rows, rows[1:]):
                P.beam('laton', a[e], b[e], .009, tint=.4)
        P.bar('laton', (0, -.02, .04), (0, -.02, .075), .012, 8)
        for i in range(5):
            f = i / 4 - .5
            for g in (-1, 0, 1):
                P.tubo('cloth', [(0, -.02 + f * .02, .07, .012, .012), (g * .022, .0 + f * .10, .135, .019, .018), (g * .038, .055 + f * .12, .165 - abs(f) * .03, .014, .014), (g * .045, .10 + f * .11, .135, .004, .004)], 6)
        self._bridas(P)
        P.volcar(self.mats, self.cabeza)

    def _tiro(self):
        """El arreo de tiro: collera, retranca y una manta corta del color del dueño."""
        P = Piezas(13)
        g = self._pano(P, 'cloth', -.05, .17, .20, .010)
        self._ribete(P, 'cream', g, .018)
        for i in range(16):
            a, b = (2 * math.pi * q / 16 for q in (i, i + 1))
            q, r = (Vector((.108 * math.sin(w), -.205 - .055 * math.cos(w) * -1, .50 + .135 * math.cos(w))) for w in (a, b))
            P.bar('cuero', q, r, .026, 7, tint=.4)
        self._correa(P, .12, .338, .50, .45)
        P.volcar(self.mats, self.tronco)
        self._bridas(P)
        P.volcar(self.mats, self.cabeza)


# ── El maniquí ──

def maniqui(montura, arma):
    """Un jinete PROVISIONAL, sentado en `montura.asiento`, para juzgar la escala: lo sustituirá la figura de `figure.py`.
    `arma`: 'lanza' (casco y escamas) u 'arco' (gorro y caftán). La ropa, del color del dueño."""
    M = montura.mats
    P = Piezas(31)
    rnd = P.rnd
    lanza = arma == 'lanza'
    ropa = 'cloth'
    # Las piernas, a horcajadas.
    ancho = .18 if lanza else .165
    for s in (-1, 1):
        cad, rod, tob = Vector((s * .05, 0, .03)), Vector((s * ancho, -.115, -.055)), Vector((s * (ancho + .008), -.075, -.225))
        P.bar('escama' if lanza else ropa, cad, rod, .045, 9, r2=.034, tint=.5)
        P.blob('escama' if lanza else ropa, .035, rod, tint=.7)
        P.bar('iron' if lanza else 'cuero', rod, tob, .031, 9, r2=.023, tint=.6)
        P.box('cueroD', (.042, .092, .03), tob + Vector((0, -.022, -.012)), tint=.5)
    # El tronco y la falda.
    P.lathe(ropa, [(.082, .0), (.076, .05), (.070, .085)], segs=14, tint=.4)
    P.lathe('cuero', [(.074, .078), (.074, .100)], segs=14, tint=.3)
    P.lathe('escama' if lanza else ropa, [(.070, .095), (.084, .17), (.088, .215), (.066, .25), (.034, .268)], segs=14, tint=.5)
    if lanza:
        for j in range(4):
            z, r = .245 - j * .036, (.080, .092, .091, .086)[j]
            for i in range(14):
                a, b = (2 * math.pi * (q + .5 * (j % 2)) / 14 for q in (i, i + 1))
                e = [Vector((math.cos(w) * r, math.sin(w) * r, z)) for w in (a, b)] + [Vector((math.cos(w) * (r + .002), math.sin(w) * (r + .002), z - .05)) for w in (a, b)]
                montura._placa(P, 'escama', *e, Vector((math.cos((a + b) / 2), math.sin((a + b) / 2), 0)), .01, tint=rnd.uniform(.25, .95))
        # Una capa corta, del color del dueño.
        w = 7
        vs = []
        for i, (z, r, k) in enumerate(((.262, .05, 1.5), (.20, .112, 1.25), (.10, .165, 1.1), (.0, .205, .98))):
            vs += [Vector((math.sin(k * (2 * q / w - 1)) * r, math.cos(k * (2 * q / w - 1)) * r + (.01 if q % 2 else 0) * i, z)) for q in range(w + 1)]
        P.add(ropa, vs, [(i * (w + 1) + q, i * (w + 1) + q + 1, (i + 1) * (w + 1) + q + 1, (i + 1) * (w + 1) + q) for i in range(3) for q in range(w)], tint=.6)
    # La cabeza.
    zc = .355
    P.bar('skin', (0, 0, .25), (0, -.004, .31), .028, 8)
    P.blob('skin', .073, (0, -.004, zc), 1.05, tint=.5)
    P.blob('skin', .013, (0, -.076, zc - .004))
    if lanza:
        P.lathe('iron', [(.084, zc + .008), (.083, zc + .035), (.062, zc + .085), (.02, zc + .13), (.005, zc + .155)], segs=14, tint=.75)
        P.lathe('laton', [(.087, zc + .004), (.087, zc + .024)], segs=14, tint=.5)
        P.box('laton', (.015, .012, .06), (0, -.082, zc - .012), tint=.5)
        for i in range(9):      # la cota de malla que cae del casco
            a, b = (math.pi * (-.12 + 1.24 * q / 9) for q in (i, i + 1))
            P.add('escama', [(math.cos(w) * r, math.sin(w) * r, z) for w, r, z in ((a, .083, zc + .01), (b, .083, zc + .01), (b, .092, zc - .085), (a, .092, zc - .085))], [(0, 1, 2, 3)], tint=.15 + .25 * (i % 2))
    else:
        P.blob('hair', .072, (0, .012, zc + .004), 1.05)
        P.lathe('cream', [(.082, zc + .012), (.086, zc + .032), (.080, zc + .046)], segs=14, tint=.4)
        P.lathe('cuero', [(.076, zc + .04), (.066, zc + .085), (.035, zc + .125)], segs=14, tint=.8)
        P.blob('cuero', .036, (0, .016, zc + .125), .9, tint=.7)
    # Los brazos.

    def brazo(s, codo, mano):
        h = Vector((s * .092, 0, .222))
        P.blob(ropa if not lanza else 'escama', .040, h, tint=.7)
        P.bar(ropa if not lanza else 'escama', h, codo, .032, 8, r2=.026, tint=.5)
        P.bar('cuero' if lanza else ropa, codo, mano, .026, 8, r2=.021, tint=.6)
        P.blob('skin', .024, mano)
    if lanza:
        d = Vector((-.03, -.42, .9)).normalized()
        mano = Vector((-.165, -.085, .12))
        brazo(-1, Vector((-.155, .02, .12)), mano)
        brazo(1, Vector((.135, -.03, .125)), Vector((.03, -.135, .105)))
        a, b = mano - d * .36, mano + d * .70
        P.bar('plank', a, b, .0125, 7, tint=.7)
        P.lathe('iron', [(.013, 0), (.024, .03), (.013, .075), (.002, .115)], segs=6, M=Matrix.Translation(b) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4(), tint=1)
        # El gallardete, que ondea hacia atrás.
        e = Vector((0, 1, 0))
        t, u = b - d * .02, b - d * .15
        P.add(ropa, [t, t + e * .09 + Vector((.018, 0, -.012)), t + e * .21 - d * .015 + Vector((-.01, 0, -.02)), t + e * .13 - d * .07 + Vector((.006, 0, -.012)),
                     u + e * .19 + d * .01 + Vector((-.01, 0, -.02)), u + e * .09 + Vector((.018, 0, -.012)), u], [(0, 1, 5, 6), (1, 3, 5), (1, 2, 3), (3, 4, 5)], tint=.8)
    else:
        mano = Vector((.10, -.225, .20))
        brazo(1, Vector((.13, -.10, .165)), mano)
        cuerda = Vector((-.035, -.105, .195))
        brazo(-1, Vector((-.165, .015, .165)), cuerda)
        # El arco recurvo, casi de pie y algo tendido hacia fuera.
        up = Vector((.30, -.02, 1)).normalized()
        fw = (mano - cuerda).normalized()
        perfil = [(-.25, .018), (-.215, -.052), (-.14, -.034), (-.055, .006), (0, -.006), (.055, .006), (.14, -.034), (.215, -.052), (.25, .018)]
        pts = [mano + up * u + fw * v for u, v in perfil]
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            P.bar('cream' if i in (3, 4) else 'cueroD', a, b, .016, 6, tint=.9)
        for e in (pts[1], pts[-2]):
            P.bar('cream', e, cuerda, .0055, 4, tint=1)
        P.bar('plank', cuerda, mano + fw * .09, .006, 5, tint=1)
        P.bar('iron', mano + fw * .09, mano + fw * .12, .012, 5, r2=.001, tint=1)
        # El carcaj, a la cadera derecha.
        a, b = Vector((-.115, .09, -.04)), Vector((-.10, .035, .10))
        P.bar('cuero', a, b, .032, 8, r2=.038, tint=.8)
        P.bar('laton', b - (b - a) * .1, b, .040, 8, tint=.5)
        for i in range(6):
            q = b + Vector((.02 * math.cos(i), .02 * math.sin(i), 0))
            P.bar('cream', q, q + (b - a).normalized() * rnd.uniform(.045, .065), .008, 5)
    return P.volcar(M, montura.asiento, suave=('skin', 'hair'))
