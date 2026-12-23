"""Piezas de modelado por código, comunes a todos los modelos (sin ficheros ni descargas)."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def _obj(name, bm, mat, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat is not None:
        o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None):
    """Una caja de tamaño `size` (x, y, z) centrada en `loc`."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = _obj(name, bm, mat, parent)
    o.location, o.rotation_euler = loc, rot
    return o


def cyl(name, r1, r2, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, segs=10, smooth=True, base=False):
    """Un cono truncado a lo largo de Z. Con `base`, el origen en la base y no en el centro."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if base:
        bmesh.ops.translate(bm, vec=(0, 0, depth / 2), verts=bm.verts)
    o = _obj(name, bm, mat, parent, smooth)
    o.location, o.rotation_euler = loc, rot
    return o


def ball(name, r, loc=(0, 0, 0), scale=(1, 1, 1), mat=None, parent=None, subdiv=2, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    o = _obj(name, bm, mat, parent, smooth=True)
    o.location, o.rotation_euler = loc, rot
    return o


def segment(name, a, b, r1, r2=None, mat=None, parent=None, segs=8):
    """Un cilindro de `a` a `b` (coordenadas del padre)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = cyl(name, r1, r2 if r2 is not None else r1, d.length, mat=mat, parent=parent, segs=segs)
    o.location = (a + b) / 2
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return o


def prism(name, pts, z0, z1, mat=None, parent=None):
    """Un prisma vertical sobre el polígono `pts` (x, y), de z0 a z1."""
    bm = bmesh.new()
    bot = [bm.verts.new((x, y, z0)) for x, y in pts]
    top = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([bot[i], bot[j], top[j], top[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, parent)


def wall(name, p0, p1, thick, heights, mat=None, parent=None, z0=0.0):
    """Un muro recto de p0 a p1 (x, y), con su borde superior dado por `heights` (alturas
    repartidas por igual a lo largo del muro): uniforme para un muro entero, irregular para una ruina."""
    p0, p1 = Vector((*p0, 0)), Vector((*p1, 0))
    d = (p1 - p0)
    n = Vector((-d.y, d.x, 0)).normalized() * (thick / 2)
    k = len(heights)
    bm = bmesh.new()
    rows = []
    for i, h in enumerate(heights):
        t = i / (k - 1)
        c = p0 + d * t
        rows.append([bm.verts.new(c - n + Vector((0, 0, z0))), bm.verts.new(c + n + Vector((0, 0, z0))),
                     bm.verts.new(c + n + Vector((0, 0, h))), bm.verts.new(c - n + Vector((0, 0, h)))])
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    for i in range(k - 1):
        a, b = rows[i], rows[i + 1]
        for q in range(4):
            r = (q + 1) % 4
            bm.faces.new([a[q], a[r], b[r], b[q]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, parent)


def mesh_from(name, verts, faces, mat=None, parent=None, smooth=False):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, parent, smooth)


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if parent is not None:
        o.parent = parent
    return o


def lumpy(name, r, loc, scale, mat, parent, seed, amount=0.25, subdiv=3, freq=3.0):
    """Una bola deformada por un ruido determinista (la masa de una copa o un arbusto)."""
    import random
    rnd = random.Random(seed)
    phases = [(rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)) for _ in range(4)]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    for v in bm.verts:
        p = v.co.normalized()
        k = 0.0
        for i, (a, b, c) in enumerate(phases):
            f = freq * (1 + i * 0.7)
            k += math.sin(p.x * f + a) * math.sin(p.y * f + b) * math.sin(p.z * f + c) / (1 + i)
        v.co = v.co * (1 + amount * k)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    o = _obj(name, bm, mat, parent, smooth=True)
    o.location = loc
    return o


def apply_matrix(o, m):
    o.matrix_world = Matrix(m) @ o.matrix_world
