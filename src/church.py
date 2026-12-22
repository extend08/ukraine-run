"""St Olga on Andriivska, OSM way 232162582, as seen from the Volzka tram stop.

The facade, roofs and garden are reconstructed from the two supplied views.
The back, dimensions above the eaves and internal bell arrangement are estimates.
"""
from math import atan2, cos, dist, pi, sin, tau
from random import Random

from PIL import Image, ImageDraw
from shapely import Polygon

from .district import rect
from .yard import beam, frame


ANGLE = atan2(423.40 - 416.34, 1587.26 - 1562.13)
SITE = frame(1573.08, 425.52, ANGLE)


def church_textures():
    rng = Random(232162582)
    plain = '#ede4db'
    textures = {'dochwall':Image.new('RGB',(64,64),plain)}
    for name, size, color in [('dochgold',128,'#e5b470'), ('dochroof',256,'#657281'),
                              ('dochpost',128,'#a9a5a3')]:
        im=Image.new('RGB',(size,size),color)
        d=ImageDraw.Draw(im)
        if name=='dochgold':
            for i in range(-128,256,32):
                for j in (-1,1):
                    d.line((i,0,i+j*128,128),fill='#be8e50',width=2)
                    d.line((i+2,0,i+2+j*128,128),fill='#fce5ab')
            for x in range(size):
                v=int(26*sin(pi*x/size))
                for y in range(size):
                    add=v+rng.randrange(-7,8)
                    im.putpixel((x,y),tuple(min(255,c+add) for c in im.getpixel((x,y))))
        elif name=='dochroof':
            for i in range(0,256,64):
                d.line((i,0,i,256),fill='#414e5a',width=3)
                d.line((i+2,0,i+2,256),fill='#94a1a7',width=2)
            for i in range(0,256,128):d.line((0,i,256,i),fill='#495361')
        else:
            for j in range(4):
                for i in range(-1,3):
                    x=64*i+32*(j%2)
                    v=rng.randrange(228,241)
                    d.rectangle((x+1,j*32+1,x+62,j*32+29),fill=(v,v-1,v-4))
        textures[name]=im
    for kind in ('window','drum'):
        img=Image.new('RGB',(256,512),plain)
        d=ImageDraw.Draw(img)
        def arch(x,y,w,h,c):
            d.pieslice((x-w,y,x+w,y+2*w),180,360,fill=c)
            d.rectangle((x-w,y+w,x+w,h),fill=c)
        for x in ([63,193] if kind=='window' else [128]):
            w=58 if kind=='window' else 108
            arch(x+1,18,w,504,'#c3ad98')
            arch(x,10,w,492,'#fffdf5')
            arch(x,23,w-13,469,'#5f5652')
            arch(x+2,31,w-19,462,'#26333c' if kind=='window' else '#75818e')
            d.polygon([(x-w+21,363),(x+w-19,229),(x+w-19,461),(x-w+21,461)],fill='#3c4b55')
            d.line((x-w+7,w+22,x+w-8,w+22),'#fffdf7',10)
            if kind=='drum':d.line((x,20,x,475),'#fffdf7',10)
            else:
                for j in range(110,470,52):
                    for s in [-1,1]:d.line((x+32*s,j-25,x-32*s,j+25),'#151e24',3)
        textures['doch'+kind]=img
    return textures


def block(g,x,y,w,d,z,h,mat='dochwall',cap=None):
    g.solid(rect(*SITE(x,y),w,d,ANGLE),z,h,mat,cap)


def tri(g,mat,a,b,c):
    g.meshes[mat].append(((*a,0,0),(*b,1,0),(*c,.5,1)))


def turn(g,x,y,rings,mat,n=8):
    """Stack octagons, keeping an entire face parallel to the front wall."""
    def ring(h,r):
        return [SITE(x+r*cos(tau*(i-.5)/n),y+r*sin(tau*(i-.5)/n),h) for i in range(n+1)]
    last=ring(*rings[0])
    for h,r in rings[1:]:
        current=ring(h,r)
        for j in range(n):
            if r: g.quad(mat,last[j],last[j+1],current[j+1],current[j])
            else: tri(g,mat,last[j],last[j+1],current[j])
        last=current


