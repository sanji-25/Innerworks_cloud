"""Original animated stick-figure rig, composited over dimensional backgrounds.
No copyrighted characters, media, or template assets."""
import math,subprocess
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageOps,ImageFilter
W,H=720,1280;FPS=20
ACTIONS=('walk','run','point','react','think','lift','jump','float','celebrate','talk','look','hold','reach','shrug','facepalm','inspect','stumble')
EXPRESSIONS=('neutral','happy','surprised','worried','determined','smug','sad','excited')
PROPS=('none','ice','water','box','coin','book','paper','ball','arrow','towel')
def smooth(u):u=max(0,min(1,u));return u*u*(3-2*u)
def mix(a,b,u):return a+(b-a)*u
def stroke(draw,points,width,color):
 w=max(2,round(width));draw.line(points,fill=color,width=w,joint='curve')
 for x,y in (points[0],points[-1]):draw.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=color)
def envelope(u,begin,end,attack=.13,release=.19):
 return smooth((u-begin)/attack)*smooth((end-u)/release)
def lerp2(a,b,u):return (mix(a[0],b[0],u),mix(a[1],b[1],u))
@lru_cache(maxsize=1)
def shaded_head():
 """A sphere-lit, antialiased portrait sprite. All art is generated from geometry."""
 n=256;im=Image.new('RGBA',(n,n));pixels=im.load()
 for y in range(n):
  for x in range(n):
   nx=(x-127.5)/119.5;ny=(y-127.5)/119.5;r2=nx*nx+ny*ny
   if r2>1.035:continue
   if r2>.918:
    alpha=round(255*max(0,min(1,(1.032-r2)/.035)));pixels[x,y]=(22,30,40,alpha);continue
   nz=math.sqrt(max(0,1-r2));light=max(0,min(1,.34+.66*(-.39*nx-.35*ny+.85*nz)))
   reflected=max(0,nx*.3+ny*.2)*.12
   v=light+reflected;pixels[x,y]=(round(177+78*v),round(178+72*v),round(175+66*v),255)
 return im
@lru_cache(maxsize=64)
def head_sprite(size):
 return shaded_head().resize((size,size),Image.Resampling.LANCZOS)
