import ctypes,json,math,os,subprocess,sys,time
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
ROOT=Path(__file__).resolve().parent
P=ROOT/'out'
TIM=json.loads((P/'timings.json').read_text())
CLOCK=TIM['badge'].upper()=='SECONDS'; W,H,FPS=480,854,30
lib=ctypes.CDLL(str(ROOT/'.cache/raster.so'));lib.raster.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p]
lib.raster_keep.argtypes=lib.raster.argtypes
CACHE={}
DIAL=Image.open(ROOT/'.cache/dial.png').convert('RGBA').resize((124,124),Image.Resampling.LANCZOS) if (ROOT/'.cache/dial.png').is_file() else None

def v(*a):return np.array(a,np.float32)
def norm(x):return x/(np.linalg.norm(x)+1e-8)
def rgb(s):return np.array([int(s[i:i+2],16) for i in (0,2,4)],np.float32)
def rx(a):c,s=math.cos(a),math.sin(a);return np.array([[1,0,0],[0,c,-s],[0,s,c]],np.float32)
def ry(a):c,s=math.cos(a),math.sin(a);return np.array([[c,0,s],[0,1,0],[-s,0,c]],np.float32)
def rz(a):c,s=math.cos(a),math.sin(a);return np.array([[c,-s,0],[s,c,0],[0,0,1]],np.float32)
def smooth(x):x=np.clip(x,0,1);return float(x*x*(3-2*x))
def mix(a,b,t):return np.asarray(a)*(1-t)+np.asarray(b)*t
light=norm(v(-1,-.91,.85));rim=norm(v(.5,.9,.6))
@lru_cache(4096)
def mesh(dims,r):
 ext=np.array(dims,np.float32)/2;r=min(r,float(min(ext))*.45);inner=ext-r;ts=[];ns=[]
 # rounded box with chamfered edges, 9 quads per face
 for axis in range(3):
  a,b=[k for k in range(3) if k!=axis]
  for side in [-1,1]:
   aa=[-ext[a],-inner[a],inner[a],ext[a]] if r else [-ext[a],ext[a]]
   bb=[-ext[b],-inner[b],inner[b],ext[b]] if r else [-ext[b],ext[b]]
   grid=[]
   for x in aa:
    row=[]
    for y in bb:
     p=np.zeros(3,np.float32);p[axis]=side*ext[axis];p[a]=x;p[b]=y
     if r:
      q=np.clip(p,-inner,inner);p=q+r*norm(p-q)
     row.append(p)
    grid.append(row)
   for j in range(len(aa)-1):
    for k in range(len(bb)-1):
     for tri in [(grid[j][k],grid[j+1][k],grid[j+1][k+1]),(grid[j][k],grid[j+1][k+1],grid[j][k+1])]:
      t=np.array(tri,np.float32);n=norm(np.cross(t[1]-t[0],t[2]-t[0]))
      if n@t.mean(0)<0:n=-n
      if np.linalg.norm(n)>.4:ts.append(t);ns.append(n)
 return np.array(ts,np.float32),np.array(ns,np.float32)
class World:
 def __init__(self):self.T=[];self.C=[]
 def box(self,p,d,c,r=.025,R=None):
  dims=tuple(round(float(a),3) for a in d);t,n=mesh(dims,round(float(r),3));R=np.eye(3,dtype=np.float32) if R is None else R
  self.add(t@R.T+np.asarray(p,np.float32),n@R.T,c)
 def add(self,t,n,c):
  lightness=.38+.80*np.maximum(0,n@light)+.39*np.maximum(0,n@rim)+.045*np.maximum(0,n[:,2])
  cc=np.clip(rgb(c)[None,:]*lightness[:,None]+np.array([6,7,12])+np.maximum(0,n@rim)[:,None]**4*v(22,32,46),0,255).astype(np.uint8)
  self.T.append(np.asarray(t,np.float32));self.C.append(cc)
 def beam(self,a,b,width,deep,c,r=.02):
  a=np.asarray(a,np.float32);b=np.asarray(b,np.float32);z=norm(b-a);x=norm(np.cross(v(0,1,0),z))
  if np.linalg.norm(x)<.2:x=norm(np.cross(v(1,0,0),z))
  y=norm(np.cross(z,x));self.box((a+b)/2,(width,deep,max(.04,round(float(np.linalg.norm(b-a))/.04)*.04)),c,r,np.stack([x,y,z],axis=1))
 def disc(self,p,rad,depth,c,N=24):
  t=[];n=[];p=np.asarray(p,np.float32)
  for j in range(N):
   a,b=math.tau*j/N,math.tau*(j+1)/N
   a0=v(rad*math.cos(a),rad*math.sin(a),depth/2);b0=v(rad*math.cos(b),rad*math.sin(b),depth/2);a1=a0-v(0,0,depth);b1=b0-v(0,0,depth)
   t.extend([np.array([v(0,0,depth/2),a0,b0])+p,np.array([a0,a1,b1])+p,np.array([a0,b1,b0])+p]);n.extend([v(0,0,1),norm(v(math.cos(a),math.sin(a),0)),norm(v(math.cos(b),math.sin(b),0))])
  self.add(np.array(t,np.float32),np.array(n,np.float32),c)
 def arrays(self):return np.concatenate(self.T),np.concatenate(self.C)
def town():
 w=World()
 for x in range(-5,6):
  for y in range(-4,8):
   w.box((x*.8,y*.85,-.07),(.78,.83,.14),['708296','687D90','78899B'][(x+y)%3],0)
 for side in [-1,1]:
  for j in range(7):
   y=-2.2+j*1.6;x=side*(3.0+.14*(j%2));h=2.7+(j%3)*.55
   w.box((x,y,h/2),(1.4,1.32,h),['AE8E72','8DA9AB','A3ABBA'][j%3],.035)
   w.box((x,y,h+.025),(1.52,1.44,.12),'91A7B6',.02)
   for z in [.7,1.6,2.4]:
    if z<h-.1:
     for dy in [-.32,.32]:w.box((x-side*.71,y+dy,z),(.025,.34,.36),'FCD084' if (j+int(z*3))%3 else '84D9F6',.008)
   w.box((x-side*.84,y,.07),(.3,1.25,.13),'C0A88D',.01)
   if j%2==0:
    pos=(side*1.72,y,0);w.box((pos[0],pos[1],.72),(.08,.08,1.44),'273D58',.008);w.box((pos[0],pos[1],1.48),(.26,.26,.26),'FFC77F',.04)
 # monumental gate
 w.box((-1.6,5.9,1.9),(.72,.74,3.8),'B38C72',.06);w.box((1.6,5.9,1.9),(.72,.74,3.8),'B38C72',.06)
 w.box((0,5.9,3.56),(3.85,.83,.58),'A39D97',.05)
 w.box((0,5.43,3.56),(1.8,.05,.36),'7EDFF1',.015)
 return w.arrays()