def cross(g,x,y,h,k,mat='dochgold'):
    def bar(u,z,v,t,r):beam(g,mat,SITE(x+k*u,y,h+k*z),SITE(x+k*v,y,h+k*t),r*k)
    bar(0,0,0,2.05,.057)
    bar(-.51,1.31,.51,1.31,.05)
    bar(-.28,1.77,.28,1.77,.046)
    bar(-.29,.71,.29,.47,.044)


def opening(g,q,width,depth,bottom,spring,top):
    """A pierced masonry arch with an inner soffit and raised surround."""
    r=width*.5
    def at(i,v,w=0):
        a=i*pi/10
        return q(-(r+w)*cos(a),v,spring+(r+w)*sin(a))
    for i in range(10):
        a,b,c,d=at(i,0),at(i+1,0),at(i+1,depth),at(i,depth)
        g.quad('dochwall',a,b,(*b[:2],top),(*a[:2],top))
        g.quad('dochwall',c,d,(*d[:2],top),(*c[:2],top))
        g.quad('dkstone',a,d,c,b)
        g.quad('dkivory',at(i,-.027),at(i+1,-.027),at(i+1,-.027,.08),at(i,-.027,.08))
    for sign in (-1,1):
        u=sign*r
        a,b=q(u,0),q(u,depth)
        g.wall('dkstone',*( (a,b) if sign<0 else (b,a) ),bottom,spring)
        g.wall('dkivory',q(u-.04,-.028),q(u+.04,-.028),bottom,spring)


def tower(g,x,belfry):
    base=10.86 if belfry else 11.87
    eave=15.53 if belfry else 14.69
    y=.28
    radius=2.22
    inner=radius*cos(pi/8)
    turn(g,x,y,[(base-.67,2.09),(base,2.33),(base+.18,2.33),(base+.18,2.15)],'dkroof')
    if belfry:
        # Recessed glazing behind the low arcade and an open bell chamber above.
        turn(g,x,y,[(base-.45,1.76),(13.31,1.76)],'dkdark')
        turn(g,x,y,[(13.19,2.32),(13.35,2.32),(13.35,.02)],'dkivory')
        turn(g,x,y,[(11.62,2.29),(11.74,2.29)],'dkbalc')
        for dx,dy,k in [(-.48,-.46,1),(.62,-.19,.71),(.32,.81,.42)]:
            turn(g,x+dx,y+dy,[(15.37-k*t,k*r)for t,r in
                 [(1.36,.04),(1.27,.54),(1.22,.56),(1.08,.43),(.51,.32),(.36,.1),(0,.07)]],'dkwood')
            beam(g,'dkmetal',SITE(x+dx,y+dy,15.37-k*1.52),SITE(x+dx,y+dy,14.96),.049)
        beam(g,'dkmetal',SITE(x-1.99,y,15.31),SITE(x+1.99,y,15.31),.12)
    else:
        turn(g,x,y,[(base,radius),(eave,radius)],'dochwall')
    for i in range(8):
        a=tau*i/8
        q=frame(*SITE(x+inner*sin(a),y-inner*cos(a)),ANGLE+a)
        px,py=q(-.733,.085)
        g.solid(rect(px,py,.41,.42,ANGLE+a),base-.47,eave+.03,'dochwall')
        if belfry:
            for z,s,t in ((base-.01,12.62,13.29),(13.31,14.80,eave)):
                opening(g,q,1.13,.28,z,s,t)
            for j in range(-2,3):beam(g,'dkmetal',q(.19*j,.1,13.32),q(.19*j,.1,13.81),.019)
            beam(g,'dkmetal',q(-.61,.1,13.79),q(.61,.1,13.79),.023)
        else:
            g.wall('dochdrum',q(-.677,-.022),q(.677,-.022),base+.25,eave-.1)
    turn(g,x,y,[(eave-.12,2.25),(eave+.04,2.49),(eave+.12,2.49)],'dkivory')
    rings=[(.1,2.51),(.84,2.22),(1.58,1.75),(2.11,1.18),(2.39,.52),(2.49,.09)] if belfry else [
        (.1,2.5),(1.74,1.91),(2.11,1.19),(2.24,.13)]
    turn(g,x,y,[(eave+h,r) for h,r in rings],'dochgold')
    z=eave+rings[-1][0]
    turn(g,x,y,[(z-.09,.24),(z+.3,.082),(z+.46,.175),(z+.62,.04)],'dochgold')
    cross(g,x,y,z+.57,1 if belfry else .94)


