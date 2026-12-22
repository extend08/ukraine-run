"""The unmarked apron between Dunaiska, the market and Nikopolska 36.
Local X runs up the service lane. All detailing is modelled geometry.
"""
import math as m
from random import Random
from shapely import Polygon, LineString, Point
from PIL import Image,ImageDraw
from .district import rect
from .yard import frame,beam
from .frontage import Elevation
from .wear import font

a=.28
L=frame(1806.78,595.71,a)

def corner_textures():
    result={}
    for key,title in [('dkbakery','ХЛІБ  •  БУЛОЧКИ'),('dkgoods','ПРОДУКТИ'),('dkwaters','НАПОЇ')]:
        im=Image.new('RGB',(512,96),'#d7c9a7')
        d=ImageDraw.Draw(im)
        d.rectangle((4,4,507,91),outline='#a97151',width=4)
        d.text((256,47),title,fill='#864932',font=font(47),anchor='mm')
        for side in [41,469]:
            for z in range(4):
                d.ellipse((side-17+4*z,30+8*z,side+8+4*z,42+8*z),fill='#c18340',outline='#91562d')
        result[key]=im.resize((512,128))
    im=Image.new('RGB',(256,256),'#a7a49a')
    d=ImageDraw.Draw(im)
    for i in range(0,256,6):
        d.line((0,i,256,i),fill='#75756d',width=2)
        d.line((0,i+2,256,i+2),fill='#d2cec0')
    result['dkroll']=im
    im=Image.new('RGB',(256,256),'#22486b')
    d=ImageDraw.Draw(im)
    for i in range(0,256,12):
        d.rectangle((i,0,i+5,256),fill='#30547a')
        d.line((i+6,0,i+6,256),fill='#183650',width=2)
    result['dkgate']=im
    # ATB on BAM, 2010: pale blue-grey profiled cladding above the shop
    # windows, a row of paper billboards, the blue sign over the door.
    rng=Random(2010)
    im=Image.new('RGB',(512,512),'#b9c3c6')
    d=ImageDraw.Draw(im)
    for x in range(0,512,16):
        d.rectangle((x,0,x+5,512),fill='#a9b3b7')
        d.line((x+6,0,x+6,512),fill='#d7dfe0',width=2)
    for _ in range(90):
        x=rng.randrange(512);y=rng.randrange(512)
        d.line((x,y,x+rng.randrange(-2,3),y+rng.randrange(20,120)),fill='#9aa2a2')
    result['dkatbclad']=im
    ads=[('#f4c22b','ЗНИЖКИ','до -30% на меблі','#1e4fa0'),
         ('#ffffff','Принципи АТБ','якість • ціна • асортимент','#c8261f'),
         ('#e33b2e','МОРОЗИВО','вершкове • пломбір','#ffffff'),
         ('#1f60b8','№1 в Україні','мобільний зв’язок','#ffffff'),
         ('#2f8a43','СВІЖИЙ ХЛІБ','щодня з 7:00','#ffffff'),
         ('#f0e8d0','КАВА 3 в 1','справжній смак','#6a3a1e')]
    for i,(bg,head,sub_,fg) in enumerate(ads):
        im=Image.new('RGB',(1024,512),bg)
        d=ImageDraw.Draw(im)
        d.rectangle((0,0,1023,511),outline='#e8e8e8',width=10)
        d.ellipse((620,140,980,500),fill=tuple(min(255,int(c*1.15)) for c in Image.new('RGB',(1,1),bg).getpixel((0,0))))
        d.text((360,170),head,font=font(118),anchor='mm',fill=fg)
        d.text((360,330),sub_,font=font(54),anchor='mm',fill=fg)
        for _ in range(260):
            x=rng.randrange(1024);y=rng.randrange(512)
            d.point((x,y),fill='#d8d4c8')
        result['dkad%d'%i]=im
    im=Image.new('RGB',(1024,256),'#1d4f9f')
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,1023,255),outline='#e7ecf2',width=8)
    d.text((560,130),'АТБ',font=font(190),anchor='mm',fill='#ffffff')
    d.text((556,126),'АТБ',font=font(190),anchor='mm',fill='#e2231a')
    d.ellipse((120,40,300,220),fill='#ffffff');d.ellipse((140,60,280,200),fill='#e2231a')
    result['dkatbsign']=im
    return result

def box(g,x,y,w,d,z,h,mat,roof=None):
    g.solid(rect(*L(x,y),w,d,a),z,h,mat,roof)

