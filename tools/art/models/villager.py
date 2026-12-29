"""El aldeano (`img.unit.VILLAGER.<dir>.<anim>.<i>`): una figura sencilla, algo cabezona para
que se lea pequeña, con túnica (la zona del color del jugador), piel, pelo, polainas y, al
trabajar, un hacha. Diseño propio; referencia: la ropa de trabajo mediterránea antigua.

El esqueleto es una jerarquía de articulaciones (empties) hecha por código; cada pieza rígida
cuelga de su articulación y cada fotograma es una pose. Tras posar, la figura se apoya en el
suelo (el punto más bajo del cuerpo a z = 0), así el ancla queda siempre en los pies.

El modelo mira a -Y; su derecha es -X. Una rotación negativa en X lleva un miembro hacia delante.
"""
import math

import bpy
from mathutils import Vector

import scene as S
from models import common as C

DIRS = ['s', 'sw', 'w', 'nw', 'n']
ANIMS = {'idle': 1, 'walk': 8, 'carry': 8, 'work': 8, 'die': 6}

HIP = 0.34      # altura de la cadera
TH, SH = 0.165, 0.15   # muslo y espinilla
UA, FA = 0.12, 0.105   # brazo y antebrazo
SHOULDER_X = 0.092


def _mats():
    return {
        'skin': S.material('skin', '#c8946c', rough=0.75),
        'hair': S.material('hair', '#4a3424', noise=('#3a281a', 0.5), noise_scale=60),
        'wrap': S.material('wrap', '#6d5540', noise=('#5a4433', 0.5), noise_scale=80),
        'belt': S.material('belt', '#4e3624'),
        'shoe': S.material('shoe', '#3f2c1e'),
        'tunic': S.mask_material(),
        'wood': S.material('wood', '#8a6640', noise=('#6e5030', 0.5), noise_scale=80),
        'metal': S.material('metal', '#a3a8ab', rough=0.45),
        'bark': S.material('bark', '#5a4128', noise=('#43301e', 0.6), noise_scale=60),
        'cut': S.material('cut', '#c4a374'),
    }