def arena():
 w=World()
 for x in range(-7,8):
  for y in range(-5,7):w.box((x*.72,y*.72,-.063),(.705,.705,.126),['B6A68D','C1B6A4','B3A997'][(x+2*y)%3],0)
 w.disc((0,0,.02),2.64,.035,'D8C5A2',48);w.disc((0,0,.043),2.50,.036,'B8AAA0',48)
 for j in range(16):
  a=j*math.tau/16;w.box((2.3*math.cos(a),2.3*math.sin(a),.067),(.22,.07,.025),'64DCE7',.008,rz(a+math.pi/2))
 for j in range(11):
  x=-4.5+j*.9
  w.box((x,3.16,.42),(.86,.92,.83),'727F95',.026);w.box((x,2.72,.91),(.86,.12,.13),'E0CAB0',.015)
  for i in [0,1]:
   a=x+(i-.5)*.37;h=1.13+.05*((j+i)%3)
   w.box((a,3.17,h),(.28,.22,.36),['4B5978','A5A3AD','364B6A'][(j+i)%3],.025)
   w.box((a,3.17,h+.28),(.24,.23,.24),'7D8EAD',.035)
 for x in [-4.3,-2.4,2.4,4.3]:
  w.box((x,3.91,2.0),(.38,.46,4.0),'60728C',.045);w.box((x,3.65,2.15),(.10,.03,2.4),'65DDEB',.006)
  w.box((x,3.91,3.98),(.60,.65,.30),'E5D3B1',.035)
 w.box((0,4.02,4.18),(9.1,.6,.36),'A5A3AD',.025)
 for k in range(17):
  x=-8+k*1.05;h=1.4+(k*19%9)*.46
  w.box((x,8.4,h/2),(.86,1.2,h),'7D899C',0)
  for n in range(int(h/.7)):
   if n%2:w.box((x,7.78,n*.7+.35),(.36,.022,.14),'E1CEA7',0)
 return w.arrays()
TOWN=town();ARENA=arena()
# Precise joint positions, hips, torso lean in local coords.
def rig(Lel,Lhand,Rel,Rhand,Lk,La,Rk,Ra,drop=0,lean=0):return np.array([*Lel,*Lhand,*Rel,*Rhand,*Lk,*La,*Rk,*Ra,drop,lean],np.float32)
IDLE=rig((-.33,-.02,1.12),(-.33,-.08,.89),(.33,-.02,1.12),(.33,-.08,.89),(-.13,-.03,.42),(-.15,-.03,.1),(.13,.03,.42),(.15,.05,.1))
GUARD=rig((-.36,-.2,1.26),(-.2,-.47,1.53),(.37,-.22,1.28),(.24,-.47,1.43),(-.16,-.20,.38),(-.2,-.37,.1),(.15,.21,.39),(.19,.34,.1),.08,.08)
WIND=rig((-.36,-.22,1.19),(-.22,-.46,1.25),(.46,.27,1.38),(.55,.33,1.54),(-.15,-.22,.37),(-.19,-.41,.1),(.15,.28,.39),(.20,.52,.1),.09,-.1)
PUNCH=rig((-.37,.13,1.1),(-.43,.27,.96),(.28,-.43,1.36),(.20,-.82,1.42),(-.17,-.31,.34),(-.20,-.58,.1),(.15,.26,.4),(.2,.48,.1),.1,.27)
DUCK=rig((-.45,-.17,1.05),(-.36,-.30,.98),(.45,-.15,1.15),(.44,-.30,1.18),(-.28,-.23,.24),(-.45,-.50,.1),(.24,.18,.28),(.39,.48,.1),.28,-.35)
SIDESTEP=rig((-.45,-.11,1.22),(-.61,.12,1.36),(.46,-.11,1.22),(.60,-.27,1.37),(-.26,-.14,.35),(-.46,-.31,.1),(.22,.20,.38),(.40,.36,.1),.13,-.21)
CATCH=rig((-.33,-.15,1.16),(-.31,-.40,1.23),(.35,-.36,1.45),(.21,-.73,1.52),(-.15,-.21,.42),(-.20,-.39,.1),(.15,.23,.40),(.18,.43,.1),.045,.10)
HIT=rig((-.47,.09,1.37),(-.64,.26,1.53),(.47,.04,1.4),(.67,.26,1.6),(-.18,.18,.38),(-.28,.48,.1),(.22,-.12,.42),(.30,-.34,.1),.01,-.31)
FALL=rig((-.6,.04,1.37),(-.71,.20,1.47),(.55,.08,1.30),(.70,.11,1.41),(-.19,.08,.35),(-.31,.14,.13),(.23,-.16,.4),(.34,-.23,.1),.04,.03)
MARK=rig((-.35,-.2,1.2),(-.16,-.47,1.38),(.34,-.25,1.24),(.15,-.49,1.40),(-.14,-.05,.43),(-.17,-.07,.1),(.14,.05,.43),(.17,.11,.1),0,.04)
def trans(u,*keys):
 for (a,x),(b,y) in zip(keys,keys[1:]):
  if u<=b:return mix(x,y,smooth((u-a)/(b-a)))
 return keys[-1][1]
