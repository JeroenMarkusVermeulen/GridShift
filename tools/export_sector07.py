"""Run in Blender 4.5 with --background --python export_sector07.py -- path/to/GridShift-Sector07.blend.
Exports evaluated geometry and reversible hinges, with material sections and per-corner normals.
The original file is never saved or modified.
"""
import bpy
import numpy as np
from pathlib import Path
from collections import defaultdict
import hashlib, json, struct, sys, zlib
from mathutils import Matrix

project = Path(__file__).resolve().parents[1]
src = Path(sys.argv[sys.argv.index('--')+1]).resolve()
out = project/'game/Content/Sector07'
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
scene = bpy.context.scene
scene.frame_set(1)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
basis = np.array([[0,1,0],[1,0,0],[0,0,1]],dtype='f')
parts = defaultdict(list)
stats = {}
pivots = np.zeros((20,3), dtype='<f4')
for i,key in enumerate('ABCD'):
    pivots[i+12] = (basis @ np.array(bpy.data.objects[key+'  |  Lever axis'].matrix_world.translation))*100
for i in range(4):
    pivots[i+16] = [692 if i<2 else -692, -460 if i%2==0 else 460, 213]

def group(o):
    name=o.users_collection[0].name
    if name[0] in 'ABCD':
        return 'ABCD'.index(name[0]) + (12 if 'Lever axis' in o.parent.name else 8)
    if name.startswith('02'): return 0 if o.name.startswith('Deck') else 1
    if name.startswith('03'): return 2
    for axis,i in [('West',3),('East',4),('North',5),('South',6),('05',7)]:
        if name.startswith(axis): return i
    raise ValueError(name)
def material_id(m):
    if m.name.startswith('Signal'): return 24+'ABCD'.index(m.name[-1])
    return int(m.name[:2])
def array(collection, attr, columns, dtype='f'):
    data=np.empty((len(collection),columns),dtype=dtype)
    collection.foreach_get(attr,data.ravel())
    return data

for o in sorted(scene.objects,key=lambda t:t.name):
    if o.type!='MESH' or o.hide_render or o.name.startswith('Room haze'):continue
    part=group(o)
    eval_o=o.evaluated_get(deps)
    mesh=eval_o.data
    world=eval_o.matrix_world.copy()
    if 12<=part<=15:
        world=o.parent.matrix_world.inverted() @ world
    matrix=np.asarray(world,dtype='f')
    rot=basis @ matrix[:3,:3]
    assert np.linalg.det(rot)<0
    pos=(array(mesh.vertices,'co',3) @ rot.T + basis @ matrix[:3,3])*100
    loop_v=array(mesh.loops,'vertex_index',1,'i').ravel()
    tri=array(mesh.loop_triangles,'loops',3,'i')
    normals=array(mesh.corner_normals,'vector',3) @ np.linalg.inv(rot)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),.00001)
    uv_axis=np.argmax(np.abs(array(mesh.loop_triangles,'normal',3) @ rot.T),axis=1)
    matid=np.asarray([material_id(m) for m in mesh.materials])[array(mesh.loop_triangles,'material_index',1,'i').ravel()]
    ids=np.full(len(tri),part,dtype='i')
    ids[matid>=24]=8+matid[matid>=24]-24
    if o.name.startswith('Axial'):
        # Isolate just the ten rotor blades behind each guard, leaving its frame stationary.
        c=pos[loop_v[tri]].mean(axis=1)
        rotating=(np.abs(np.abs(c[:,0])-692)<12)&(matid==3)&(np.hypot(np.abs(c[:,1])-460,c[:,2]-213)<130)
        ids[rotating]=16+2*(c[rotating,0]<0)+(c[rotating,1]>0)
    for code in np.unique(ids*100+matid):
        sel=(ids*100+matid)==code
        sub,mat=divmod(int(code),100)
        corners=tri[sel].ravel()
        p=pos[loop_v[corners]].copy()
        if sub>=16: p-=pivots[sub]
        n=normals[corners]
        faces=np.repeat(uv_axis[sel],3)
        uv=np.column_stack([np.where(faces==0,p[:,1],p[:,0]),np.where(faces==2,p[:,1],-p[:,2])])/168.
        # 12 bytes for coordinates, signed unit normals, shade and fixed-point UVs.
        packed=np.empty((len(corners),20),dtype=np.uint8)
        packed[:,:12]=p.astype('<f4').view(np.uint8)
        packed[:,12:15]=np.rint(n*127).astype(np.int8).view(np.uint8)
        grime=.955+.044*np.sin(p[:,0]*.046+p[:,1]*.134)*np.cos(p[:,2]*.217)
        if sub<12 and mat in (1,2,3,4,7,8,11,12,13):
            grime*=.71+.29*np.clip(p[:,2]/32,0,1)
        packed[:,15]=np.rint(255*grime).astype(np.uint8)
        packed[:,16:]=np.rint(uv*4096).astype('<i2').view(np.uint8)
        parts[(sub,mat)].append(packed)
        stats[sub]=stats.get(sub,0)+int(sel.sum())
assert set(stats)==set(range(20)),stats
assert all(stats[i]==200 for i in range(16,20)),stats
assert all((8+i,24+i) in parts for i in range(4))
raw=bytearray(struct.pack('<II',len(parts),20))
raw.extend(pivots.tobytes())
vertices=0
for (part,mat),batches in sorted(parts.items()):
    verts,indices=np.unique(np.concatenate(batches).view('V20').ravel(),return_inverse=True)
    raw.extend(struct.pack('<IIII',part,mat,len(verts),indices.size))
    raw.extend(verts.tobytes())
    raw.extend(indices.astype('<u4').tobytes())
    vertices+=len(verts)
header=struct.pack('<4sII',b'GS07',len(raw),zlib.crc32(raw))
blob=header+zlib.compress(raw,6)
(out/'Hall.gsmesh').write_bytes(blob)
report=dict(source=src.name,sourceSha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            binarySha256=hashlib.sha256(blob).hexdigest(),parts=20,sections=len(parts),
            vertices=vertices,triangles=sum(stats.values()),trianglesPerPart=stats,
            pivotsCM=pivots[12:].round(3).tolist())
(project/'tools/sector07.json').write_text(json.dumps(report,indent=2)+'\n')
print(report,flush=True)