def kiosk(g):
    box(g,14.42,7.39,6.15,6.15,.03,2.87,'dkbrick','dkroof')
    box(g,14.42,7.39,6.28,6.31,.03,.22,'dkwornbase')
    box(g,14.42,7.39,6.48,6.52,2.81,3.33,'dkrust','dkzinc')
    # Front faces the junction. Rolls, shutters, steel door and faded valance.
    def face(mat,u,v,z,t,x=11.30,w=1,h=1):
        g.wall(mat,L(x,v),L(x,u),z,t,w,h)
    for lo,hi in [(4.44,5.44),(6.63,8.25),(8.31,10.36)]:
        face('dkdark',lo-.055,hi+.055,.94,2.55)
        face('dkflaked' if lo>6 else 'dkshutter',lo,hi,1,2.55,11.28)
        face('dkmetal',lo,hi,.92,1,11.23)
        for j in range(1,9):face('dkwornbase',lo,hi,1+j*.166,1.02+j*.166,11.24)
    face('dkdark',5.46,6.56,.15,2.45)
    face('dkshutter',5.51,6.47,.2,2.4,11.28)
    face('dkbalc',5.64,5.72,1.05,1.25,11.26)
    box(g,11.05,6.0,.8,1.48,.0,.19,'dkfilth')
    box(g,11.14,8.6,.49,1.97,.92,1.02,'dkflaked')
    for j,key in enumerate(['dkwaters','dkgoods','dkbakery']):
        lo=4.22+2.12*j
        face(key,lo,lo+2.04,2.87,3.28,11.14)
    box(g,14.42,7.39,6.57,6.62,3.31,3.39,'dkbase')
    g.quad('dkraw',L(10.39,4.0,2.38),L(11.4,4,2.81),L(11.4,10.78,2.81),L(10.39,10.78,2.38))
    face('dkyellow',4,10.78,2.15,2.39,10.39)
    for end in (4.12,10.66):
        beam(g,'dkmetal',L(10.39,end,2.29),L(11.35,end,2.08),.031)
    for k in range(5):
        g.wall('dkrust',L(11.62+k*1.14,4.29),L(12.62+k*1.14,4.29),.39,2.6)

def corner_building(g,b,p):
    if b['id']==379090640:
        kiosk(g)
        return True
    if b['id']!=-1:return False
    H=7.6
    g.volumes.append((-1,2,H))
    g.lid(p,H,'dkroof')
    for side,(start,end) in enumerate(zip(b['pts'],b['pts'][1:])):
        width=m.dist(start,end)
        dx,dy=[(end[i]-start[i])/width for i in (0,1)]
        def at(x,d=0):
            return start[0]+dx*x+dy*d,start[1]+dy*x-dx*d
        wall=Elevation(g,at,width,-1,H,2,'dkatb')
        if side in (0,3):
            atb_front(wall,width,side==3)
            continue
        wall.flat('dkfilth',0,width,0,H,0,4.2)
        n=round(width/3)
        step=width/n
        for i in range(n):
            x=i*step
            wall.flat('dkwornbase',x,x+.034,0,8.3,.028)
            wall.flat('dkdark',x+.04,x+step,4.65,6.05,.05)
            wall.window(x+.52*step,4.69,step-.12,1.33,14,.088)
            if i in (2,3,6,7,9):
                wall.aircon(x+.62,3.49);wall.aircon(x+1.65,3.49)
        for z in (1.5,3.1,4.56,6.09,H-.08):wall.flat('dkbase',0,width,z,z+.055,.09)
        wall.block('dkzinc',0,width,H-.04,H+.13,.28)
    # Clipped hedge in front of the shop, broken at the entrance.
    start,end=b['pts'][3],b['pts'][4]
    width=m.dist(start,end)
    dx,dy=[(end[i]-start[i])/width for i in (0,1)]
    rng=Random(574)
    # The hedge grows in a raised bed behind a low concrete kerb.
    # It lines the pavement by the tram track, well clear of the shop's
    # front drive, so from the street the hedge hides the plinth (2010).
    off=25.0
    for u0,u1 in ((.6,width/2-1.5),(width/2+1.5,width-.6)):
        bed=[(start[0]+dx*u+dy*d,start[1]+dy*u-dx*d) for u,d in ((u0,off-.8),(u1,off-.8),(u1,off+.8),(u0,off+.8),(u0,off-.8))]
        g.solid(bed,0,.24,'dkcon','dkearth')
        g.solids.append(bed)
    x=1.0
    while x<width-1.0:
        if abs(x-width/2)>2.2:
            g.trees.append((round(start[0]+dx*x+dy*off,2),round(start[1]+dy*x-dx*off,2),
                            round(rng.uniform(1.55,2.0),2),3))
        x+=rng.uniform(.9,1.2)
    # The broad old tree that stands over the hedge opposite the stop.
    u=(1784.7-start[0])*dx+(573.3-start[1])*dy
    g.trees.append((round(start[0]+dx*u+dy*(off+.3),2),round(start[1]+dy*u-dx*(off+.3),2),12.5,0))
    return True