def actor(w,pos,yaw,p,kind,face,t,tilt=0,mark=False,jaw=None):
 skins=['E4B77F','9D5E41','D5C4AB'];coats=['256779','A42F42','EAE3D1'];trims=['91F0CE','F4BA5E','775B34'];hair=['183443','DDDCEB','B7C1CA'];pants=['293C4C','3C253D','536078']
 s,c,tr,ha,pa=[l[kind] for l in [skins,coats,trims,hair,pants]];R=rz(yaw)@rx(tilt);drop=float(p[-2]);body=rx(float(p[-1]));pos=np.asarray(pos,np.float32);sc=[.88,1.12,1.04][kind]
 if CLOCK and kind==0:
  ha,c,tr={'sunset':('502541','644396','FFD67B'),
           'ice':('142F57','AB344B','CBFAFE'),
           'jade':('213530','195847','FFAD61')}[TIM['palette']]
 def q(a):return pos+R@(np.asarray(a,np.float32)*sc)
 def up(a):return v(0,0,.72-drop)+body@(np.asarray(a,np.float32)-v(0,0,.72))
 def box(a,d,co,r=.027,rot=None,upper=False):
  a=up(a) if upper else np.asarray(a,np.float32);rot=(body if upper else np.eye(3,dtype=np.float32))@(rot if rot is not None else np.eye(3,dtype=np.float32))
  w.box(q(a),tuple(np.asarray(d)*sc),co,r*sc,R@rot)
 e0,h0,e1,h1,k0,a0,k1,a1=p[:24].reshape(8,3)
 box((0,0,.72-drop),(.44,.32,.21),pa,.04);box((0,0,1.10),(.56,.36,.64),c,.055,upper=True);box((0,-.184,1.12),(.065,.022,.50),tr,.008,upper=True)
 box((0,-.194,.871),(.56,.035,.10),'283D58',.006,upper=True)
 box((0,-.218,.87),(.12,.028,.085),'F2C476',.015,upper=True)
 for sd in [-1,1]:box((sd*.18,-.19,1.2),(.045,.022,.36),'E9BD75',.005,ry(sd*.20),True)
 box((0,0,1.39),(.56,.39,.12),tr,.026,upper=True)
 if kind==0:
  # Kai: compact teal hood, ivory undershirt and trailing scarf.
  box((0,.145,1.37),(.52,.33,.25),'144954',.055,upper=True)
  box((0,-.199,1.10),(.21,.024,.43),'E8DFBF',.007,upper=True)
  box((-.22,.225,1.20),(.15,.08,.34),'8FEED1',.018,ry(-.18),True)
 elif kind==1:
  # Riven: tall, heavy crimson armor, asymmetric gold pauldron, black cape.
  box((.33,0,1.34),(.39,.42,.22),'D9984B',.04,ry(-.13),True)
  box((-.29,0,1.34),(.25,.40,.16),'723444',.035,upper=True)
  box((0,.202,1.02),(.64,.10,.91),'36283F',.035,rx(-.1),True)
  box((0,-.198,1.13),(.23,.03,.43),'433042',.013,upper=True)
 else:
  # Examiner Vale: cream-and-slate long coat with gold piping and high collar.
  box((0,.04,.78),(.62,.42,.46),'E6DDD0',.045,upper=True)
  box((0,-.22,1.1),(.14,.03,.60),'52647C',.01,upper=True)
  box((0,0,1.43),(.59,.40,.15),'785A3B',.025,upper=True)
 box((.17,-.213,1.27),(.12,.042,.24),tr,.011,ry(-.13+.06*math.sin(t*13)),True)
 for j,(e,hand,k,ank) in enumerate([(e0,h0,k0,a0),(e1,h1,k1,a1)]):
  sd=2*j-1;w.beam(q((sd*.13,0,.72-drop)),q(k),.21,.23,pa,.032);w.beam(q(k),q(ank),.19,.20,pa,.028)
  box((ank[0],ank[1]-.075,ank[2]-.012),(.25,.35,.15),'1B2C45',.035)
  w.beam(q(up((sd*.32,0,1.3))),q(up(e)),.215,.23,c,.03);w.beam(q(up(e)),q(up(hand)),.174,.18,s,.025)
  if kind==1 and j==1:
   box(hand,(.263,.245,.257),'723444',.048,upper=True)
   box(hand+v(0,0,.10),(.248,.21,.074),'FFD06A',.025,upper=True)
   box(hand+v(.133,0,.01),(.026,.133,.13),'8CFBFF',.01,upper=True)
  box(hand,(.185,.18,.19),s,.035,upper=True)
  if j==1:
   box(hand+v(0,.035,.02),(.19,.17,.055),'38536D',.012,upper=True)
   if mark:box(hand+v(0,-.10,0),(.095,.02,.105),'A2F2FF',.01,upper=True)
 box((0,0,1.68),(.50,.45,.51),s,.105,upper=True)
 box((0,.035,1.925),(.52,.46,.13),ha,.04,upper=True)
 for j in range(3):box((-.16+.16*j,-.14,1.91+.025*math.sin(j)),(.17,.18,.13),ha,.027,ry(-.21+j*.17),True)
 if kind==0:
  if CLOCK:
   for side in [-1,1]:
    box((side*.228,0,1.69),(.116,.35,.43),ha,.05,ry(.06*side),True)
    box((side*.265,.09,1.97),(.205,.26,.209),ha,.075,ry(.22*side),True)
    box((side*.253,.09,1.91),(.196,.27,.045),tr,.014,ry(.22*side),True)
    for link in range(4):
     box((side*(.25+.025*link),.18+.065*math.sin(t*6-link*.6),1.55-link*.101),(.104,.11,.125),ha if link!=2 else tr,.023,ry(.19*side),True)
  for j in range(4):
   xx=-.16+j*.105;zz=1.97+.07*math.sin(j*1.3)**2
   box((xx,.018,zz),(.115,.16,.17),ha,.027,ry(-.47+.24*j),True)
  box((-.17,-.145,1.93),(.075,.18,.105),'3FA99D',.014,ry(-.34),True)
 elif kind==1:
  for j in range(6):
   xx=-.24+j*.095;zz=2.04+.11*math.sin(j*.8)**2
   box((xx,.008,zz),(.125,.15,.31),ha,.025,ry(-.9+.32*j),True)
  # Sharp white side-swept lock, black choker.
  box((-.19,-.16,1.9),(.17,.13,.20),'F4EFE3',.026,ry(.28),True)
  box((0,-.215,1.43),(.45,.03,.10),'2D2436',.013,upper=True)
 else:
  box((0,-.06,1.94),(.46,.32,.09),'D4DDE2',.027,upper=True)
  box((0,-.232,1.53),(.34,.08,.16),'C4CBD1',.035,upper=True)
  box((0,-.269,1.58),(.29,.036,.075),'D8DFE2',.022,upper=True)
 for sd in [-1,1]:
  x=sd*.111;y=-.229;blink=(int(t*30)%121 in [0,1]) and face!='shock'
  box((x,y,1.72),(.045,.024,.018 if blink else .070),'192B40',.007,upper=True)
  if not blink:box((x-.009,y-.017,1.736),(.013,.012,.016),'F6F6E9',.003,upper=True)
  box((x,y-.009,1.803),(.10,.024,.025),ha,.005,ry(sd*(.25 if face=='shock' else -.30)),True)
 box((0,-.244,1.60),(.086,.025,.016+.082*jaw if jaw is not None else (.075 if face=='shock' else .018)),'563443' if face=='shock' else '233347',.012,upper=True)
 if kind==1:
  box((.16,-.247,1.67),(.025,.015,.11),'654040',.004,ry(-.28),True)
  box((-.12,-.25,1.72),(.044,.017,.030),'E27D61',.005,upper=True)
 elif kind==2:
  for sd in [-1,1]:
   x=sd*.11
   for zz in [1.675,1.775]:box((x,-.257,zz),(.15,.022,.013),'795931',.004,upper=True)
   for xx in [x-.068,x+.068]:box((xx,-.257,1.727),(.013,.023,.105),'795931',.004,upper=True)
  box((0,-.257,1.725),(.075,.02,.014),'795931',.004,upper=True)

 return q(up(h1))