def portico(g):
    x=.32
    for i in range(4):
        block(g,x,-8.36-.27*i,3.32,.295,.03,.54-.124*i,'dkbase','dkpave')
    block(g,x,-7.16,3.25,2.43,.045,.55,'dkstone','dkpave')
    block(g,x,-6.01,1.86,.22,.55,3.32,'dkdark')
    for i in [-1,1]:
        block(g,x+i*.41,-6.14,.80,.07,.56,3.18,'dkwood')
        for z in (1.21,2.54):block(g,x+i*.41,-6.19,.63,.05,z-.43,z+.43,'dkbrick')
        block(g,x+i*.11,-6.23,.04,.05,1.66,1.94,'dochgold')
        for y in (-8.14,-6.1):
            for z,h,w,mat in ((.54,.82,.57,'dkstone'),(.82,4.27,.46,'dochwall'),(4.24,4.45,.59,'dkivory')):
                block(g,x+i*1.37,y,w,w,z,h,mat)
        q=frame(*SITE(x+i*1.6,-7.12),ANGLE+i*pi/2)
        opening(g,q,1.59,.43,.55,3.25,4.32)
    opening(g,frame(*SITE(x,-8.37),ANGLE),2.29,.44,.55,3.03,4.31)
    block(g,x,-7.16,3.43,2.62,4.28,4.44,'dkivory')
    roof(g,-1.47,2.11,-8.57,-5.9,4.44,1.34,True)
    cross(g,x,-8.61,4.48,.47,'dkivory')
    turn(g,x,-7.84,[(5.52,.15),(5.88,.13),(6.04,.31),(6.24,.26),(6.55,.055)],'dochgold')
    cross(g,x,-7.84,6.48,.43)


def roof(g,x0,x1,y0,y1,h,rise,porch=False):
    # Vaults run across the long building and perpendicular over the porch.
    n=14 if porch else 10 if rise>3 else 2
    def at(i,end):
        t=pi*i/n
        z=h+rise*sin(t)
        if porch:return SITE(x0+(x1-x0)*(.5-.5*cos(t)),y1 if end else y0,z)
        return SITE(x1 if end else x0,y0+(y1-y0)*(.5-.5*cos(t)),z)
    for i in range(n):
        a,b,c,d=at(i,0),at(i,1),at(i+1,1),at(i+1,0)
        if porch:g.quad('dochroof',a,d,c,b,.24,1)
        else:g.quad('dochroof',a,b,c,d,(x1-x0)/3.2,dist(b,c)/3.1)
        if porch:
            tri(g,'dochwall',d,a,(*SITE((x0+x1)/2,y0),h))
            beam(g,'dkivory',a,d,.044)
        else:
            tri(g,'dochwall',a,d,SITE(x0,(y0+y1)/2,h))
            tri(g,'dochwall',c,b,SITE(x1,(y0+y1)/2,h))