def figure(im,x,y,height,action,expression,t,side=1,secondary=False,dur=4.0,travel=0.0):
 """Perform an action with anticipation, readable pose, follow-through, and facial acting."""
 d=ImageDraw.Draw(im,'RGBA');s=height/260;sec=t*dur
 beat=math.sin(math.tau*sec*1.7);beat2=math.sin(math.tau*sec*2.4)
 step=math.sin(math.tau*sec*(2.1 if action=='walk' else 2.8))
 moving=action in ('walk','run');active=envelope(t,.015,.96,.17,.23)
 # Body changes the silhouette rather than merely waving an arm.
 bounce=-1.8*math.sin(sec*4+2*x);lean=side*1.1;hip_shift=0;spread=0;reach=active
 if moving:
  stride=step*(29 if action=='walk' else 46);bounce-=abs(step)*(5 if action=='walk' else 15);lean=side*(9 if action=='walk' else 21)
  if travel<.015:stride*=.70
 elif action in ('react','stumble'):
  anticipation=envelope(t,.0,.24,.07,.06);recoil=envelope(t,.17,.8,.05,.22)
  lean=side*(-18*recoil+8*anticipation);bounce+=8*anticipation-17*recoil;hip_shift=-18*side*recoil;spread=14*recoil;stride=0
 elif action in ('jump','celebrate'):
  lift=envelope(t,.13,.72,.17,.2);crouch=envelope(t,.0,.22,.10,.07)+envelope(t,.69,.93,.08,.1)
  bounce=-58*lift+15*crouch;spread=12*lift;lean=side*8*lift;stride=0
 elif action=='float':
  bounce=-34*math.sin(sec*1.8);lean=18*math.sin(sec*1.6);spread=12;stride=0
 elif action in ('reach','inspect','point'):
  lean=side*(9+31*reach);hip_shift=side*8*reach;bounce=8*reach;stride=0
 elif action in ('think','facepalm','sad'):
  lean=-side*12*reach;bounce+=5*reach;stride=0
 else:stride=0;lean+=side*4*beat
 body_x=x+hip_shift*s;ground=y+bounce*s;hip=(body_x,ground-77*s);shoulder=(body_x+lean*s,ground-146*s)
 r=43*s;cx=shoulder[0]+lean*.16*s;cy=shoulder[1]-44*s
 # Keep expressive faces inside the vertical-safe crop, even during a large recoil.
 margin=66
 dx=max(margin+r-cx,0)+min(W-margin-r-cx,0)
 if dx:
  x+=dx;body_x+=dx;hip=(hip[0]+dx,hip[1]);shoulder=(shoulder[0]+dx,shoulder[1]);cx+=dx
 # Elliptical soft contact shadow, fading with lift. No artificial white limb borders.
 shade=Image.new('RGBA',(max(4,round(146*s)),max(4,round(45*s))));sd=ImageDraw.Draw(shade)
 sw,sh=shade.size
 sd.ellipse((sw*.12,sh*.26,sw*.88,sh*.74),fill=(9,17,24,90 if bounce>-20 else 40))
 shade=shade.filter(ImageFilter.GaussianBlur(max(1,round(4*s))))
 im.alpha_composite(shade,(round(x-sw/2),round(y-sh/2+3*s)));d=ImageDraw.Draw(im,'RGBA')
 ink=(28,36,49,255);highlight=(81,94,108,255);light=(239,231,212,255)
 # Grounded steps with a knee swing and staggered footfalls.
 lf=(x+(-24-spread+stride)*s,ground);rf=(x+(24+spread-stride)*s,ground)
 if moving:
  lf=(lf[0],ground-max(0,step)*21*s);rf=(rf[0],ground-max(0,-step)*21*s)
 elif action=='float':
  lf=(x-33*s,ground-5*s);rf=(x+38*s,ground-21*s)
 def limb(points,w=8,far=False):
  # rounded dark line with restrained directional edge sheen and actual jointing
  col=(48,59,72,255) if far else ink;stroke(d,points,(w+2)*s,col)
  if not far:
   stroke(d,[(px-.9*s,py-.7*s) for px,py in points],max(2,w*.23*s),highlight)
 for k,f in enumerate((lf,rf)):
  knee=((hip[0]+f[0])*.5+side*(7+abs(stride)*.16)*s,(hip[1]+f[1])*.5-2*s)
  limb([hip,knee,f],8,k==0)
  limb([f,(f[0]+15*side*s,f[1]-1*s)],6,k==0)
 limb([hip,shoulder],10)
 # Key poses blended with rest, with asymmetrical elbows and overshoot.
 rest=((-26,48),(28,48));gestures={
 'walk':((-30,30-beat*28),(30,30+beat*28)),
 'run':((-48,28-beat*35),(48,28+beat*35)),
 'point':((-22,47),(96*side,-19+5*beat)),
 'reach':((-22,45),(86*side,15+4*beat)),
 'react':((-68,-19),(68,-29)),
 'stumble':((-73,7),(62,-33)),
 'think':((-29,42),(24*side,-31)),
 'facepalm':((-29,43),(22*side,-49)),
 'inspect':((-20,39),(49*side,-10)),
 'lift':((-41,-47),(41,-47)),
 'jump':((-58,-54),(58,-48)),
 'float':((-62,14+7*beat),(62,-10-7*beat)),
 'celebrate':((-57,-54+9*beat),(57,-55-9*beat)),
 'talk':((-31,40),(56*side,9+beat*16)),
 'look':rest,'hold':((-42,12),(47,12)),
 'shrug':((-62,-5),(62,-5))}
 target=gestures.get(action,rest)
 # The reaching hand follows the face direction; mirror front/behind pose when turning.
 if side<0 and action in ('point','reach','think','facepalm','inspect','talk'):
  target=(target[1],target[0])
 amt=1 if moving or action=='float' else (.34+.66*active if action=='talk' else active)
 for k,(v0,v1) in enumerate(zip(rest,target)):
  dx,dy=lerp2(v0,v1,amt);dx*=s;dy*=s
  root=(shoulder[0]+(-3 if k==0 else 3)*s,shoulder[1]+2*s)
  hand=(root[0]+dx,root[1]+dy)
  elbow=(root[0]+dx*.48+(-10 if k==0 else 10)*s,root[1]+dy*.57+7*s)
  limb([root,elbow,hand],7,k==0)
  # Rounded mitten ends keep the silhouette simple, not elaborate human hands.
  d.ellipse((hand[0]-5.4*s,hand[1]-5.4*s,hand[0]+5.4*s,hand[1]+5.4*s),fill=light,outline=ink,width=max(1,round(2*s)))
  if action=='point' and amt>.5 and k==(1 if side>0 else 0):
   stroke(d,[(hand[0],hand[1]),(hand[0]+13*side*s,hand[1]-2*s)],3.7*s,light)
 # Branded neck scarf has secondary motion and depth.
 mark='#F3AF45' if secondary else '#21BCA8';dark='#AA6C1A' if secondary else '#126B67'
 d.rounded_rectangle((shoulder[0]-18*s,shoulder[1]-6*s,shoulder[0]+19*s,shoulder[1]+9*s),radius=max(1,round(5*s)),fill=mark,outline=dark,width=max(1,round(1.5*s)))
 tail=10*beat + (9 if moving else 0)
 d.polygon([(shoulder[0]+9*s,shoulder[1]+2*s),(shoulder[0]+(28+tail)*s,shoulder[1]+19*s),(shoulder[0]+9*s,shoulder[1]+13*s)],fill=mark,outline=dark)
 # Dimensional round head, face shifts independently, blinking, pupils and asymmetrical eyebrows.
 size=max(12,round(r*2));head=head_sprite(size);im.alpha_composite(head,(round(cx-size/2),round(cy-size/2)));d=ImageDraw.Draw(im,'RGBA')
 ex=side*8*s;ey=cy-6*s;blink=(int(sec*14+x*.033)%47 in (43,44));surpr=(expression in ('surprised','excited') or (action in ('react','stumble') and active>.4))
 for k,dx in enumerate((-13,13)):
  px=cx+dx*s+ex;cross=side*2*s
  if blink:stroke(d,[(px-5*s,ey),(px+5*s,ey)],2.5*s,ink)
  else:
   xl=(6 if surpr else 4.2)*s;yl=(8.5 if surpr else 6.1)*s
   d.ellipse((px-xl,ey-yl,px+xl,ey+yl),fill=ink)
   d.ellipse((px+cross-1.1*s,ey-3.2*s,px+cross+1.1*s,ey-.7*s),fill=(251,245,232,255))
  by=ey-(15+6*surpr)*s
  slope=(4*s if expression in ('determined','smug') else (-4*s if expression in ('worried','sad') else 0))*(1 if k==0 else -1)
  stroke(d,[(px-7*s,by-slope),(px+6*s,by+slope)],2.4*s,ink)
 mx=cx+ex;my=cy+15*s
 if surpr:
  rr=(7+2*abs(beat))*s;d.ellipse((mx-rr*.85,my-rr,mx+rr*.85,my+rr),fill=ink)
  d.ellipse((mx-rr*.52,my+rr*.30,mx+rr*.52,my+rr*.74),fill='#9A5355')
 elif expression in ('happy','smug','excited') or action=='celebrate':
  d.arc((mx-13*s,my-9*s,mx+13*s,my+10*s),0,180,fill=ink,width=max(2,round(2.8*s)))
 elif expression in ('worried','sad') or action=='facepalm':
  d.arc((mx-11*s,my-3*s,mx+11*s,my+15*s),180,360,fill=ink,width=max(2,round(2.7*s)))
 elif action=='talk':
  ry=(2.3+3.5*abs(math.sin(sec*math.tau*5.5)))*s;d.ellipse((mx-7*s,my-ry,mx+7*s,my+ry),fill=ink)
 else:stroke(d,[(mx-6*s,my),(mx+6*s,my)],2.5*s,ink)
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
def frame(bg,shot,u,dur=4.0):
 """Camera moves independently of actual character limb motion."""
 canvas=bg.copy()
 prop=shot.get('prop','none')
 px,py=shot.get('prop_at',[.5,.58])
 if prop!='none':prop_draw(canvas,prop,px*W,py*H,shot.get('prop_size',.12)*W,u,shot.get('prop_motion','still'))
 for i,a in sorted(enumerate(shot.get('actors',[])),key=lambda z:mix(z[1]['start'][1],z[1]['end'][1],smooth(u))):
  pos=a.get('start',[.5,.80]);end=a.get('end',pos)
  x=mix(pos[0],end[0],smooth(u))*W;y=mix(pos[1],end[1],smooth(u))*H
  side=(1 if end[0]>pos[0] else -1) if abs(end[0]-pos[0])>.025 else (1 if x<W/2 else -1)
  figure(canvas,x,y,a['height']*H,a['action'],a['expression'],u,side,i==1,dur,abs(end[0]-pos[0]))
 # Cinematic camera track: zoom on the entire staged action, so stickmen remain grounded.
 motion=shot['motion'];z=1+.115*smooth(u) if motion=='push' else (1.115-.115*smooth(u) if motion=='pull' else 1.085)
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
  for j in range(n):p.stdin.write(frame(bg,shot,j/max(1,n-1),dur).tobytes())
 finally:p.stdin.close()
 if p.wait(timeout=240):raise RuntimeError('Stickman render failed')