def shadow(w,pos):
 for r,c in [(.47,'3A465B'),(.34,'2D3C52'),(.23,'29394F')]:w.disc((pos[0],pos[1],.069),r,.009,c,16)
def walk(t):
 a=math.sin(t*8);p=IDLE.copy();p[12]=-.15;p[13]=-.22*a;p[16]=-.36*a;p[19]=.22*a;p[22]=.36*a;p[17]=.10+.09*max(0,-a);p[23]=.10+.09*max(0,a);p[1]=.14*a;p[4]=.24*a;p[7]=-.14*a;p[10]=-.24*a;return p
# Dynamic camera positions at cut points, interpolation inside each shot.
CAM=[
 [((0,-6.4,3.3),(0,3.1,1.2),52),((1.6,-2.4,2.0),(.1,2.2,1.25),47)],
 [((0,-5.4,2.7),(-.5,0,1.23),42),((.15,-2.8,2.0),(-.9,0,1.5),34)],
 [((.2,-5.6,2.65),(.0,0,1.14),46),((0,-5.9,2.9),(0,0,1.10),49),((-.5,-4.9,2.35),(-.7,0,1.33),42)],
 [((.0,-4.3,2.35),(-.76,0,1.33),39),((.03,-2.75,2.03),(-1.1,0,1.44),33)],
 [((.0,-5.9,2.65),(.2,0,1.10),48),((.35,-6.0,3.0),(1.38,.12,1.10),49)],
 [((.15,-4.7,2.37),(-1.45,0,1.24),43),((.04,-3.05,2.16),(-1.03,0,1.46),35)],
 [((.1,-4.6,2.7),(-.45,.55,1.70),45),((.05,-3.7,2.26),(-.58,.55,1.65),42)],
 [((0,-4.1,2.6),(-.65,.43,1.63),43)]
]
# timing file can be generated by either neural narrator; fallback durations only for preview.
if (P/'timings.json').exists():TIM=json.loads((P/'timings.json').read_text())
else:TIM={'lines':json.loads((P/'story.json').read_text())['lines'],'durations':[4.0,3.4,6.0,2.4,4.5,4.9,2.4,1.9]}
D=TIM['durations'];B=np.cumsum([0]+D);TOTAL=B[-1]
F='/usr/share/fonts/truetype/artifacts/barlow-condensed/BarlowCondensed_700Bold.ttf';F2='/usr/share/fonts/truetype/artifacts/inter/Inter_700Bold.ttf'
F='/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
F2=F
@lru_cache(64)
def ft(sz,m=0):return ImageFont.truetype(F2 if m else F,sz)
def title(d,xy,s,sz,col='white',stroke=2,m=0):
 while ft(sz,m).getlength(s)>400:sz-=1
 d.text(xy,s,font=ft(sz,m),fill=col,anchor='mm',stroke_width=stroke,stroke_fill='#152137')
fontpath='/usr/share/fonts/truetype/open-sans/OpenSans-ExtraBold.ttf'
fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def capt(im,i,u,beat):
 d=ImageDraw.Draw(im,'RGBA')
 if i==7:
  title(d,(240,594),TIM['ending'].upper(),50,'#FFFFFF',4)

  return
 words=TIM['lines'][beat].split()
 weights=np.array([max(3,len(w))**.72 for w in words]); ends=np.cumsum(weights)/weights.sum()
 j=min(len(words)-1,np.searchsorted(ends,u))
 word=words[j].strip(',.')
 if word.isupper():word=word.lower()
 phase=(u-(ends[j-1] if j else 0))*D[beat]
 size=int(41+4*math.exp(-phase*26))
 while ImageFont.truetype(fontpath,size).getlength(word)>400:size-=1
 d.text((240,630),word,font=ImageFont.truetype(fontpath,size),fill={'mira':'#94F9FF','clockmaker':'#FFDC89','shadow':'#FFB2D6'}.get(TIM['speakers'][beat],'white'),anchor='mm',stroke_width=5,stroke_fill='#09080b')
 if i==1 and u>.57:title(d,(240,165),str(TIM['number'])+' '+TIM['badge'].rstrip('S'),47,'#ffdd88',3)
