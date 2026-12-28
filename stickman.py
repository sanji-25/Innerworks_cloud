"""Original animated stick-figure rig, composited over dimensional backgrounds.
No copyrighted characters, media, or template assets."""
import math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps,ImageFilter
W,H=720,1280;FPS=15
ACTIONS=('walk','run','point','react','think','lift','jump','float','celebrate','talk','look','hold')
EXPRESSIONS=('neutral','happy','surprised','worried','determined')
PROPS=('none','ice','water','box','coin','book','paper','ball','arrow','towel')
def smooth(u):u=max(0,min(1,u));return u*u*(3-2*u)
def mix(a,b,u):return a+(b-a)*u
def stroke(draw,points,width,color):
 w=max(2,round(width));draw.line(points,fill=color,width=w,joint='curve')
 for x,y in (points[0],points[-1]):draw.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=color)
def figure(im,x,y,height,action,expression,t,side=1,secondary=False):
 """Ground anchor = (x,y). height includes round head and dynamic stance."""
 d=ImageDraw.Draw(im,'RGBA');s=height/260
 phase=t*math.tau*2.1;gait=math.sin(phase);stride=0;bounce=0;lean=0
 if action=='walk':stride=gait*27;bounce=-abs(gait)*4;lean=6*side
 elif action=='run':stride=gait*40;bounce=-abs(gait)*15;lean=15*side
 elif action=='jump':bounce=-65*(math.sin(math.pi*t)**2)
 elif action=='float':bounce=-24*math.sin(t*math.tau);lean=18*math.sin(t*math.tau)
 elif action in ('react','celebrate'):bounce=-12*abs(math.sin(phase));lean=-6*side
 elif action=='think':lean=-8*side
 body_x=x+lean*s;ground=y+bounce*s;hip=(body_x,ground-80*s);shoulder=(body_x+lean*.3*s,ground-150*s)
 head=(shoulder[0]+lean*.5*s,shoulder[1]-47*s);r=38*s
 # Soft contact shadow makes the foreground rig feel grounded in its 3D scene.
 shadow_w=(51 if action!='float' else 31)*s
 d.ellipse((x-shadow_w,y-9*s,x+shadow_w,y+10*s),fill=(7,17,30,75 if action!='float' else 32))
 ink='#162033';edge=(248,250,242,190)
 leftfoot=(x-26*s+stride*s,ground);rightfoot=(x+26*s-stride*s,ground)
 if action in ('walk','run'):
  leftfoot=(leftfoot[0],ground-max(0,gait)*21*s);rightfoot=(rightfoot[0],ground-max(0,-gait)*21*s)
 elif action in ('float','jump'):leftfoot=(x-38*s,ground-8*s);rightfoot=(x+40*s,ground-18*s)
 def limb(points,w=9):
  stroke(d,points,(w+3)*s,edge);stroke(d,points,w*s,ink)
 for f in (leftfoot,rightfoot):
  k=((hip[0]+f[0])/2+(5*side)*s,(hip[1]+f[1])/2-2*s);limb([hip,k,f])
  stroke(d,[f,(f[0]+14*side*s,f[1])],9*s,ink)
 limb([hip,shoulder],11)
 # Expressive arm poses with hands in two separate articulated joints.
 a=math.sin(phase)*15*s
 arms={
 'walk':((-24*s,35*s-a),(26*s,35*s+a)),
 'run':((-40*s,23*s-a),(43*s,21*s+a)),
 'point':((-26*s,44*s),(83*side*s,-12*s+4*s*math.sin(phase))),
 'react':((-58*s,-25*s),(58*s,-32*s)),
 'think':((-27*s,43*s),(25*side*s,-27*s)),
 'lift':((-41*s,-45*s),(41*s,-45*s)),
 'jump':((-53*s,-52*s),(53*s,-52*s)),
 'float':((-58*s,15*s),(58*s,-10*s)),
 'celebrate':((-55*s,-55*s),(55*s,-56*s)),
 'talk':((-31*s,40*s),(52*side*s,8*s+a)),
 'look':((-29*s,42*s),(28*s,42*s)),
 'hold':((-42*s,16*s),(50*s,14*s))
 }
 end=arms.get(action,arms['look'])
 for k,(dx,dy) in enumerate(end):
  root=(shoulder[0]+(-4 if k==0 else 4)*s,shoulder[1]+4*s)
  hand=(root[0]+dx,root[1]+dy)
  elbow=(root[0]+dx*.52+(-7 if k==0 else 7)*s,root[1]+dy*.43+9*s)
  limb([root,elbow,hand],8)
  d.ellipse((hand[0]-6*s,hand[1]-6*s,hand[0]+6*s,hand[1]+6*s),fill='#fff2d7',outline=ink,width=max(2,round(2.8*s)))
 # Conspicuous teal or amber scarf distinguishes this channel's characters.
 mark='#E6A343' if secondary else '#4FDAC9'
 d.rounded_rectangle((shoulder[0]-19*s,shoulder[1]-6*s,shoulder[0]+20*s,shoulder[1]+8*s),radius=max(2,round(5*s)),fill=mark,outline=ink,width=max(1,round(2*s)))
 d.polygon([(shoulder[0]+12*s,shoulder[1]),(shoulder[0]+32*s,shoulder[1]+18*s),(shoulder[0]+8*s,shoulder[1]+13*s)],fill=mark,outline=ink)
 # round pale head, ink contour, light cel shading, eyebrow and mouth animation
 cx,cy=head
 d.ellipse((cx-r,cy-r,cx+r,cy+r),fill='#fff8e9',outline=ink,width=max(2,round(4*s)))
 d.arc((cx-r+4*s,cy-r+5*s,cx+r-5*s,cy+r-6*s),20,125,fill='#d8cfbf',width=max(2,round(3*s)))
 ex=side*5*s;ey=cy-5*s
 blink=(int(t*42+int(x))%37 in (35,36));surpr=expression=='surprised' or action=='react'
 for dx in (-11,12):
  px=cx+dx*s+ex
  if blink:stroke(d,[(px-4*s,ey),(px+4*s,ey)],2.8*s,ink)
  else:
   rr=4.7*s if surpr else 3.6*s;d.ellipse((px-rr,ey-6*s,px+rr,ey+6*s),fill=ink)
  by=ey-13*s
  rise=(-5 if surpr else 0)*s;tilt=3*s if expression in ('determined','worried') else 0
  stroke(d,[(px-6*s,by+rise+tilt),(px+6*s,by+rise-tilt)],2.5*s,ink)
 mx=cx+ex;my=cy+14*s
 if surpr:
  d.ellipse((mx-8*s,my-7*s,mx+8*s,my+8*s),fill=ink)
 elif expression=='happy' or action=='celebrate':
  d.arc((mx-12*s,my-10*s,mx+12*s,my+8*s),0,180,fill=ink,width=max(2,round(3*s)))
 elif expression=='worried':
  d.arc((mx-11*s,my-3*s,mx+11*s,my+14*s),180,360,fill=ink,width=max(2,round(3*s)))
 elif action=='talk':
  ry=(3+3*abs(math.sin(t*math.tau*5)))*s;d.ellipse((mx-7*s,my-ry,mx+7*s,my+ry),fill=ink)
 else:stroke(d,[(mx-6*s,my),(mx+6*s,my)],3*s,ink)