def church(g):
    block(g,0,0,26.1,11.78,.01,8.9)
    block(g,.61,7.04,4.28,2.84,.01,7.68,'dochwall','dkroof')
    block(g,0,0,26.14,11.85,.005,.43,'dkstone')
    for w,d,z,h,mat in ((26.32,11.98,8.66,8.94,'dkivory'),(26.68,12.35,8.94,9.08,'dkroof')):
        block(g,0,0,w,d,z,h,mat)
        g.quad(mat,*[(*p,z) for p in rect(*SITE(),w,d,ANGLE)[:4][::-1]])
    for side in (1,-1):
        for i in (-1,1):
            for j in range(3):
                u=.27+i*(3.57+j*2.64)
                for z in (1.26,5.54):
                    g.wall('dochwindow',SITE(u-.76*side,-side*5.93),SITE(u+.76*side,-side*5.93),z,z+2.17)
                    block(g,u,-5.97*side,1.64,.22,z-.07,z+.03,'dkivory')
                block(g,u,-5.98*side,1.64,.17,7.71,7.83,'dkbalc')
                if j<2:
                    block(g,u+1.32*i,-5.94*side,1.04,.16,.39,7.77)
                    block(g,u+1.32*i,-5.97*side,1.08,.19,7.34,7.52,'dkbalc')
        for u in (-12.92,2.05,12.92):
            beam(g,'dkroof',SITE(u,-6.13*side,.37),SITE(u,-6.13*side,9.07),.06)
        for y in (-3,0,3):
            for z in (1.26,5.54):
                g.wall('dochwindow',SITE(side*13.077,y-.8*side),SITE(side*13.077,y+.8*side),z,z+2.17)
    g.wall('dochwindow',SITE(-.44,-5.94),SITE(1.08,-5.94),5.54,7.71)
    roof(g,-13.34,-.34,-6.19,6.19,9.08,2.78)
    roof(g,-.34,13.34,-6.19,6.19,9.08,3.32)
    tower(g,-5.62,True)
    tower(g,6.39,False)
    portico(g)
    # Exterior stairs on the west end.
    for i in range(20):
        block(g,-13.69,1.04+i*.24,1.17,.26,i*.215,.1+i*.215,'dkmetal')
        if i%3==0:beam(g,'dkmetal',SITE(-14.21,1.04+i*.24,i*.215),SITE(-14.21,1.04+i*.24,.96+i*.215),.023)
    beam(g,'dkmetal',SITE(-14.21,1.04,.96),SITE(-14.21,5.6,5.05),.031)
    beam(g,'dkmetal',SITE(-14.21,1.04,.016),SITE(-14.21,5.6,4.11),.065)
    block(g,-13.69,6.17,1.17,1.15,4.13,4.22,'dkmetal')
    block(g,-13.07,5.23,.13,1.16,4.19,6.52,'dkteal')
    g.solids.append(rect(*SITE(-13.69,3.33),1.17,4.8,ANGLE))