Y,X=np.mgrid[:H,:W].astype('f')
edge=np.clip(1.05-.27*((X/W-.48)**2*4+(Y/H-.43)**2*3),.55,1)[:,:,None]
warm=np.exp(-((X-430)**2+(Y-130)**2)/72000)[:,:,None]*v(64,33,10)
def frame(ts):
 i=min(7,int(np.searchsorted(B[1:],ts,side='right')));u=float(np.clip((ts-B[i])/D[i],0,1))
 spoken=u;beat=i;i=TIM['scene'][beat]
 hpos=v(-1.05,-.08,0);rpos=v(1.23,.12,0);hy=.55;rr=-.85;h=GUARD;r=GUARD;hf='serious';rf='serious';ht=rt=0;mark=False;ex=False;entity=False;orb=None;power=0;oc=(255,108,67);townshot=i==0
 if i==0:
  hpos=v(-.28,-.90+2.2*smooth(u),0);hy=math.pi;h=walk(ts);rpos=v(1.3,2.3,0);rr=.20;r=walk(ts*.73)
 elif i==1:
  h=trans(u,(0,IDLE),(.47,MARK),(1,MARK));hy=.15;mark=u>.65;rpos=v(1.62,.2,0);r=WIND
 elif i==2:
  if CLOCK:u=float(np.interp(u,[0,.33,.43,.88,1],[0,.14,.20,.21,.22]))
  # Staggered timing: rush, wind-up, committed jab, evasive step, recovery, second blast.
  h=trans(u,(0,GUARD),(.10,GUARD),(.215,DUCK),(.42,SIDESTEP),(.55,GUARD),(.69,GUARD),(.84,DUCK),(1,CATCH))
  r=trans(u,(0,GUARD),(.14,WIND),(.205,PUNCH),(.37,GUARD),(.48,WIND),(.56,GUARD),(.68,WIND),(.81,PUNCH),(1,PUNCH))
  hpos=trans(u,(0,v(-1.05,-.08,0)),(.20,v(-1.03,-.1,0)),(.34,v(-1.38,-.52,0)),(.50,v(-.90,-.46,0)),(.66,v(-1.10,-.11,0)),(.86,v(-1.25,-.15,0)),(1,v(-1.05,-.08,0)))
  rpos=trans(u,(0,v(1.60,.16,0)),(.12,v(1.10,.13,0)),(.22,v(.14,-.09,0)),(.38,v(.10,.1,0)),(.58,v(1.05,.15,0)),(.71,v(1.35,.12,0)),(1,v(1.23,.12,0)))
  hy=.95+.30*math.sin(math.pi*u);rr=-1.25;hf='shock' if u>.74 else 'serious'
  if u>.75:orb=mix(v(.87,-.05,1.42),v(-.64,-.3,1.44),smooth((u-.75)/.25));power=.78
 elif i==3:
  h=trans(u,(0,CATCH),(.35,CATCH),(.67,MARK),(1,MARK));hy=.48;mark=True;hf='shock';r=trans(u,(0,PUNCH),(1,GUARD));rpos=v(1.36,.13,0)
  orb=v(-.68,-.4,1.45);power=max(0,1-u*1.65);oc=(106,234,255)
 elif i==4:
  h=trans(u,(0,MARK),(.17,WIND),(.40,PUNCH),(.67,GUARD),(1,GUARD));hy=1.15;mark=True
  hpos=trans(u,(0,v(-1.05,-.08,0)),(.35,v(-.62,-.1,0)),(.63,v(-.91,-.08,0)),(1,v(-1.05,-.08,0)))
  r=trans(u,(0,GUARD),(.44,GUARD),(.55,HIT),(.82,FALL),(1,FALL));rf='shock'
  f=smooth((u-.52)/.31);rpos=v(1.25-.45*f,.12+.22*f,.37*f+.62*math.sin(math.pi*f));rt=-1.55*f;rr=-1.25
  if .32<u<.63:orb=mix(v(-.28,-.04,1.44),v(1.37,.12,1.42),smooth((u-.32)/.31));power=.96;oc=(113,238,255)
 elif i==5:
  h=MARK;hy=.08;mark=True;hf='shock';ex=True;rpos=v(2.48,.4,0);rt=-1.35;r=FALL
 elif i>=6:
  h=trans(u,(0,MARK),(.55,DUCK),(1,GUARD)) if i==6 else trans(u,(0,GUARD),(.36,MARK),(1,MARK));hy=.04;hpos=v(-.75,-.15,0);mark=True;hf='shock';entity=True;rpos=v(4.8,1,0)
 role=TIM['speakers'][beat] if beat<7 else ''
 jaw=TIM['jaw'][min(899,int(ts*30))]
 if role=='mira':
  hf='serious'
  hy+=.08*math.sin(ts*4)
  ht=.025*jaw
 w=World()
 for pos in [hpos,rpos]:shadow(w,pos)
 if i==4 and u>.52:
  for j in range(1,7):shadow(w,rpos+v(.28*j*f,.086*j*f,0))
 hp=actor(w,hpos,hy,h,0,hf,ts,ht,mark,jaw if role=="mira" else None);rp=actor(w,rpos,rr,r,1,rf,ts,rt)
 ranks=[(hpos,TIM['number'])]
 if CLOCK and i in (2,3,4):
  for tick in range(12):
   ang=tick*math.pi/6+(ts if i!=4 else -ts)*.36
   w.box((1.97*math.cos(ang),1.97*math.sin(ang),.082),(.25,.064,.02),'FFD16A',.005,rz(ang))
 if i==0:
  for j in range(5):
   p=v((-1)**j*(1.0+.12*j),-.5+j*1.1+.15*math.sin(ts+j),0);ranks.append((p,[7,91,43,8,65][j]));actor(w,p,-.12 if j%2 else 3.05,walk(ts+j),j%3,'serious',ts+j)
 if ex:
  ep=v(-1.86+.18*smooth(u),.02,0);actor(w,ep,.24+.12*math.sin(ts*3),trans(u,(0,IDLE),(.38,MARK),(1,MARK)),2,'serious',ts,.035*jaw,jaw=jaw if role=='clockmaker' else None)
 if entity and (i==6 or u<.34):
  rise=smooth(u*1.35) if i==6 else 1;z=1.55+.70*rise
  w.box((-.55,1.35,1.38),(.94,.57,1.82),'121B36',.10)
  w.box((-.55,1.35,z),(.91,.65,.74),'141E38',.13)
  if role=='shadow':
   for j in range(-3,4):
    w.box((-.55+j*.043,1.016,z-.104),(.025,.026,.011+jaw*(.089-.019*abs(j))),'FF84BC',.004)
  for sd in [-1,1]:
   w.box((-.55+sd*.26,1.018,z+.09),(.20,.03,.005+.069*(smooth((u-.56)*12) if i==6 else 1)),'FB5D99' if i==7 or u>.56 else '141E38',.010,ry(sd*.18))
   w.beam((-.55+sd*.34,1.35,z+.23),(-.55+sd*.70,1.35,z+.74),.19,.17,'202943',.027)
   w.beam((-.55+sd*.37,1.35,1.84),(-.55+sd*.97,1.28,1.22),.26,.24,'172940',.04)
 # Smooth physical camera pushes within cuts and reaction framing at impacts.
 cams=CAM[i];k=min(len(cams)-1,int(u*len(cams)));local=(u*len(cams))%1;c,t,fov=cams[k];c=v(*c);t=v(*t)
 if i==2 and CLOCK and .12<u<.38:
  c=v(-.25,-5.1,1.45);t=v(-.64,-.15,1.19);fov=42
 if i==0 and k==0:
  c+=v(-.65*(1-local),1.5*local,.6*(1-local))
 if i==0 and k==1:
  c=hpos+v(.65,1.98,1.38);t=hpos+v(0,0,1.45);fov=38
 if i==1 and k==0:t=hpos+v(0,0,1.08)
 if i==1 and k==1:c=v(-.46,-2.02,1.81);t=v(-1.05,-.08,1.49);fov=35
 if i==2 and u<.115:c=rpos+v(-1.74,-.96,1.16);t=rpos+v(0,0,1.53);fov=38
 if i==2 and u>.72:c=v(.35,-6.65,1.66);t=v(-.13,0,1.38);fov=49
 if i==3 and k==1:c=v(.13,-1.88,1.41);t=v(-1.02,-.11,1.48);fov=34
 if i==4 and u>.52:
  fall=smooth((u-.52)/.32);c=v(1.95,-5.26,2.21+fall*1.54);t=v(1.69,.17,1.28-.88*fall);fov=49
 if i==5 and (k==1 or u>.31):c=ep+v(.18,-2.48,1.74);t=ep+v(.03,0,1.63);fov=36
 if i==6 and u<.25:c=hpos+v(.1,-2.04,1.26);t=hpos+v(0,0,1.58);fov=36
 if i==2 and CLOCK and .19<u<.215:
  arc=smooth((spoken-.43)/.45)
  c=v(-1.65+2.12*arc,-3.92,1.63+.18*arc);t=v(-.69,-.18,1.16);fov=43
 if i==6 and u>.63:
  c=v(-.36,-2.45,2.27);t=v(-.55,1.35,2.18);fov=35
 cstep=local; c+=v(.08*math.sin(cstep*math.pi/2),.15*smooth(cstep),.022*math.sin(cstep*math.pi));t+=v(.025*math.sin(cstep*math.pi),0,.02*smooth(cstep))
 
 fw=norm(t-c);rtv=norm(np.cross(fw,v(0,0,1)));up=norm(np.cross(rtv,fw));f=H*.5/math.tan(math.radians(fov)/2)
 def project(t,c0):
  q=t-c;z=q@fw;x=q@rtv;y=q@up;pp=np.stack((W*.5+f*x/np.maximum(z,.04),H*.5-f*y/np.maximum(z,.04),z),axis=-1).astype(np.float32)
  m=(z.min(1)>.08)&(pp[:,:,0].min(1)<W)&(pp[:,:,0].max(1)>=0)&(pp[:,:,1].min(1)<H)&(pp[:,:,1].max(1)>=0)
  return np.ascontiguousarray(pp[m]),np.ascontiguousarray(c0[m])
 def pt(p):
  q=np.asarray(p)-c;z=max(.05,float(q@fw));return W/2+f*(q@rtv)/z,H/2-f*(q@up)/z,f/z
 cachekey=(i,k,cstep)
 if cachekey not in CACHE:
  CACHE.clear()
  sta=TOWN if townshot else ARENA;pp,cc=project(*sta);pix=BASE_TOWN.copy() if townshot else BASE_ARENA.copy();dep=np.empty((H,W),np.float32)
  lib.raster(W,H,len(pp),pp.ctypes.data,cc.ctypes.data,pix.ctypes.data,dep.ctypes.data)
  CACHE[cachekey]=(pix,dep)
 pix,dep=[a.copy() for a in CACHE[cachekey]];pp,cc=project(*w.arrays())
 lib.raster_keep(W,H,len(pp),pp.ctypes.data,cc.ctypes.data,pix.ctypes.data,dep.ctypes.data)
 im=Image.fromarray(pix,'RGB')
 focus=float(((rpos if i==2 and u<.115 else hpos)+v(0,0,1.25)-c)@fw)
 mask=np.uint8(np.clip((dep-focus-.8)/1.5,0,1)*245)
 im=Image.composite(im.filter(ImageFilter.GaussianBlur(6)),im,Image.fromarray(mask,'L'))
 g=Image.new('RGBA',(W,H));gd=ImageDraw.Draw(g,'RGBA')
 def glow(q,power,color):
  x,y,sz=pt(q);rr=max(3,sz*.19*power)
  for z in [2.7,1.8,1.2]:
   rad=rr*z;gd.ellipse((x-rad,y-rad,x+rad,y+rad),fill=(*color,35))
  for j in range(3):
   a=rr*(1.45+j*.26);ang=(ts*290+j*95)%360;gd.arc((x-a,y-a,x+a,y+a),start=ang,end=ang+155,fill=(*color,200),width=3)
  gd.ellipse((x-rr,y-rr,x+rr,y+rr),fill=(*color,210),outline=(237,255,255,245),width=2)
  gd.ellipse((x-.5*rr,y-.5*rr,x+.5*rr,y+.5*rr),fill=(247,255,255,240))
  for j in range(8):
   a=j*math.tau/8+ts*9;rad=rr*(1.5+.5*math.sin(ts*16+j));gd.line((x+math.cos(a)*rr,y+math.sin(a)*rr,x+math.cos(a)*rad,y+math.sin(a)*rad),fill=(*color,200),width=2)
 if orb is not None and power>.04:
  glow(orb,power,oc)
  if i in [2,4]:
   for j in range(1,6):
    x,y,s=pt(orb+v((1 if i==2 else -1)*j*.16,0,.03*math.sin(j+ts*8)));r=s*.075*(1-j/7)
    gd.ellipse((x-r,y-r,x+r,y+r),fill=(*oc,int(135*(1-j/7))))
 if mark and i>=3:glow(hp,.18+.04*math.sin(ts*17),(104,233,255))
 # Action accents: foot dust, punch trails, attack impact bloom, not static slides.
 if i==2 and .12<u<.46 or i==4 and .36<u<.78:
  for j in range(12):
   y=(j*61+ts*285)%H;x=0 if j%2==0 else W;length=30+22*math.sin(j+ts*8)
   gd.line((x,y,x+(1 if j%2==0 else -1)*length,y-8),fill=(191,231,255,110),width=2)
  for j in range(6):
   p0=hpos if i==2 else rpos;xx,yy,sz=pt(p0+v(.32*math.sin(j*2+ts*12),.2*math.cos(j+ts*12),.09+.11*j/6));r=sz*.05
   gd.ellipse((xx-r,yy-r,xx+r,yy+r),fill=(188,209,226,74))
 if entity:
  x,y,sz=pt(v(-.55,1.04,2.25))
  for j in range(14):
   a=j*math.tau/14+ts*.84;rr=sz*(.68+.11*math.sin(j+ts*2));xx=x+math.cos(a)*rr;yy=y+math.sin(a)*rr*.70;gd.line((xx,yy,xx+12*math.sin(a),yy+12*math.cos(a)),fill=(180,107,248,158),width=2)
 im=Image.alpha_composite(im.convert('RGBA'),g.filter(ImageFilter.GaussianBlur(6)));im=Image.alpha_composite(im,g).convert('RGB')
 im=Image.fromarray(np.clip((np.asarray(im,dtype=np.float32)-22)*1.1+22,0,255).astype(np.uint8))
 arr=np.asarray(im,dtype=np.float32)
 arr=arr*edge*v(1.04,.97,.95)+warm+v(1,2,10)
 if TIM['palette']=='ice':
  arr=arr*v(.63,.86,1.08)+v(5,14,32)
 elif TIM['palette']=='jade':
  arr=arr*v(.79,1.04,.84)+v(4,6,7)
 else:
  arr*=v(1.08,.95,.87)
 if i>=6:arr=arr*v(.72,.84,1.1)
 im=Image.fromarray(np.uint8(np.clip(arr,0,255)))
 zoom=1+.065*smooth(local)
 if i==6:zoom+=.14*smooth((u-.62)*3)
 if i==4 and .52<u<.75:
  shock=math.exp(-22*(u-.52))
  zoom+=.1*shock
  im=Image.blend(im,Image.new('RGB',im.size,'#beffff'),.51*shock)
 if i==4:zoom+=.05*math.exp(-((u-.55)/.08)**2)
 cw,ch=int(W/zoom),int(H/zoom);left=(W-cw)//2;top=(H-ch)//2
 im=im.crop((left,top,left+cw,top+ch)).resize((W,H),Image.Resampling.BICUBIC)
 if entity:
  im=Image.blend(im,Image.new("RGB",im.size,"#10072b"),.35)
  if (i==7 and u<.34) or (i==6 and u>.56):
   shine=Image.new('RGBA',im.size);dd=ImageDraw.Draw(shine)
   for sign in [-1,1]:
    xx,yy,scale=pt(v(-.55+sign*.26,1.018,z+.09))
    xx=(xx-left)*zoom;yy=(yy-top)*zoom
    r=scale*.093*zoom*(1 if i==7 else smooth((u-.56)*12))
    dd.line((xx-r,yy+sign*r*.17,xx+r,yy-sign*r*.17),fill='#ff2469',width=max(1,int(r*.55)))
   for rad in [13,5,0]:im=Image.alpha_composite(im.convert('RGBA'),shine.filter(ImageFilter.GaussianBlur(rad))).convert('RGB')
 if i==7:im=Image.blend(im,Image.new('RGB',im.size,'#82faff'),.58*math.exp(-((u-.34)/.054)**2))
 if i<6:
  d=ImageDraw.Draw(im,'RGBA')
  for j in range(74):
   x=(j*137.2-24*ts+16*math.sin(j+ts))%W;y=(j*213.7+ts*(12+j%27))%H
   rad=1+j%3
   d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=(255,224,150,25+int(19*math.sin(ts*3+j))))
  if i==0 and k==0:
   for j in range(7):
    x=45+j*47+ts*63;y=118+28*math.sin(j*3)+ts*5
    dy=6*math.sin(ts*9+j)
    d.line((x-9,y-dy,x,y,x+9,y-dy),fill=(61,52,61,175),width=2)
 if i==0 and k==0:
  d=ImageDraw.Draw(im,'RGBA')
  title(d,(240,163),TIM['badge'],32,'#ffe5ab',3)
  for pos,num in ranks[:3][::-1]:
   xx,yy,sz=pt(pos+v(0,0,2.33))
   xx=(xx-left)*zoom;yy=(yy-top)*zoom
   if not 30<xx<W-30:continue
   radius=32 if pos is hpos else int(min(21,sz*.15))
   col='#ff6656' if pos is hpos else '#8BFBFF'
   d.ellipse((xx-radius,yy-radius,xx+radius,yy+radius),fill=(8,13,33,234),outline=col,width=3)
   title(d,(xx,yy),str(num),int(radius*1.25),col,0)
 if CLOCK and i==2 and .19<u<.215:
  d=ImageDraw.Draw(im,'RGBA')
  for j in range(60):
   a=j*math.tau/60
   r=180 if j%5==0 else 190
   d.line((240+r*math.cos(a),385+r*math.sin(a),240+200*math.cos(a),385+200*math.sin(a)),fill=(255,228,143,192),width=4 if j%5==0 else 2)
 if CLOCK and i in (3,4):
  d=ImageDraw.Draw(im,'RGBA')
  for j in range(15):
   f=(u*1.65+j/15)%1
   if i==3:f=1-f
   a=j*2.4+f
   xx=240+f*310*math.cos(a);yy=410+f*420*math.sin(a)
   rad=3+f*8
   d.ellipse((xx-rad,yy-rad,xx+rad,yy+rad),outline=(255,218,116,185),width=2)
   d.line((xx,yy-rad*.77,xx,yy,xx+rad*.54,yy),fill=(255,255,207,194),width=1)
 if CLOCK and ((i==0 and k==1) or i==3 or i==4):
  d=ImageDraw.Draw(im,'RGBA')
  cx,cy=240,115
  r=56
  d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(8,19,39,230),outline='#ffcf74',width=4)
  for tick in range(12):
   a=tick*math.pi/6
   d.line((cx+43*math.cos(a),cy+43*math.sin(a),cx+51*math.cos(a),cy+51*math.sin(a)),fill='#ffcf74',width=3)
  if DIAL:im.paste(DIAL,(cx-62,cy-62),DIAL)
  a=(u*10 if i==3 else u*2)*math.pi*(-1 if i==4 else 1)
  d.line((cx,cy,cx+41*math.sin(a),cy-41*math.cos(a)),fill='#ffe9c0',width=4)
  title(d,(240,185),('1 SECOND' if i==0 else ('100 YEARS' if i==3 else 'RETURNED')),26,'#ffe9c0')
 pad=.1714
 if spoken*D[beat]<D[beat]-pad+.09 or i==7:capt(im,i,min(.999,spoken*D[beat]/(D[beat]-pad)),beat)
 if ts>29.64:im=Image.blend(im,frame(0),smooth((ts-29.64)/.32))
 return im