class Rig:
    def __init__(self):
        M = _mats()
        E = C.empty
        self.root = E('root')
        self.fall = E('fall', parent=self.root)
        self.pelvis = E('pelvis', (0, 0, HIP), self.fall)
        self.spine = E('spine', (0, 0, 0.02), self.pelvis)
        self.neck = E('neck', (0, 0, 0.205), self.spine)
        self.sh, self.el, self.hand, self.hip, self.knee, self.ankle = {}, {}, {}, {}, {}, {}
        self.body = []
        B = self.body.append
        for s, k in ((1, 'L'), (-1, 'R')):
            self.sh[k] = E('sh' + k, (s * SHOULDER_X, 0, 0.185), self.spine)
            self.sh[k].rotation_mode = 'YXZ'
            self.el[k] = E('el' + k, (0, 0, -UA), self.sh[k])
            self.hand[k] = E('hand' + k, (0, 0, -FA), self.el[k])
            self.hip[k] = E('hip' + k, (s * 0.045, 0, 0), self.pelvis)
            self.hip[k].rotation_mode = 'YXZ'
            self.knee[k] = E('knee' + k, (0, 0, -TH), self.hip[k])
            self.ankle[k] = E('ankle' + k, (0, 0, -SH), self.knee[k])
            # Las piernas: muslo de piel, espinilla con polainas, pie.
            B(C.segment('thigh' + k, (0, 0, 0), (0, 0, -TH), 0.031, 0.026, M['skin'], self.hip[k]))
            B(C.ball('kneeb' + k, 0.026, mat=M['skin'], parent=self.knee[k], subdiv=1))
            B(C.segment('shin' + k, (0, 0, 0), (0, 0, -SH + 0.01), 0.027, 0.021, M['wrap'], self.knee[k]))
            B(C.box('foot' + k, (0.046, 0.08, 0.026), (0, -0.017, -0.008), mat=M['shoe'], parent=self.ankle[k]))
            # Los brazos: hombro con manga, brazo y antebrazo de piel, mano.
            B(C.ball('sleeve' + k, 0.036, (0, 0, -0.012), (1, 1, 1.1), M['tunic'], self.sh[k], subdiv=2))
            B(C.segment('upper' + k, (0, 0, -0.02), (0, 0, -UA), 0.024, 0.021, M['skin'], self.sh[k]))
            B(C.ball('elb' + k, 0.021, mat=M['skin'], parent=self.el[k], subdiv=1))
            B(C.segment('fore' + k, (0, 0, 0), (0, 0, -FA), 0.021, 0.018, M['skin'], self.el[k]))
            B(C.ball('handb' + k, 0.024, mat=M['skin'], parent=self.hand[k], subdiv=1))
        # La túnica: falda acampanada (cuelga de la cadera) y cuerpo (del tronco), y el cinturón.
        B(C.cyl('skirt', 0.104, 0.074, 0.18, (0, 0, -0.15), mat=M['tunic'], parent=self.pelvis, segs=14, base=True))
        self.body[-1].scale = (1, 0.86, 1)
        B(C.cyl('belt', 0.078, 0.078, 0.026, (0, 0, 0.012), mat=M['belt'], parent=self.pelvis, segs=14))
        self.body[-1].scale = (1, 0.82, 1)
        B(C.cyl('torso', 0.074, 0.088, 0.2, (0, 0, -0.01), mat=M['tunic'], parent=self.spine, segs=14, base=True))
        self.body[-1].scale = (1, 0.72, 1)
        B(C.ball('chest', 0.088, (0, 0, 0.18), (1, 0.72, 0.42), M['tunic'], self.spine))
        # La cabeza, grande: cara de piel, nariz, pelo por detrás y arriba.
        B(C.segment('neckb', (0, 0, -0.02), (0, 0, 0.04), 0.026, mat=M['skin'], parent=self.neck))
        B(C.ball('head', 0.086, (0, 0, 0.088), (0.94, 1, 1.04), M['skin'], self.neck, subdiv=3))
        B(C.ball('nose', 0.016, (0, -0.083, 0.08), mat=M['skin'], parent=self.neck, subdiv=1))
        B(C.ball('hair', 0.088, (0, 0.02, 0.108), (0.99, 0.97, 0.9), M['hair'], self.neck, subdiv=3))
        B(C.ball('fringe', 0.06, (0, -0.045, 0.15), (1.25, 0.7, 0.5), M['hair'], self.neck, subdiv=2))
        # El hacha, en la mano derecha; el mango sale de la mano hacia delante (β = 0,5 rad).
        self.grip = E('grip', parent=self.hand['R'])
        self.grip.rotation_euler = (-0.5, 0, 0)
        self.axe = [
            C.segment('haft', (0, 0, 0.05), (0, 0, -0.27), 0.012, mat=M['wood'], parent=self.grip, segs=6),
            C.box('blade', (0.014, 0.085, 0.075), (0, -0.045, -0.245), mat=M['metal'], parent=self.grip),
            C.box('poll', (0.022, 0.03, 0.032), (0, 0.008, -0.24), mat=M['metal'], parent=self.grip),
        ]
        # El tronco al hombro derecho.
        self.log = [
            C.segment('log', (-0.1, -0.2, 0.205), (-0.1, 0.19, 0.25), 0.034, mat=M['bark'], parent=self.spine, segs=8),
            C.segment('logcut', (-0.1, -0.203, 0.2047), (-0.1, -0.199, 0.2052), 0.03, mat=M['cut'], parent=self.spine, segs=8),
        ]

    def props(self, axe, log):
        for o in self.axe:
            o.hide_render = not axe
        for o in self.log:
            o.hide_render = not log

    def pose(self, p):
        """Aplica una pose (diccionario de articulación → (rx, ry, rz)) y apoya la figura en el suelo."""
        joints = {'fall': self.fall, 'pelvis': self.pelvis, 'spine': self.spine, 'neck': self.neck}
        for k in 'LR':
            joints['sh' + k], joints['el' + k], joints['hip' + k] = self.sh[k], self.el[k], self.hip[k]
            joints['knee' + k], joints['ankle' + k] = self.knee[k], self.ankle[k]
        for name, o in joints.items():
            o.rotation_euler = p.get(name, (0, 0, 0))
        self.fall.location = (0, p.get('shift', 0), 0)
        bpy.context.view_layer.update()
        low = min((o.matrix_world @ Vector(c)).z for o in self.body for c in o.bound_box)
        self.fall.location.z = -low
        bpy.context.view_layer.update()


def _r(x=0.0, y=0.0, z=0.0):
    return (x, y, z)


def _legs_walk(t, p, stride=0.48):
    for k, sgn in (('L', -1), ('R', 1)):
        swing = sgn * stride * math.sin(t)
        # La rodilla se dobla en el paso de la pierna que avanza.
        fwd = max(0.0, math.cos(t)) if k == 'L' else max(0.0, -math.cos(t))
        knee = 0.08 + 0.85 * fwd ** 1.5
        p['hip' + k] = _r(swing)
        p['knee' + k] = _r(knee)
        p['ankle' + k] = _r(-(swing + knee) * 0.75)
    return p


