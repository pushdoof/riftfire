"""Build the editable Riftfire armory in Blender 5 and export the game bundles.
Run from the repository with blender -b -t 4 --factory-startup --python-exit-code 1 -P tools/forge.py
An optional -- /path/to/Armory.blend also saves the editable model collection.
"""
import bpy, numpy as np, math, gzip, struct, sys
from pathlib import Path
from math import pi, sin, cos, tau
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
names='Vector Spark Nova Prism Furnace Firefly Cinder Solstice Drift Shiver Hail Icefall Dynamo Surge Thunder Zenith Briar Mantis Thorn Orchid Caldera Comet Quake Eclipse'.split()+['Katana','Spear','Mace','Bloody Hand','Sunpiercer','Stormfork','Glacier','Vesper','Cinderfall','Astral Choir','Engine Reactor','Cloudbreaker','Nightglass','Oni Cleaver','Temple Bell','Warden’s Judgment']
lines=['Core','Ember','Glacier','Arc','Bloom','Rift','Melee','Specials']
out=Path('meshes')
materials={}
def material(color,finish=6):
 key=(color,finish)
 if key in materials:return key
 m=bpy.data.materials.new({10:'Lumen',6:'Machined',17:'Ceramic',18:'Lens',1:'Grip'}[finish]+' · %06X'%color)
 m.use_nodes=True
 rgb=tuple(((color>>s&255)/255)**2.15 for s in (16,8,0))+(1,)
 m.diffuse_color=rgb
 b=m.node_tree.nodes.get('Principled BSDF')
 b.inputs['Base Color'].default_value=rgb
 b.inputs['Metallic'].default_value={6:.82,17:.35,18:.69}.get(finish,.04)
 b.inputs['Roughness'].default_value={6:.29,17:.24,18:.10}.get(finish,.57)
 if finish==10:
  b.inputs['Emission Color'].default_value=rgb
  b.inputs['Emission Strength'].default_value=3
 materials[key]=m
 return key