def bg(top,bottom,stars):
 a=np.zeros((H,W,3),np.uint8)
 for j in range(H):a[j]=np.uint8(mix(top,bottom,j/(H-1)))
 im=Image.fromarray(a);d=ImageDraw.Draw(im);rng=np.random.default_rng(8)
 if stars:
  for j in range(120):
   x=int(rng.uniform(0,W));y=int(rng.uniform(0,H*.4));d.point((x,y),fill=(180,191,218))
 return np.asarray(im).copy()
BASE_TOWN=bg([115,170,216],[255,217,167],False);BASE_ARENA=bg([110,158,204],[244,216,174],False)
def render_one(j):
 folder=P/'frames';name=folder/f'{j:05d}.jpg'

 ts=j/FPS
 im=frame(ts)
 beat=min(7,int(np.searchsorted(B[1:],ts,side='right')))
 scene=TIM['scene'][beat]
 phase=(ts-B[beat])/D[beat]
 if (scene==2 and .335<phase<.425) or (scene==4 and .56<phase<.82):
  # Short shutter interval on high velocity moves only.
  im=Image.blend(im,Image.blend(frame(ts-.006),frame(ts+.006),.5),.45)
 temp=folder/f'{j:05d}.tmp';im.save(temp,format='JPEG',quality=96,subsampling=0);temp.replace(name)
 return j