def prop_draw(im,kind,x,y,sz,t,behavior):
 d=ImageDraw.Draw(im,'RGBA')
 if behavior=='drop':y+=220*smooth(t)
 elif behavior=='float':x+=35*math.sin(t*math.tau);y-=25*math.sin(t*math.tau)
 elif behavior=='slide':x+=100*smooth(t)
 if behavior=='shrink':sz*=1-.68*smooth(t)
 r=sz/2;o='#173049';s=max(2,round(sz*.04))
 if kind=='none':return
 if kind=='water':
  d.ellipse((x-r,y-r*.75,x+r,y+r*.75),fill=(70,188,242,180),outline='#c4f4ff',width=s);d.arc((x-r+5,y-r*.75+5,x+r-5,y+r*.75-5),190,290,fill='white',width=3)
 elif kind=='ice':
  d.rounded_rectangle((x-r,y-r,x+r,y+r),radius=int(r*.22),fill='#B4E0ED',outline='#539CC5',width=s);d.polygon([(x-r,y-r),(x,y-r*.7),(x+r,y-r),(x+r,y-r*.45),(x,y-r*.18),(x-r,y-r*.45)],fill='#E9F9FF');d.line((x-r*.5,y+r*.35,x+r*.5,y-r*.35),fill='#E9F8FF',width=s)
 elif kind=='coin':d.ellipse((x-r,y-r,x+r,y+r),fill='#F5CB62',outline='#8B601F',width=s);d.ellipse((x-r*.7,y-r*.7,x+r*.7,y+r*.7),outline='#B78330',width=s)
 elif kind=='arrow':
  stroke(d,[(x,y-r),(x,y+r*.3)],s*2,'#FFE286');d.polygon([(x-r*.35,y+r*.1),(x+r*.35,y+r*.1),(x,y+r)],fill='#FFE286')
 elif kind in ('paper','towel','book','box'):
  col={'paper':'#fff7d8','towel':'#f2f4ec','book':'#B85D4C','box':'#C59A66'}[kind]
  d.rounded_rectangle((x-r,y-r*.70,x+r,y+r*.7),radius=max(2,round(r*.12)),fill=col,outline=o,width=s)
  d.line((x-r*.7,y-r*.4,x+r*.65,y-r*.4),fill='#FAE9C8',width=s)
 else:d.ellipse((x-r,y-r,x+r,y+r),fill='#EFA752',outline=o,width=s)