def zabava(g,b,p):
    """The «Забава» shop east of the tram stop, seen behind the shelter in
    the August 2010 panorama (owner's name for it): one storey of white
    plaster, a long band of shop windows toward the stop, a red fascia with
    yellow letters."""
    H=4.4
    key=b['id']
    g.volumes.append((key,1,H))
    g.lid(p,H,'dkroof')
    pts=list(p.exterior.coords)
    front=max(((a,c) for a,c in zip(pts,pts[1:]) if (c[1]-a[1])/max(m.dist(a,c),1e-6)<-.6),
              key=lambda e:m.dist(*e))
    for a,c in zip(pts,pts[1:]):
        L=m.dist(a,c)
        if L<.5:continue
        dx,dy=(c[0]-a[0])/L,(c[1]-a[1])/L
        def at(x,d=0,a=a,dx=dx,dy=dy):
            return a[0]+dx*x+dy*d,a[1]+dy*x-dx*d
        wall=Elevation(g,at,L,key,H,1,None)
        wall.flat('dkstucco',0,L,0,H,0,2.4)
        wall.flat('dkbase',0,L,0,.5,.02,2.4)
        wall.flat('dkfilth',0,L,.5,1.3,.01,3.)
        shop=dy<-.6 or dx>.6   # the faces toward the stop and the street corner
        if shop and L>4:
            n=max(1,round(L/3.2))
            pitch=L/n
            for j in range(n):
                x=(j+.5)*pitch
                wall.window(x,.85,pitch-.32,2.05,14 if j%3 else 15,.09)
                wall.flat('dkstucco',x+pitch/2-.16,x+pitch/2+.16,.5,3.05,.12)
            wall.flat('dkivory',0,L,2.95,3.08,.1)
            wall.block('dkred',0,L,3.08,3.95,.22)
            if (a,c)==front:
                w=min(9.,L*.4)
                wall.flat('dkzabava',L*.62-w/2,L*.62+w/2,3.14,3.89,.24)
                wall.entry(L*.62,True)
            elif L>15:
                wall.flat('dkzabava',L*.5-3.4,L*.5+3.4,3.14,3.89,.24)
        else:
            for x in range(3,int(L)-2,7):
                wall.window(x,1.6,1.2,1.1,None,.06)
        wall.block('dkzinc',0,L,H-.06,H+.1,.2)
    return True


def atb_front(wall,L,main):
    """A shop front as in the August 2010 panoramas: dark plinth, a band of
    aluminium shop windows, pale ribbed cladding with paper billboards."""
    H=wall.H
    wall.flat('dkbase',0,L,0,.38,.02,3)
    n=max(1,round(L/3.1))
    pitch=L/n
    door=n//2 if main else -1
    for j in range(n):
        x=(j+.5)*pitch
        if j==door:
            wall.window(x,.05,pitch*.8,2.55,12)
            wall.flat('dkmetal',x-.05,x+.05,.05,2.62,.10)
        else:
            wall.window(x,.42,pitch-.16,2.7,15)
        wall.flat('dkmetal',j*pitch-.05,j*pitch+.05,.38,3.25,.09)
    wall.flat('dkmetal',0,L,3.18,3.52,.085)
    wall.flat('dkatbclad',0,L,3.52,H-.12,.02,2.2)
    wall.block('dkmetal',0,L,H-.14,H+.05,.22)
    # Billboards on steel frames along the cladding.
    k=0
    w=5.2
    x=1.2
    while x+w<L-1.0:
        if main and abs(x+w/2-L/2)<w*.7:
            x+=w+.5
            continue
        wall.flat('dkad%d'%((k+(0 if main else 3))%6),x,x+w,3.95,6.55,.16)
        wall.block('dkmetal',x-.05,x+w+.05,3.89,3.95,.2)
        wall.block('dkmetal',x-.05,x+w+.05,6.55,6.61,.2)
        k+=1
        x+=w+.5
    if main:
        c=L/2
        wall.block('dkmetal',c-3.1,c+3.1,3.55,5.0,.38)
        wall.flat('dkatbsign',c-3.0,c+3.0,3.6,4.95,.39)