def _run_modular():
 from scenes.lantern_debt import LanternDebtRenderer
 from metadata import build_metadata, export_thumbnails
 r=LanternDebtRenderer(TIM)
 folder=P/'frames';folder.mkdir(exist_ok=True)
 if '--preview' in sys.argv:
  pp=P/'preview';pp.mkdir(exist_ok=True)
  for a in range(12):r.frame(a/4).save(pp/f'hook_{a:02}.jpg',quality=95)
  for i,d in enumerate(r.D):
   for j,u in enumerate([.18,.42,.74]):r.frame(float(r.B[i]+d*u)).save(pp/f'{i:02}_{j}.jpg',quality=90)
  export_thumbnails(TIM, r.frame)
  build_metadata(TIM)
  return
 n=round(r.total*FPS)
 global _MOD_R
 _MOD_R=r
 import multiprocessing as mp
 with mp.get_context('fork').Pool(min(4,os.cpu_count() or 2)) as pool:
  for j in pool.imap(_render_mod_one,range(n),chunksize=6):
   if j%60==0:print('frame',j,'/',n,flush=True)
 export_thumbnails(TIM, r.frame)
 build_metadata(TIM)
 subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-framerate',str(FPS),'-i',str(folder/'%05d.jpg'),'-i',str(P/'mix.wav'),'-vf','scale=1080:1920:flags=lanczos,setsar=1','-map','0:v','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-ar','44100','-shortest','-movflags','+faststart',str(P/'episode.mp4')],check=True)
 print('DONE 1080x1920',flush=True)
