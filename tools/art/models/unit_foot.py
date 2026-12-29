"""Las unidades a pie (`img.unit.<TIPO>.<dir>.<anim>.<i>`, SPEC-UNIT-SPRITES §4.2 y §4.3) con las piezas de `figure.py`.

Cada tipo es un traje de `figure.OUTFITS` y una tabla de poses por animación. Los fotogramas de `work` y `attack`
siguen lo que el cliente espera: al trabajar, el impacto en el 0, subir en 1-5 y bajar en 6-7; al golpear, la guardia
en el 0, armar en 1-3, el golpe en 4-5 y recoger en 6-7. El último de `die` es el cadáver.
"""
import pack
import scene as S
from models import figure

SOURCE = 'tools/art/models/unit_foot.py'
DIRS = ['s', 'sw', 'w', 'nw', 'n']
PROP = 'C'
W, H, OX, OY = 400, 320, 170, 220

FIGHTER = {'idle': 1, 'walk': 8, 'attack': 8, 'die': 6}
FRAMES = {
    'VILLAGER': {'idle': 1, 'walk': 8, 'carry': 8, 'carry_stone': 8, 'work': 8, 'work_pick': 8, 'die': 6},
    'WARRIOR': FIGHTER, 'LEGIONARY': FIGHTER, 'BERSERKER': FIGHTER,
}
# El hachazo y el golpe de pico: 0, arriba; 1, abajo.
SWING = [1.0, 0.80, 0.40, 0.22, 0.08, 0.0, 0.42, 0.80]
# Mirando a s y a n el golpe va en la línea de la vista: ahí se cruza más, y la cabeza de la herramienta se gira en el
# mango lo justo para que enseñe el perfil. En las demás direcciones se ve de lado y no hace falta.
CROSS = {'s': 0.58, 'n': 0.95}
TOOL_TURN = {'s': -0.65, 'n': 0.65}


def _attack(f, i):
    """La guardia es el reposo; de ahí se arma, se golpea y se vuelve."""
    idle, back, hit = figure.POSES['idle'](f, 0), figure.POSES['attack'](f, 0.0), figure.POSES['attack'](f, 1.0)
    a, b, q = [(idle, idle, 0), (idle, back, 0.45), (idle, back, 0.85), (idle, back, 1.0),
               (back, hit, 0.72), (back, hit, 1.0), (hit, idle, 0.40), (hit, idle, 0.78)][i]
    return figure.blend(f, a, b, q)


class Unit:
    """Una unidad vestida. `loose` son las piezas que sólo salen en unas animaciones."""

    def __init__(self, unit_type):
        self.type = unit_type
        self.fig = f = figure.make(unit_type, PROP, **({'tool': None} if unit_type == 'VILLAGER' else {}))
        self.loose = {}
        if unit_type == 'VILLAGER':
            held = f.bone['heldR']
            f.axe(1.12)
            self.loose['axe'] = list(held.children)
            f.pick(1.12)
            self.loose['pick'] = [o for o in held.children if o not in self.loose['axe']]
            self.loose['log'] = f.log()
            self.loose['basket'] = f.basket()

    SHOWN = {'work': 'axe', 'work_pick': 'pick', 'carry': 'log', 'carry_stone': 'basket'}

    def pose(self, anim, i, d):
        f = self.fig
        f.cross = CROSS.get(d, 0.05)
        for name in ('axe', 'pick'):
            for o in self.loose.get(name, ()):
                o.rotation_euler.z = TOOL_TURN.get(d, 0.0)
        for name, parts in self.loose.items():
            for o in parts:
                o.hide_render = self.SHOWN.get(anim) != name
        if anim in ('walk', 'carry', 'carry_stone'):
            f.pose(anim, i / 8)
        elif anim == 'work':
            f.pose('work', SWING[i])
        elif anim == 'work_pick':
            f.pose('pick', SWING[i])
        elif anim == 'attack':
            f.pose(_attack(f, i))
        elif anim == 'die':
            f.pose('die', i / 5)
        else:
            f.pose('idle')


def _check(name, *passes):
    for a in passes:
        e = a[..., 3]
        if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
            print('AVISO: recorte cortado', name)


def generate(unit_type, dirs=None, anims=None):
    figure.stage(W, H, OX, OY)
    unit = Unit(unit_type)
    root = unit.fig.root
    shots, rows = {}, []
    order = [(d, a) for d in dirs or DIRS for a in FRAMES[unit_type] if not anims or a in anims]
    # Se genera por animación; el orden de salida es por dirección.
    for anim in dict.fromkeys(a for _, a in order):
        for i in range(FRAMES[unit_type][anim]):
            for d in dict.fromkeys(d for d, _ in order):
                unit.pose(anim, i, d)
                S.face(root, d)
                name = f'img.unit.{unit_type}.{d}.{anim}.{i}'
                color = S.render_color()
                mask, shadow, flip = S.render_mask(color), S.render_shadow(), None
                if d in S.MIRROR:
                    # El cliente espeja el color: la sombra ha de ser la del modelo reflejado (con el arma en la
                    # otra mano), no la del modelo girado, o la lanza y su sombra caen en lados distintos.
                    S.face(root, S.MIRROR[d])
                    root.scale.x = -1
                    flip = S.render_shadow()
                    root.scale.x = 1
                _check(name, color, shadow, *([flip] if flip is not None else []))
                shots[name] = pack.Frame(name, (OX, OY), color, mask, shadow, flip)
    for d, anim in order:
        rows.append([f'img.unit.{unit_type}.{d}.{anim}.{i}' for i in range(FRAMES[unit_type][anim])])
    sheet = [[(n, False) for n in r] for r in rows]
    # Las direcciones en espejo, como las pinta el cliente: el color espejado y su sombra sin espejar.
    sheet += [[(n, True) for n in r] for r in rows if r[0].split('.')[3] in S.MIRROR]
    return [shots[n] for r in rows for n in r], sheet
