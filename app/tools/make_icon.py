# Junior mark: hand-drawn "Jr." in rounded strokes; the full stop is the always-on light.
import sys, math
from PIL import Image, ImageDraw
BG=(31,26,77); FG=(238,235,255); LAMP=(255,196,107)
def mark(size, pad=0.0, dx=-12):
    S=2048; im=Image.new("RGB",(S,S),BG); d=ImageDraw.Draw(im)
    k=S/512; sc=1-2*pad; o=S*pad
    P=lambda x,y:(o+(x+dx)*k*sc, o+y*k*sc); R=26*k*sc
    def dots(pts,c=FG,r=R):
        for (x,y) in pts:
            X,Y=P(x,y); d.ellipse([X-r,Y-r,X+r,Y+r],fill=c)
    def seg(a,b,n=300): dots([(a[0]+(b[0]-a[0])*t/n, a[1]+(b[1]-a[1])*t/n) for t in range(n+1)])
    def arc(cx,cy,r,a0,a1,n=300): dots([(cx+r*math.cos(math.radians(a0+(a1-a0)*t/n)), cy+r*math.sin(math.radians(a0+(a1-a0)*t/n))) for t in range(n+1)])
    seg((222,150),(222,318)); arc(176,318,46,0,165)          # J
    seg((300,236),(300,364)); arc(352,290,52,180,292)        # r
    dots([(398,364)],LAMP,r=21*k*sc)                          # .
    return im.resize((size,size),Image.LANCZOS)
out=sys.argv[1]
mark(512,0.10).save(f"{out}/icon-512.png"); mark(192,0.10).save(f"{out}/icon-192.png")
mark(180,0.07).save(f"{out}/apple-touch-icon.png"); mark(1024,0.0).save(f"{out}/mark-1024.png"); mark(160,0.02).save(f"{out}/mark.png")