_MOD_R=None
def _render_mod_one(j):
 folder=P/'frames';name=folder/f'{j:05d}.jpg'
 temp=folder/f'{j:05d}.tmp';_MOD_R.frame(j/FPS).save(temp,format='JPEG',quality=90,subsampling=0);temp.replace(name)
 return j
def main():
 if TIM.get('renderer')=='lantern_debt':
  _run_modular()
  return
 if '--preview' in sys.argv:
  pp=P/'preview';pp.mkdir(exist_ok=True)
  for a in range(12):frame(a/4).save(pp/f'hook_{a:02}.jpg',quality=95)
  for i,d in enumerate(D):
   for j,u in enumerate([.18,.39,.73]):frame(B[i]+d*u).save(pp/f'{i:02}_{j}.jpg',quality=88)
  return
 n=round(TOTAL*FPS);folder=P/'frames';folder.mkdir(exist_ok=True)
 import multiprocessing as mp
 with mp.get_context('fork').Pool(min(6,os.cpu_count() or 2)) as pool:
  for j in pool.imap(render_one,range(n),chunksize=8):
   if j%60==0:print('frame',j,'/',n,flush=True)
 subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-framerate',str(FPS),'-i',str(folder/'%05d.jpg'),'-i',str(P/'mix.wav'),'-vf','scale=720:1280:flags=lanczos,setsar=1','-map','0:v','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','112k','-shortest','-movflags','+faststart',str(P/'episode.mp4')],check=True)
 print('DONE',flush=True)
if __name__=='__main__':main()

