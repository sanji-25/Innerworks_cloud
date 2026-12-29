"""Bake an original watch bezel once in Blender Cycles. Run from shorts."""
import bpy,math
from math import sin,cos,pi
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=12
s.cycles.use_denoising=False
s.render.resolution_x=s.render.resolution_y=400
s.render.resolution_percentage=100
s.render.film_transparent=True
s.render.image_settings.color_mode='RGBA'
s.world=bpy.data.worlds.new('Sky')
s.world.color=(.4,.52,.7)
def material(name,color,metal):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=.29
    return m
gold=material('Brass',(.95,.48,.095),.78)
ink=material('Midnight',(.009,.029,.064),.28)
jade=material('Enamel',(.02,.42,.42),.54)
def finish(mat):
    obj=bpy.context.object
    obj.data.materials.append(mat)
    bevel=obj.modifiers.new('Edge','BEVEL')
    bevel.width=.008
    bevel.segments=2
for radius,z,mat in [(1,0,gold),(.93,.024,ink),(.66,.031,jade),(.61,.04,ink),(.12,.06,gold)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=radius,depth=.08,location=(0,0,z))
    finish(mat)
for radius,tube in [(.966,.044),(.91,.019),(.64,.016),(.32,.016)]:
    bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=tube,location=(0,0,.09))
    finish(gold)
for i in range(60):
    a=i*pi/30
    major=i%5==0
    bpy.ops.mesh.primitive_cube_add(size=1,location=(.79*sin(a),.79*cos(a),.104),rotation=(0,0,-a))
    bpy.context.object.dimensions=(.061 if major else .016,.17 if major else .054,.052)
    finish(gold)
for x,y,z,energy,color in [(-2,2,3,260,(1,.81,.55)),(2,-1,2,140,(.49,.82,1))]:
    bpy.ops.object.light_add(type='AREA',location=(x,y,z))
    l=bpy.context.object.data
    l.energy=energy
    l.color=color
    l.size=3
bpy.ops.object.camera_add(location=(0,0,5))
s.camera=bpy.context.object
s.camera.data.type='ORTHO'
s.camera.data.ortho_scale=2.08
s.render.filepath=str(Path('.cache/dial.png').resolve())
bpy.ops.render.render(write_still=True)