coal=material(0x182231,1);black=material(0x0b1420,1);metal=material(0x43526a)
silver=material(0xa7bed1);white=material(0xe4edf0,17);brass=material(0xd69247);edge=material(0xf5fcff,18)
ruby=material(0x8b1d3e,17)
def begin(i):
 global asset,parts,part,root,coll
 asset=i;parts={};part=0
 line=lines[min(i//4,7)]
 coll=bpy.data.collections.get(line)
 if not coll:
  coll=bpy.data.collections.new(line);sc.collection.children.link(coll)
 root=bpy.data.objects.new('%02d · '%i+names[i],None);coll.objects.link(root)
 root.empty_display_size=.075
 root.location=((i%4-1.5)*1.4,0,1.4*(5-i//4)) if i<24 else (((i-24)%8-3.5)*1.17,0,-1.86-2.4*((i-24)//8))
 if i<24:root.rotation_euler[2]=pi/2
def mesh(points,faces,c):
 vs,fs,cs=parts.setdefault(part,([],[],[]))
 idx=len(vs)
 vs.extend((x,-z,y) for x,y,z in points)
 fs.extend(tuple(idx+j for j in f) for f in faces)
 cs.extend([c]*len(faces))
def loft(rings,c,closed=False):
 n=len(rings[0]);l=len(rings)
 faces=[]
 if not closed:faces=[tuple(range(n-1,-1,-1)),tuple(range((l-1)*n,l*n))]
 for j in range(l if closed else l-1):
  for k in range(n):
   m=j*n;r=(j+1)%l*n;h=(k+1)%n
   faces.append((m+k,m+h,r+h,r+k))
 mesh([p for ring in rings for p in ring],faces,c)
def tube(a,b,r,c,R=None,n=12,hole=0):
 a=Vector(a);b=Vector(b);w=(b-a).normalized()
 u=w.orthogonal().normalized();v=w.cross(u)
 rays=[u*cos(i*tau/n)+v*sin(i*tau/n) for i in range(n)]
 pairs=[(a,r),(b,r if R is None else R)]
 if hole:pairs.extend([(b,hole),(a,hole)])
 loft([[p+x*d for d in rays] for p,x in pairs],c,bool(hole))
def Y(y,u,r,c,R=None,n=16,hole=0):tube((0,y,0),(0,u,0),r,c,R,n,hole)
def Z(z,u,r,c,x=0,y=0,R=None,n=16,hole=0):tube((x,y,z),(x,y,u),r,c,R,n,hole)
def box(x,y,z,w,h,d,c,t=0,slant=0):
 a=w/2;b=h/2;t=min(a*.96,b*.96,t)
 poly=[(-a,-b),(a,-b),(a,b),(-a,b)] if not t else [(-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t)]
 loft([[(x+u,y+v,z+side*d*.5+v*slant) for u,v in poly] for side in [-1,1]],c)
def panel(x,w,points,c):
 # A side plate described in lateral (forward, height) coordinates.
 area=sum(a*d-b*e for (a,b),(e,d) in zip(points,points[1:]+points[:1]))
 if area>0:points=points[::-1]
 loft([[(x+s*w/2,y,z) for z,y in points] for s in [-1,1]],c)
def bar(a,b,r,c,n=6):tube(a,b,r,c,n=n)
def jewel(x,y,z,w,h,c):
 tube((x,y-h/2,z),(x,y-h*.1,z),.0008,c,w,6)
 tube((x,y-h*.1,z),(x,y+h/2,z),w,c,.0008,6)
def read(arr,field,n=1,kind='f'):
 data=np.empty(len(arr)*n,dtype=kind)
 arr.foreach_get(field,data)
 return data.reshape((-1,n)) if n>1 else data
def section(i,part,v,n,c,m,fac=12000):
 if len(m)==0:return b''
 assert abs(v).max()*fac<32767,(i,abs(v).max())
 data=struct.pack('<4I',i,part,len(m),fac)
 data+=np.rint(v*fac).astype('<i2').reshape(len(m),9).T.copy().tobytes()
 data+=np.rint(c.clip(0,1)*255).astype('u1').T.copy().tobytes()
 data+=m.astype('u1').tobytes()
 data+=np.rint(n*124).clip(-124,124).astype('i1').reshape(len(m),9).T.copy().tobytes()
 return data+bytes((-len(data))%4)
def finish():
 dg=bpy.context.evaluated_depsgraph_get();objects=[]
 for pid,(vs,fs,cs) in parts.items():
  title=names[asset]+' · '+str(pid)
  if asset<24:title=names[asset]+' · '+['Frame','Magazine','Foregrip','Bolt','Charge','Inductor'][pid]
  me=bpy.data.meshes.new(title);me.from_pydata(vs,[],fs)
  mats=list(dict.fromkeys(cs))
  for key in mats:me.materials.append(materials[key])
  me.polygons.foreach_set('material_index',np.array([mats.index(k) for k in cs],dtype='i'))
  me.update()
  o=bpy.data.objects.new(title,me);coll.objects.link(o);o.parent=root
  o['section']=pid;o['weapon']=asset
  bevel=o.modifiers.new('Milled edges','BEVEL');bevel.width=.00145 if asset<24 else .00105
  bevel.segments=1;bevel.angle_limit=1.08;bevel.use_clamp_overlap=False
  bevel.harden_normals=True
  objects.append((pid,o,mats))
 dg.update()
 data=bytearray();total=0
 for pid,o,mats in objects:
  me=o.evaluated_get(dg).data;me.calc_loop_triangles();tr=me.loop_triangles
  ids=read(tr,'vertices',3,'i');corners=read(tr,'loops',3,'i')
  v=read(me.vertices,'co',3)[ids][:,:,[0,2,1]]*[1,1,-1]
  n=read(me.corner_normals,'vector',3)[corners][:,:,[0,2,1]]*[1,1,-1]
  m=read(tr,'material_index',1,'i')
  rgb=np.array([[(col>>s&255)/255 for s in (16,8,0)] for col,f in mats])[m]
  mode=np.array([f for col,f in mats])[m]
  data+=section(asset,pid,v,n,rgb,mode);total+=len(tr)
 print(names[asset],total,flush=True)
 return data
def write(name,data):
 b=gzip.compress(b'RFB1'+data,8,mtime=0)
 (out/(name+'.rfz')).write_bytes(b);print(name,len(b),flush=True)
def gun(i):
 global part
 begin(i)
 f,k=divmod(i,4)
 light=material([0x91f8ff,0xc4ff58,0xff9c47,0xd69aff,0xff804c,0x73ebff,0xd6a0ff,0x7effa3,0xff7698][k if not f else f+3],10)
 shell=material([0xd0dce0,0xb04720,0xbbe4f7,0x534783,0x317269,0x611d43][f],17)
 trim=[metal,brass,white,material(0xd6adfc),material(0xe0cb86),material(0xdc365d,17)][f]
 width=[.061,.052,.079,.059][k]
 tip=[.51,.35,.48,.73][k]
 # The upper tapers into the breech. Leave an open slot under the moving bolt.
 box(0,-.013,-.022,width*2,.117,.36,coal,.021)
 box(0,.033,-.023,width*2+.003,.063,.323,shell,.015)
 box(0,-.009,-.199,width*2+.004,.132,.023,metal,.024)
 box(0,.007,-.212,.086,.054,.009,black,.009)
 box(0,-.034,-.211,.049,.005,.006,trim)
 for s in [-1,1]:
  box(s*.049,.006,-.213,.007,.042,.006,trim)
  for j in range(2):Z(-.215,-.211,.005,silver,s*.036,-.048+j*.094,n=6)
 part=4
 for j in range(5):box((j-2)*.012,.009,-.218,.008,.021,.004,light)
 part=0
 # Open rear brace, varying in depth and profile by chassis.
 length=[.306,.245,.294,.337][k]
 for s in [-1,1]:
  x=s*(width-.018)
  bar((x,-.055,-.182),(x,-.068,-length),.012,metal,8)
  bar((x,-.032,-.174),(x,-.033,-length),.008,trim)
 box(0,-.089,-length,.094,.148,.03,coal,.012,.17)
 box(0,-.084,-length-.018,.083,.129,.01,black,.008,.17)
 for j in range(5):box(0,-.132+j*.022,-length-.026+.0037*j,.082,.006,.007,metal)
 # Inset grip, trigger loop and finger relief.
 box(0,-.137,-.096,.067,.183,.083,coal,.012,.26)
 box(0,-.219,-.116,.075,.023,.088,metal,.007)
 for j in range(6):box(0,-.10-j*.018,-.085-j*.0046,.073,.008,.083,black,.003)
 for s in [-1,1]:
  bar((.015*s,-.129,-.058),(.015*s,-.124,.023),.007,metal)
  bar((.015*s,-.124,.023),(.015*s,-.065,.028),.007,metal)
 bar((0,-.06,-.031),(0,-.1,-.019),.009,trim)
 # Lower grip on the scattergun runs on twin guide bars.
 guard=[.326,.239,.333,.376][k]
 box(0,-.004,(.109+guard)/2,.104,.099,guard-.109,metal,.019)
 box(0,.032,(.102+guard)/2,.112,.061,guard-.102,shell,.014)
 for s in [-1,1]:
  x=s*(width+.003)
  panel(x,.012,[(-.185,.042),(-.153,.062),(.033,.062),(.107,.009),(.046,-.025),(-.127,-.025),(-.185,-.005)],shell)
  panel(x+s*.007,.006,[(-.177,.011),(-.15,.031),(-.024,.031),(.002,.01),(-.021,-.001),(-.15,-.001)],black)
  box(x+s*.011,.015,-.091,.004,.007,.115,light,0,.9)
  for z in [-.158,.038,.122]:
   tube((x,-.012,z),(x+s*.012,-.012,z),.009,metal,n=8)
   tube((x+s*.012,-.012,z),(x+s*.015,-.012,z),.004,silver,n=6)
  for j in range(3+f%3):box(x+s*.009,.045,-.147+j*.016,.004,.014,.007,trim,0,-.52)
  box(s*.059,.021,(guard+.105)/2,.008,.042,guard-.113,black,.003)
  count=[6,4,5,7][k]
  for j in range(count):
   z=.13+(guard-.152)*j/(count-1)
   box(s*.064,.023,z,.008,.037,.012,trim,0,[-.22,.43,-.55,.19,.64,-.74][f])
  box(s*.061,-.012,(guard+.103)/2,.009,.005,guard-.125,light)
  # Line-specific cooling jackets and crests
  if f==0:
   box(x,-.045,.05,.009,.023,.134,trim,0,-.6)
   for j in range(4):box(x+s*.006,-.043,.022+.018*j,.005,.014,.009,white,0,.42)
  elif f==1:
   for j in range(3):
    y=-.03-.014*j
    Z(-.105+j*.031,.123,.009,brass,x,y,n=8)
    Z(.062,.084,.0105,light,x,y,n=8)
   for j in range(3):box(s*.04,.079+j*.008,.143+j*.026,.016,.039,.011,brass,0,.7)
  elif f==2:
   for j in range(3):
    u=.025+j*.044
    panel(x+s*.01,.013,[(u,-.044),(u+.044,.01),(u+.03,.032),(u-.049,.058)],white)
    bar((x+s*.018,-.04,u),(x+s*.018,.016,u+.038),.0035,light)
  elif f==3:
   for j in range(4):
    tube((x,-.019,.075),(x+s*.027,-.019,.075),.056-j*.011,[metal,trim,black,light][j],n=16,hole=.046-j*.011)
   for j in range(3):Z(-.164,.01,.0065,[metal,light,trim][j],x,-.034-j*.012,n=8)
  elif f==4:
   for j in range(3):
    z=.116-j*.048
    panel(x+s*.006,.014,[(z,.022),(z-.036,.006),(z-.14,-.071),(z-.054,-.045)],shell)
    bar((x+s*.015,.01,z-.02),(x+s*.015,-.052,z-.11),.0036,trim)
  else:
   for j in range(3):
    z=-.093+j*.057
    panel(x+s*.008,.012,[(z,-.011),(z+.037,-.011),(z+.117,-.091),(z+.01,-.048)],trim)
    bar((x+s*.015,-.019,z+.035),(x+s*.015,-.069,z+.091),.004,light)
 # Insertion axis and keyed base of the detachable magazine.
 part=1
 depth=[.204,.235,.158,.144][k]
 if k==2:
  for w,r,col in [(.157,.083,coal),(.17,.069,shell),(.181,.049,metal),(.185,.032,light),(.19,.021,black)]:
   tube((-w/2,-.138,.065),(w/2,-.138,.065),r,col,n=16)
  for j in range(12):
   a=j*tau/12
   bar((-.082,-.138+.074*cos(a),.065+.074*sin(a)),(.082,-.138+.074*cos(a),.065+.074*sin(a)),.006,trim)
 else:
  box(0,-depth/2-.036,.067,.077,depth,.088,metal,.01,-.12)
  box(0,-depth-.04,.079,.086,.029,.099,shell,.007)
  box(0,-depth-.024,.079,.083,.008,.092,light,.003)
  for j in range(3):
   box(0,-depth/2-.052,.043+j*.026,.082,depth-.072,.012,coal,.003,-.12)
  for j in range(4):box(0,-.101-j*.013,.070+j*.00156,.086,.006,.009,light)
 part=0
 if k==2:
  for s in [-1,1]:
   Z(.128,.346,.012,metal,s*.043,-.066)
  part=2
  box(0,-.063,.236,.161,.061,.164,shell,.017)
  for j in range(6):box(0,-.067,.168+j*.026,.167,.063,.014,coal,.016)
  box(0,-.076,.312,.155,.029,.016,trim,.008)
  part=0
 else:
  for j in range(6):box(0,-.049,.133+j*.024,.111,.026,.016,coal,.006)
 if k==0:
  for s in (-1,1):
   panel(.043*s,.018,[(.286,-.039),(.286,.057),(.367,.054),(.429,.006),(.388,-.031)],shell)
   for j in range(3):box(.053*s,.009,.329+.019*j,.005,.046,.009,trim,0,-.44)
   Z(.277,.39,.009,light,s*.031,-.036,n=8)
  box(0,.051,.34,.077,.019,.089,metal,.006)
 elif k==1:
  # Short folding carry brace on either side of the open sight line.
  for s in [-1,1]:
   x=s*.039
   panel(x,.015,[(-.047,.072),(.013,.128),(.156,.128),(.221,.072),(.174,.072),(.139,.106),(.031,.106),(-.003,.072)],shell)
   box(s*.049,.117,.084,.006,.006,.111,light)
  box(0,.114,.081,.078,.016,.135,coal,.006)
  for j in range(4):box(0,.125,.021+j*.038,.076,.008,.013,metal)
 # Barrel shroud with recessed bore, moving induction rings and a slotted brake.
 for x in ([-.041,.041] if k==2 else [0]):
  r=[.036,.032,.035,.028][k];start=guard-.018
  Z(start,tip-.012,r,coal,x)
  Z(start,start+.028,r+.01,metal,x,R=r+.006)
  if k==3:
   Z(.403,.592,.034,metal,x,n=12)
   for s in [-1,1]:Z(.29,.605,.009,trim,s*.033,.019,n=8)
  part=5
  for j in range(3):
   z=tip-.096+j*.016
   Z(z,z+.012,r+.005,[trim,light,trim][j],x,hole=r-.002)
  part=0
  Z(tip-.049,tip,r+.011,metal,x,n=12,hole=r*.72)
  Z(tip-.011,tip+.001,r+.012,trim,x,n=12,hole=r*.81)
  Z(tip-.014,tip-.013,r*.78,black,x)
  for j in range(8):
   a=tau*j/8
   bar((x+(r+.01)*cos(a),(r+.01)*sin(a),tip-.042),(x+(r+.01)*cos(a),(r+.01)*sin(a),tip-.018),.005,black)
 # Independent charging mechanism. Rails stay fixed while the bolt travels.
 part=3
 box(0,.073,-.085,.091,.022,.149,metal,.007)
 for s in [-1,1]:
  box(s*.053,.074,-.121,.026,.023,.046,trim,.005)
  box(s*.056,.077,-.144,.018,.012,.005,light)
 part=0
 for j in range(9):
  box(0,.074,.003+j*.023,.097,.02,.014,coal,.005)
 box(0,.096,-.066,.096,.026,.093,metal,.009)
 if k==3:
  Z(-.192,.197,.046,coal,0,.151)
  for z,r,l,col in [(-.199,.067,.054,metal),(-.18,.069,.01,trim),(-.14,.057,.026,shell),(.025,.058,.026,shell),(.118,.064,.081,metal),(.189,.069,.018,trim)]:
   Z(z,z+l,r,col,0,.151,n=20,hole=.042)
  Z(-.201,-.2,.054,material(0x23516b,18),0,.151,n=24)
  Z(-.206,-.201,.062,coal,0,.151,n=24,hole=.05)
  for j in range(6):Z(-.105+j*.009,-.1+j*.009,.05,metal,0,.151)
  for direction in [(0,1),(1,0),(-1,0)]:
   x,y=direction
   tube((x*.038,.151+y*.038,-.002),(x*.081,.151+y*.081,-.002),.036,metal)
   tube((x*.07,.151+y*.07,-.002),(x*.077,.151+y*.077,-.002),.038,trim)
 else:
  if f in (2,3,5):
   Z(-.113,-.082,.055,metal,0,.151,n=12 if f==3 else 8,hole=.041)
   Z(-.117,-.113,.052,trim,0,.151,n=12 if f==3 else 8,hole=.045)
  else:
   for s in [-1,1]:
    box(s*.046,.144,-.087,.014,.089,.043,metal,.003,-.16)
    bar((s*.046,.184,-.093),(s*.029,.201,-.093),.009,shell)
   box(0,.2,-.093,.062,.014,.043,shell,.004)
  for s in [-1,1]:
   box(s*.039,.151,-.119,.01,.006,.006,light)
   box(s*.031,.098,guard-.049,.009,.056,.024,metal,.003,-.42)
  box(0,.099,guard-.047,.068,.021,.034,coal,.004)
 return finish()
def grip(length,top,c,trim):
 Y(-length,top,.029,coal,n=12)
 Y(-length-.012,-length+.029,.042,trim,.036)
 Y(-length-.029,-length-.011,.024,metal,.041)
 Y(-length+.03,-length+.044,.036,c)
 for j in range(12):
  y=-.176+j*.027
  Y(y,y+.021,.032,metal if j%3==0 else black,n=10)
  for s in [-1,1]:
   bar((-.024,y,s*.023),(.024,y+.027,s*.023),.0045,trim if j%3==0 else metal)
   bar((-.024,y+.027,s*.023),(.024,y,s*.023),.0045,coal)
 for y in [.145,.175]:Y(y,y+.018,.038,trim)
def forged(k):
 global part
 begin(24+k)
 c=material([0x6af8f3,0x97fc59,0xffbd45][k],10)
 grip([.23,.68,.22][k],.225,c,brass)
 if k==0:
  # Pierced guard and swept, ridged blade with a separate edge and wavy temper line.
  Y(.19,.21,.106,brass,n=24,hole=.088)
  Y(.194,.206,.11,metal,n=24,hole=.102)
  Y(.186,.225,.048,brass)
  for j in range(8):
   a=j*tau/8
   bar((.033*cos(a),.2,.033*sin(a)),(.094*cos(a+.39),.2,.094*sin(a+.39)),.008,brass)
   jewel(.098*cos(a),.209,.098*sin(a),.005,.013,c)
  box(0,.25,0,.072,.06,.034,brass,.004)
  def blade(j,s,d):
   taper=1-j**15
   return (.096*j*j+s*taper,.268+j*.932,d*(1-j**9))
  for side in [-1,1]:
   for j in range(32):
    a=j/32;b=(j+1)/32
    for x,u,h,r,col in [(-.033,-.019,.004,.012,metal),(-.019,.014,.012,.009,silver),(.014,.033,.009,0,edge)]:
     p=[blade(a,x,side*h),blade(b,x,side*h),blade(b,u,side*r),blade(a,u,side*r)]
     mesh(p,[(0,1,2,3) if side<0 else (3,2,1,0)],col)
    bar(blade(a,-.017,side*.012),blade(b,-.017,side*.012),.0027,coal)
    bar(blade(a,.015+.003*sin(j*1.3),side*.01),blade(b,.015+.003*sin((j+1)*1.3),side*.01),.002,c)
  for j in range(8):
   bar(blade(j/8,-.033,0),blade((j+1)/8,-.033,0),.005,metal)
 elif k==1:
  Y(.187,.994,.027,metal,.022)
  for y in [-.57,-.49,-.32,.235,.302,.744,.833,.935]:
   Y(y,y+.031,.035,brass,.031)
   Y(y+.012,y+.019,.036,c)
  for j in range(4):
   a=j*pi/2
   bar((.024*cos(a),.322,.024*sin(a)),(.021*cos(a),.745,.021*sin(a)),.004,silver)
  Y(.918,1.036,.027,coal,.059,8)
  Y(.987,1.01,.055,brass,.066,8)
  for s in [-1,1]:
   a=(s*.095,1.105,0);b=(0,1.47,0)
   for d in [-1,1]:
    v=(0,1.1,d*.041)
    mesh([(0,1,0),a,b,v],[(0,1,3),(1,2,3)],silver if s*d==1 else white)
    bar((s*.066,1.114,d*.014),(0,1.44,0),.004,c)
   bar(a,b,.006,edge)
   tube((s*.027,.951,0),(s*.109,1.045,0),.017,brass,.009,8)
   tube((s*.109,1.045,0),(s*.103,1.17,0),.011,c,.001,8)
  jewel(0,1.102,0,.05,.224,c)
 else:
  Y(.18,.56,.043,metal,.052)
  for j in range(6):Y(.19+j*.053,.213+j*.053,.054,brass if j%2 else coal)
  Y(.51,.84,.139,coal,n=16)
  for y in [.502,.785]:
   Y(y,y+.055,.164,brass,n=16)
   Y(y+.015,y+.04,.168,metal,n=16)
  part=1
  for j in range(8):
   a=tau*j/8
   def point(r,y):return (r*cos(a),y,r*sin(a))
   bar(point(.158,.49),point(.158,.851),.048,metal,8)
   bar(point(.201,.546),point(.201,.793),.012,brass,8)
   bar(point(.211,.584),point(.211,.755),.006,c)
   for side in [-1,1]:
    tube(point(.172,.67+side*.119),point(.24,.67+side*.198),.035,silver,.002,6)
  part=0
  Y(.837,.882,.156,metal,.083)
  Y(.879,.894,.088,brass)
  jewel(0,.906,0,.069,.165,c)
 return finish()
def gauntlet():
 global part
 begin(27)
 c=material(0xff4156,10);dark=material(0x381426);bone=material(0xffb08a,17)
 part=1
 box(0,0,0,.139,.152,.073,dark,.026)
 box(0,-.062,0,.121,.06,.089,ruby,.016)
 for j in range(3):Y(-.117+.017*j,-.102+.017*j,.072,[dark,brass,ruby][j],n=12)
 for s in [-1,1]:
  bar((s*.059,.043,-.027),(s*.035,-.074,-.04),.012,ruby)
  bar((s*.064,.042,-.031),(s*.044,-.064,-.043),.004,c)
 for j,(r,col) in enumerate([(.064,brass),(.06,dark),(.054,ruby),(.049,black)]):
  Z(-.042-.004*j,-.035,r,col,0,-.007,n=12)
 for j in range(12):
  a=tau*j/12
  Z(-.056,-.047,.0038,c,.054*cos(a),-.007+.054*sin(a),n=6)
 # Repeated finger sections in bind pose. In game each section turns around
 # its own proximal joint and the animated seal floats in front of the palm.
 for j in range(3):
  part=j+2
  length=[.05,.038,.031][j]
  y=[.06,.11,.148][j]
  tube((-.016,y,0),(.016,y,0),.013,metal,n=10)
  tube((-.017,y,0),(.017,y,0),.007,brass,n=8)
  box(0,y+length*.5,0,.027,length-.005,.028,dark,.004)
  box(0,y+length*.51,-.014,.026,length*.72,.012,ruby,.004)
  box(0,y+length*.51,-.021,.006,length*.57,.004,c)
  if j==2:tube((0,y+length-.004,0),(0,y+length+.027,.014),.012,bone,.0006,8)
 return finish()
def special(i):
 global part
 begin(28+i)
 c=material([0xffcd52,0x68eaff,0x9baaff,0xef93ff,0xff8052,0x99ffcf,0x48ebff,0x74f6ff,0xbf90ff,0xff7159,0x91e88c,0xffc34f][i],10)
 coat=[white,metal,material(0x98c8fe,17),material(0x543267),brass,white,white,silver,material(0x382558),ruby,brass,ruby][i]
 if i in (0,2,4,8):
  box(0,-.015,.006,.072,.208,.094,coal,.016,.18)
  for j in range(5):box(0,-.096+j*.027,-.011+j*.005,.079,.011,.1,metal,.013,.18)
  box(0,.113,.136,.154,.152,.488,metal,.028)
  box(0,.169,.119,.146,.066,.441,coat,.017)
  box(0,.111,-.115,.138,.124,.027,coal,.021)
  Z(-.139,-.118,.049,brass,0,.114,hole=.039)
  Z(-.141,-.129,.035,c,0,.114,hole=.021)
  for s in (-1,1):
   panel(.079*s,.017,[(-.102,.16),(.021,.199),(.333,.172),(.223,.08),(.018,.04),(-.088,.066)],coat)
   Z(-.068,.297,.009,c,.088*s,.14)
   for j in range(6):box(.09*s,.086,.04+j*.033,.013,.053,.014,coal,.003,.54)
   for z in [-.063,.171,.256]:tube((.082*s,.168,z),(.093*s,.168,z),.007,brass,n=8)
  if i==0:
   Z(.085,.11,.065,metal,0,.245,hole=.05)
   Z(.078,.084,.061,c,0,.245,hole=.055)
   for s in (-1,1):
    box(.06*s,.139,.645,.062,.112,.762,white,.013)
    box(.029*s,.133,.65,.009,.063,.752,c,.003)
    for j in range(3):box(.06*s,.139,.364+j*.086,.072,.123,.022,brass,.014)
    part=1
    box(.06*s,.139,.968,.079,.134,.127,metal,.016)
    box(.06*s,.139,.924,.081,.137,.018,c,.016)
    part=0
   Z(.29,.66,.028,metal,0,.139)
  elif i==2:
   Z(.28,.659,.081,metal,0,.13)
   for j in range(6):Z(.345+j*.046,.369+j*.046,.09,white if j%2 else c,0,.13)
   part=1
   for j in range(6):
    a=tau*j/6
    def p(r,z):return (r*cos(a),.13+r*sin(a),z)
    tube(p(.085,.323),p(.157,.748),.045,coat,.001,6)
    tube(p(.12,.352),p(.165,.719),.011,c,.002,6)
   Z(.641,.653,.145,c,0,.13,n=24,hole=.138)
  elif i==4:
   Z(.218,.661,.13,coal,0,.12,n=24)
   for j in range(5):Z(.268+.075*j,.294+.075*j,.141,brass if j%2 else c,0,.12,n=24)
   part=1
   for j in range(8):
    a=tau*j/8
    x=.146*cos(a);y=.12+.146*sin(a)
    Z(.219,.685,.023,metal,x,y)
    Z(.614,.67,.027,brass,x,y)
   Z(.668,.706,.154,metal,0,.12,n=24,hole=.079)
   Z(.709,.717,.119,c,0,.12,n=24,hole=.105)
  else:
   Z(.31,.955,.047,coal,0,.13)
   for s in (-1,1):
    tube((s*.046,.184,.144),(s*.128,.296,.51),.041,coat,.002,7)
    bar((s*.054,.211,.17),(s*.129,.295,.51),.005,c)
   jewel(0,.226,.134,.043,.137,c)
   part=1
   Z(.701,.963,.069,metal,0,.13,hole=.043)
   for j in range(5):Z(.721+.047*j,.731+.047*j,.074,c,0,.13,hole=.061)
  return finish()
 h=.62 if i==11 else .59 if i==3 else .39
 grip(.193,h,c,brass)
 for j in range(4):Y(h-.122+j*.028,h-.105+j*.028,.043+j*.006,coat)
 Y(h-.032,h+.01,.056,brass,.072)
 if i==1:
  for s in (-1,0,1):
   p=(s*.115,h+.13,0)
   tube((0,h,0),p,.038,metal,.029,8)
   tube(p,(s*.089,h+(.393 if s else .47),0),.033,c,.001,6)
   tube(p,(s*.105,h+.189,0),.04,brass,.027,8)
  part=1
  Z(-.009,.009,.168,metal,0,h+.218,n=32,hole=.153)
  Z(-.011,.01,.158,c,0,h+.218,n=32,hole=.151)
  for j in range(6):
   a=tau*j/6
   Z(-.022,.022,.015,brass,.163*cos(a),h+.218+.163*sin(a),n=6)
 elif i==3:
  def arc(u,v,z=0):return (-.611*u,h+.145+.06*sin(pi*u)-.37*u*u-v*(1-u),z*(1-u))
  for j in range(18):
   a=j/18;b=(j+1)/18
   for s in [-1,1]:
    for v,w,r,t,col in [(0,.047,0,.025,coat),(.047,.117,.025,.011,silver),(.117,.153,.011,0,edge)]:
     mesh([arc(a,v,r*s),arc(b,v,r*s),arc(b,w,t*s),arc(a,w,t*s)],[(0,1,2,3) if s>0 else (3,2,1,0)],col)
    bar(arc(a,.11,.012*s),arc(b,.11,.012*s),.005,c)
   bar(arc(a,0),arc(b,0),.02,metal)
  box(0,h+.072,0,.131,.193,.109,coat,.018)
  tube((.053,h+.09,0),(.19,h+.125,0),.054,metal,.003,6)
  jewel(0,h+.082,-.062,.045,.132,c)
 elif i==5:
  jewel(0,h+.155,0,.091,.255,c)
  part=1
  for j in range(6):
   a=tau*j/6
   jewel(.153*cos(a),h+.152,.153*sin(a),.049,.159,silver)
   jewel(.179*cos(a),h+.152,.179*sin(a),.032,.092,c)
  Y(h+.144,h+.156,.203,c,n=24,hole=.192)
 elif i in (7,9):
  w,l=(.061,.77) if i==7 else (.221,.466)
  for s in [-1,1]:
   a=(s*w,h+.092,0);tip=(s*w*.65,h+l,0)
   for d in [-1,1]:
    b=(0,h+.21,d*.057)
    mesh([(0,h,0),a,tip,b],[(0,1,3),(1,2,3)],coat if d<0 else metal)
    tube((s*w*.73,h+.124,d*.018),tip,.006,silver,.001,6)
   tube(a,tip,.016,c,.005,6)
   bar((0,h,0),a,.019,brass)
   tube((0,h-.02,0),(s*.177,h-.088,0),.036,brass,.009,7)
  jewel(0,h+.15,-.06,.043,.208,c)
  if i==9:
   for j in range(4):Z(-.076,.076,.012,brass,(-1)**j*(.087+j*.024),h+.183+j*.04,n=8)
 elif i==10:
  part=1
  Y(h,h+.27,.198,brass,.115,24,.096)
  for j in range(5):
   y=h+j*.061;r=.21-.019*j
   Y(y,y+.023,r,metal,n=24,hole=r-.03)
   Y(y+.009,y+.018,r+.002,c,n=24,hole=r-.01)
  for j in range(12):
   a=j*tau/12
   jewel(.166*cos(a),h+.136,.166*sin(a),.02,.106,brass)
  jewel(0,h+.308,0,.054,.147,brass)
 else:
  Y(h-.028,h+.283,.185,coat,n=12)
  for y in [h-.044,h+.244]:Y(y,y+.049,.211,brass,n=12)
  jewel(0,h+.344,0,.092,.26,c)
  part=1
  for j in range(8):
   a=tau*j/8
   def p(r,y):return (r*cos(a),h+y,r*sin(a))
   bar(p(.187,.002),p(.187,.25),.05,metal,8)
   tube(p(.186,.088),p(.259,.265),.047,brass,.002,6)
   jewel(*p(.229,.103),.028,.166,c)
  Y(h+.148,h+.161,.274,c,n=32,hole=.265)
 return finish()
def build():
 write('arsenal',b''.join(gun(i) for i in range(24)))
 blades=b''.join(forged(i) for i in range(3))+gauntlet()
 blades+=b''.join(special(i) for i in range(12) if i!=6)
 # Preserve the non-weapon items and skills from the original Blender export.
 data=gzip.decompress((out/'gear.rfz').read_bytes())
 assert data[:4]==b'RFB1'
 off=4
 while off<len(data):
  key,pid,count,scale=struct.unpack_from('<4I',data,off)
  if key>=40:break
  off+=16+((count*31+3)&~3)
 assert key==40
 write('gear',blades+data[off:])
 if '--' in sys.argv:
  # Finger joints share the same exported sections. Instance the remaining
  # digits for the Blender bind pose, as the runtime does on every frame.
  palm=next(o for o in sc.objects if o.name=='27 · Bloody Hand')
  for o in list(palm.children):
   if o['section']<2:continue
   for j in range(4):
    finger=o if j==0 else o.copy()
    if j:bpy.data.collections['Melee'].objects.link(finger)
    finger.location.x=(j-1.5)*.033
    finger.location.z=-.006*abs(j-1.5)
  # Frame the collection in front orthographic view on open.
  for screen in bpy.data.screens:
   for area in screen.areas:
    if area.type!='VIEW_3D':continue
    view=area.spaces.active
    view.overlay.show_overlays=False
    view.shading.color_type='MATERIAL'
    view.shading.show_cavity=True
    view.region_3d.view_rotation=(.70710678,.70710678,0,0)
    view.region_3d.view_location=(0,0,1.24)
    view.region_3d.view_distance=14
    view.region_3d.view_perspective='ORTHO'
  bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[sys.argv.index('--')+1]).absolute()),compress=True)
if __name__=='__main__':build()