def pose_of(anim, i):
    p = {}
    if anim == 'idle':
        p.update(shL=_r(0.05, -0.1), shR=_r(0.05, 0.1), elL=_r(-0.2), elR=_r(-0.2),
                 hipL=_r(0, -0.05), hipR=_r(0, 0.05), kneeL=_r(0.05), kneeR=_r(0.05), spine=_r(-0.03))
        return p
    if anim in ('walk', 'carry'):
        t = i / 8 * 2 * math.pi
        _legs_walk(t, p)
        arm = 0.45 * math.sin(t)
        p['shL'] = _r(arm, -0.08)
        p['elL'] = _r(-0.25 - 0.25 * max(0.0, -math.sin(t)))
        p['spine'] = _r(-0.07, 0, 0.12 * math.sin(t))
        p['pelvis'] = _r(0, 0, -0.1 * math.sin(t))
        if anim == 'walk':
            p['shR'] = _r(-arm, 0.08)
            p['elR'] = _r(-0.25 - 0.25 * max(0.0, math.sin(t)))
        else:
            # El brazo derecho sujeta el tronco sobre el hombro; el paso, algo más corto.
            p['shR'] = _r(-0.5, 0.05)
            p['elR'] = _r(-2.2)
            p['spine'] = _r(-0.1, 0.06, 0.06 * math.sin(t))
            _legs_walk(t, p, stride=0.4)
        return p
    if anim == 'work':
        # El hachazo: subir despacio (1-5), bajar de golpe (6-7), el impacto en 0.
        arm = [-0.75, -1.0, -1.6, -2.3, -2.8, -3.0, -2.0, -1.0][i]
        elbow = [-0.2, -0.3, -0.55, -0.7, -0.75, -0.7, -0.45, -0.25][i]
        lean = [-0.38, -0.3, -0.15, -0.02, 0.06, 0.08, -0.1, -0.3][i]
        p.update(shL=_r(arm + 0.15, 0.32), shR=_r(arm, -0.32), elL=_r(elbow - 0.1), elR=_r(elbow),
                 spine=_r(lean), neck=_r(-lean * 0.5),
                 hipL=_r(-0.32 - lean * 0.3, -0.06), hipR=_r(0.22, 0.06), kneeL=_r(0.3 - lean * 0.3), kneeR=_r(0.2),
                 ankleL=_r(0.02), ankleR=_r(-0.4))
        return p
    if anim == 'die':
        # Se le doblan las rodillas, se va de bruces y queda tendido (el último fotograma es el cadáver).
        fall = [0.12, 0.38, 0.8, 1.2, 1.48, 1.57][i]
        knee = [0.45, 0.95, 0.8, 0.45, 0.2, 0.12][i]
        thigh = [-0.3, -0.7, -0.65, -0.4, -0.2, -0.12][i]
        arms = [-0.6, -1.4, -2.1, -2.5, -2.7, -2.75][i]
        p.update(fall=_r(fall), hipL=_r(thigh, -0.08), hipR=_r(thigh + 0.15, 0.1), kneeL=_r(knee), kneeR=_r(knee * 0.7),
                 ankleL=_r(-0.2), ankleR=_r(-0.2), shL=_r(arms, -0.5), shR=_r(arms + 0.3, 0.55),
                 elL=_r(-0.4), elR=_r(-0.3), spine=_r([-0.15, -0.25, -0.1, 0.0, 0.05, 0.05][i]),
                 neck=_r([-0.2, -0.3, -0.2, -0.1, 0.0, 0.05][i]))
        # Cae de bruces; los pies resbalan hacia atrás, así el cadáver queda centrado en su casilla.
        p['shift'] = [0.0, 0.03, 0.09, 0.17, 0.25, 0.28][i]
        return p
    raise ValueError(anim)


def generate(dirs=None, anims=None):
    import pack
    W, H, OX, OY = 224, 184, 100, 124
    S.reset()
    S.setup(W, H, OX, OY)
    rig = Rig()
    frames = []
    rows = []
    for d in dirs or DIRS:
        for anim, n in ANIMS.items():
            if anims and anim not in anims:
                continue
            row = []
            for i in range(n):
                rig.props(axe=(anim == 'work'), log=(anim == 'carry'))
                rig.pose(pose_of(anim, i))
                S.face(rig.root, d)
                color = S.render_color()
                mask = S.render_mask(color)
                shadow = S.render_shadow()
                flip = None
                if d in S.MIRROR:
                    S.face(rig.root, S.MIRROR[d])
                    flip = S.render_shadow()
                name = f'img.unit.VILLAGER.{d}.{anim}.{i}'
                frames.append(pack.Frame(name, (OX, OY), color, mask, shadow, flip))
                row.append(name)
            rows.append(row)
    sheet = [[(n, False) for n in r] for r in rows]
    # Las direcciones en espejo, como las pinta el cliente: color espejado y shadowFlip sin espejar.
    for r in rows:
        if r[0].split('.')[3] in S.MIRROR:
            sheet.append([(n, True) for n in r])
    return frames, sheet