def fence(g):
    y=-18
    for side in (-1,1):
        start=-.64+1.44*side
        count=6 if side<0 else 7
        w=2.94
        length=w*count
        mid=start+side*length/2
        block(g,mid,y,length,.22,.015,.22,'dkbalc')
        g.solids.append(rect(*SITE(mid,y),length+.4,.38,ANGLE))
        for i in range(count+1):
            u=start+side*w*i
            for s in (-1,1):
                g.wall('dochpost',SITE(u-.216*s,y-.216*s),SITE(u+.216*s,y-.216*s),.04,2.12,.68,4.8)
                g.wall('dochpost',SITE(u+.216*s,y-.216*s),SITE(u+.216*s,y+.216*s),.04,2.12,.68,4.8)
            block(g,u,y,.54,.54,2.12,2.19,'dkbalc')
            corners=rect(*SITE(u,y),.58,.58,ANGLE)
            for j in range(4):
                tri(g,'dkivory',(*corners[j],2.19),(*corners[j+1],2.19),SITE(u,y,2.33))
            if not i:
                turn(g,u,y,[(2.26,.143),(2.45,.103),(2.57,.137),(2.68,.015)],'dochgold')
                continue
            x=u-side*w
            for j in range(15):
                a=x+side*w*j/15
                b=x+side*w*(j+1)/15
                z=2+.16*sin(pi*j/15)
                h=2+.16*sin(pi*(j+1)/15)
                if 1<j<14:
                    p=[SITE(a-.014,y,.19),SITE(a+.014,y,.19),SITE(a+.014,y,z+.13),SITE(a-.014,y,z+.13)]
                    g.quad('dkmetal',*p);g.quad('dkmetal',*p[::-1])
                if j%3==0:
                    beam(g,'dkmetal',SITE(a,y,z),SITE(a+side*w/5,y,2+.16*sin(pi*(j+3)/15)),.017)
                if 2<=j<=12:
                    beam(g,'dkmetal',SITE(a,y,z-.23*(j%2)),SITE(b,y,h-.23*((j+1)%2)),.011)
            for z in (.35,1.81):beam(g,'dkmetal',SITE(x,y,z),SITE(u,y,z),.016)
        # Red and ivory pedestrian barriers along the tramway, leaving the gate clear.
        for i in range(5):
            a=-.64+side*(3.7+i*3.42)
            b=a+side*3.22
            for u in (a,b):beam(g,'dkrose',SITE(u,-22.75,0),SITE(u,-22.75,.86),.036)
            for z in (.28,.86):beam(g,'dkrose',SITE(a,-22.75,z),SITE(b,-22.75,z),.031)
            for j in range(8):
                for z in (.43,.61):
                    beam(g,'dkivory',SITE(a+(b-a)*j/8,-22.75,z+.086*(j%2)),
                         SITE(a+(b-a)*(j+1)/8,-22.75,z+.086*((j+1)%2)),.016)
        g.solids.append(rect(*SITE(-.64+side*12.16,-22.75),16.9,.11,ANGLE))


def gardens(g):
    rng=Random(153)
    g.obstacles.append(Polygon(rect(*SITE(0,-5.6),43,36,ANGLE)))
    for x,y,w,d in [(0,-20.9,42,1.46),(0,-7.5,29,2.1),(-15.83,-3,2.7,29.9),
                    (15.71,-1,3.49,26),(0,10.3,31,2.4)]:
        g.ground['dkpave'].append(Polygon(rect(*SITE(x,y),w,d,ANGLE)))
    g.ground['dkpave'].append(Polygon([SITE(-1.64,-22),SITE(.36,-22),SITE(1.82,-8.4),SITE(-1.18,-8.4)]))
    for x,y,h in [(-12,-13,13.8),(-8.86,-15.72,8.7),(12.23,-13.44,12.1),
                  (16.8,-16.08,15.3),(-18.9,-3.75,10.9),(-19.23,7,9.5),(18.99,1,10.2),
                  (-12.2,14,10.7),(-4.88,13.83,12.6),(2.3,14.5,11.3),(12.4,13.8,11.2),(2.44,-15.52,3.79)]:
        g.trees.append((*SITE(x,y),h,rng.choice([0,1,4,5])))
    for s in (-1,1):
        for j in range(13):
            g.trees.append((*SITE(s*(2.13+.86*j),-16.82+rng.random()),rng.uniform(.56,1.19),rng.choice([0,1,4])))
        for j in range(105):
            x=s*rng.uniform(1.7,12.3)
            y=rng.uniform(-17.55,-16.82) if j<39 else rng.uniform(-16.81,-9.31)
            h=rng.uniform(.46,1.24)
            c=rng.choice(['dkgold','dkred','dkrose','dklamp','dkyellow'])
            g.flora.append(('bed_flower' if h<.8 else 'bed_leaf',*SITE(x,y),.03,rng.uniform(0,tau),h/(.32 if h<.8 else .3)))
    block(g,5.1,-12.44,.65,.64,.03,.56,'dkbase')
    cross(g,5.1,-12.44,.53,1.5,'dkwood')
    fence(g)


def custom_church(g,b,p):
    if b['id']!=232162582:return False
    g.volumes.append((b['id'],2,20.64))
    church(g)
    gardens(g)
    return True