def junction(g):
    rng=Random(3957)
    # Uneven carriageway. A branch goes left along No.39, one turns into
    # the loading gate and a narrower lane continues past the kiosk to 36.
    outline=[(-43,-4.6),(-36,-3.15),(-26,-3.02),(-19,-3.44),(-16.18,-5.34),
        (-15.8,-8.4),(-10.96,-8.4),(-10.9,-6.9),(-8.6,-5.9),(-6.2,-4.7),
        (-5.1,-3.9),(-4.5,-2.98),(-2.4,-2.63),(-1.1,-7.1),(5.7,-7.1),
        (5,-3.6),(7.52,-2.32),(18.3,-1.54),(29.2,-.97),(34,1.87),
        (27,4.28),(20,4.16),(17.31,3.84),(11.6,3.73),(7.97,3.56),
        (5.83,4.96),(1.83,7.12),(.86,10.29),(-4.18,10.29),(-4.79,7.5),
        (-5.75,6.43),(-9.89,5.94),(-13.57,4.45),(-15.1,3.64),(-17.7,2.6),
        (-21.8,2.36),(-32,2.05),(-35,2.71),(-39,4.26),(-42,4.83)]
    road=Polygon([L(*pt)for pt in outline]).buffer(0)
    g.ground['dkroad'].append(road)
    g.obstacles.append(road.buffer(1))
    g.ground['dkpath'].append(road.buffer(1.33))
    for points in [[(-24,2.5),(-17,2.6),(-10,5),(-10,9.4),(-24,9.4)],
                   [(4,2.5),(20,2.9),(20,10.7),(15,12.4),(8.85,10.32),(3.2,6.21)],
                   [(-11,-3.5),(-5.2,-2.33),(-1.6,-2.82),(-.94,-9.0),(-11,-9.6)]]:
        g.lid(Polygon([L(*p) for p in points]),.073,'dkfilth',3.2)
    # Blue delivery gate on the irregular boundary of the white concrete yard.
    for x0,x1,gate in [(-9.22,-1.12,False),(5.52,6.3,True),(6.3,13.7,False)]:
        y=-6.48 if x0<0 else -6.91
        width=x1-x0
        g.solids.append(rect(*L((x0+x1)/2,y),width,.19,a))
        n=max(1,round(width/2.13))
        for j in range(n):
            x=x0+width*(j+.5)/n
            box(g,x,y,width/n-.035,.19,0,2.43,'dkgate' if gate else 'dkpale')
            if not gate:
                for z in (1.54,1.81,2.07,2.31):
                    box(g,x,y+.09,width/n-.031,.076,z,z+.052,'dkbalc')
            else:
                box(g,x,y+.103,width/n-.02,.06,1.79,2.42,'dkblue')
        for x in (x0,x1):box(g,x,y,.155,.255,0,2.52,'dkblue' if gate else 'dkwornbase')
    # Return wall runs along the market approach. The parked green sedan
    # stands in front of paired blue gates, parallel to the kerb.
    for y0,y1 in [(-6.48,-8.61),(-8.61,-10.74),(-10.74,-13.25)]:
        box(g,-9.21,(y0+y1)/2,.17,y0-y1-.04,0,2.42,'dkgate')
        box(g,-9.30,(y0+y1)/2,.07,y0-y1-.03,1.81,2.42,'dkblue')
        box(g,-9.24,y0,.16,.12,.02,2.54,'dkblue')
    g.solids.append(rect(*L(-9.21,-9.865),.19,6.77,a))
    g.ground['dkroad'].append(Polygon(rect(*L(-11.7,-7.28),4.52,7.45,a)))
    g.ground['dkroad'].append(Polygon(rect(*L(-9.14,5.19),4.13,7.14,a)))
    beam(g,'dkyellow',L(-9.23,-6.2,2.64),L(-1.28,-6.2,2.64),.029)
    for x in (-6.75,-1.3):beam(g,'dkoxide',L(x,-6.2,.07),L(x,-6.2,2.64),.032)
    # Tangled overhead wires, one street lamp and a whitewashed pole.
    poles=[(-34,3.2),(-5.49,7.98),(-1.39,-6.07),(15.02,-4.54),(33.4,7.17)]
    for k,(x,y) in enumerate(poles):
        box(g,x,y,.185,.185,.0,8.8,'dkfilth')
        box(g,x,y,.19,.19,0,1.23,'dkpale')
        if k==2:
            beam(g,'dkmetal',L(x,y,7.14),L(x,y+1.93,7.81),.04)
            box(g,x,y+2.12,.25,.68,7.76,7.89,'dkmetal')
        if k==1:
            g.wall('dkads0',L(x-.102,y+.122),L(x-.102,y-.122),1.09,1.49)
        for i in range(2):
            box(g,x,y,.29,.47,7.23+i*.36,7.275+i*.36,'dkmetal')
    for p,q in [(0,1),(1,2),(2,3),(3,4),(1,4)]:
        for y in (-.14,.14):
            def at(t):
                start,end=poles[p],poles[q]
                return L(start[0]+(end[0]-start[0])*t,start[1]+(end[1]-start[1])*t+y,7.48+y-.61*m.sin(t*m.pi))
            for j in range(8):beam(g,'dkmetal',at(j/8),at((j+1)/8),.013)
    # Worn cast-iron covers, gravel shoulders and the broken edge at No.39.
    for x,y in [(-15.38,4.18),(-31.1,-3.12),(-1.64,2.22)]:
        c=Point(*L(x,y))
        for j,(r,mat) in enumerate([(.55,'dkraw'),(.416,'dkmetal'),(.367,'dkbase'),(.28,'dkwornbase')]):
            g.lid(c.buffer(r,quad_segs=6),.115+j*.009,mat,1)
        for i in range(-3,4):
            beam(g,'dkmetal',L(x-.17,y+i*.068,.147),L(x+.17,y+i*.068,.147),.011)
    for x,y,r in [(-17,2.87,.63),(-15.7,3.66,1.13),(-8.97,1.34,.48),(1.07,-.2,.33),
                  (-32.7,.05,.52),(-34.52,-1.4,.75),(-28,1.78,.29),(-14.48,-1.9,.59),
                  (-15.32,-2.38,.26),(6.07,2.65,.64),(8.18,3,.38),(17,.2,.44)]:
        pts=[]
        for i in range(31):
            d=r*rng.uniform(.82,1.18)
            pts.append((d*m.cos(m.tau*i/31),.56*d*m.sin(m.tau*i/31)))
        for j,(sz,mat) in enumerate([(1.14,'dkfilth'),(1,'dkraw'),(.96,'dkrubble')]):
            g.lid(Polygon([L(x+dx*sz,y+dy*sz) for dx,dy in pts]),.096+.003*j,mat,1.36)
    for x,y,h in [(-30,5,11),(-26.7,7,9),(-6.83,14.2,9.4),(-8.3,17.6,14.7),(-7.3,22.7,12.67),(6.19,17,14.65),(-4.4,15,10),(-6.8,11,9.4),(-4.9,9.6,1.87),
                  (3.9,12.8,8.8),(5.6,11.2,6),(9.7,12,9),(18.9,11.5,5.5),
                  (23.7,12.3,10.9),(29.5,9.57,10),(38.3,13.4,9.2),(46.55,16.18,11),
                  (10.2,-4.45,7.82),(12.7,-4.82,10.05),(11.54,-3.88,2.68),
                  (21.32,-4.49,10.4),(24.31,-3.06,13),(28.5,-3.67,11),(31,-4.9,8.7),
                  (35.19,-3.97,14.1),(41.23,-2.67,11),(46.86,-4.21,12),(51,-4.95,9)]:
        g.trees.append((*L(x,y),h,rng.choice([1,4,5,0])))
    for x,y,dx,dy in [(-33,4,8,.71),(-34,-5.12,9,.25),(-6.7,-5.84,5,.08),(7.46,-5.42,7,.15),
                       (18.4,6.56,26,.28),(25,-3.02,16,-.08),(-6.77,9.22,2,.22)]:
        for i in range(round(dx*1.8)):
            t=rng.random()
            g.trees.append((*L(x+dx*t,y+t*dy+rng.uniform(-.41,.41)),rng.uniform(.61,2.32),rng.choice([0,2,4,5])))

    for x,y in [(4,18),(8,19),(16,25),(24,29),(31,29),(41,34),(45,38),
                (34,8),(57,12),(63,10),(69,7),(75,8),(79,9),(89,-6),(99,-6)]:
        g.trees.append((*L(x,y),rng.uniform(8.3,14.7),rng.choice([0,1,4,5])))