def frame(bg,shot,u):
 """Camera moves independently of actual character limb motion."""
 canvas=bg.copy()
 prop=shot.get('prop','none')
 px,py=shot.get('prop_at',[.5,.58])
 if prop!='none':prop_draw(canvas,prop,px*W,py*H,shot.get('prop_size',.12)*W,u,shot.get('prop_motion','still'))
 for i,a in enumerate(shot.get('actors',[])):
  pos=a.get('start',[.5,.80]);end=a.get('end',pos)
  x=mix(pos[0],end[0],smooth(u))*W;y=mix(pos[1],end[1],smooth(u))*H
  figure(canvas,x,y,a['height']*H,a['action'],a['expression'],u,1 if end[0]>=pos[0] else -1,i==1)
 # Cinematic camera track: zoom on the entire staged action, so stickmen remain grounded.
 motion=shot['motion'];z=1+.085*smooth(u) if motion=='push' else (1.085-.085*smooth(u) if motion=='pull' else 1.075)
 cw=W/z;ch=H/z
 if motion=='left':x0=(W-cw)*(1-smooth(u))
 elif motion=='right':x0=(W-cw)*smooth(u)
 else:x0=(W-cw)/2
 y0=(H-ch)*.42
 return canvas.crop((round(x0),round(y0),round(x0+cw),round(y0+ch))).resize((W,H),Image.Resampling.BILINEAR).convert('RGB')
def render_scene(img,shot,dur,out):
 n=max(1,round(dur*FPS));bg=ImageOps.fit(Image.open(img).convert('RGBA'),(W,H))
 cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','-','-r','24','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p',str(out)]
 p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 try:
  for j in range(n):p.stdin.write(frame(bg,shot,j/max(1,n-1)).tobytes())
 finally:p.stdin.close()
 if p.wait(timeout=240):raise RuntimeError('Stickman render failed')
