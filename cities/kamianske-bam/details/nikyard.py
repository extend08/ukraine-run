"""The shared yards of 36 and 38 Nikopolska. All distances in local metres."""
from math import atan2, cos, dist, pi, sin
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon, box, union_all

from src.district import BUILDINGS
from src.frontage import Elevation
from src.kit import bag, beam, bench, frame, rect
from src.wear import font

# Large-panel five-storeys of the Nikopolska quarter, all of the same series.
# Street View 2015: tan end walls with black seams, dark pebble long fronts.
PANEL_BLOCKS = {
    823981270: ('Нікопольська','38'),
    44280557: ('Нікопольська','30'),
    44280556: ('Нікопольська','34'),
    44280555: ('Нікопольська','32'),
}
# The side each block's entrances face, as an outward direction.
ENTRANCE = {823981270:(-1,0), 44280557:(-1,0), 44280556:(-1,0), 44280555:(0,-1)}


def nikyard_textures():
    """Weather-stained prefabricated slabs, faded paint and the dry soil of the paths."""
    noise = np.random.default_rng(823981270)
    def field(w,h):
        a = noise.normal(size=(h,w)).astype('float32')
        return np.array(Image.fromarray(a).resize((256,256),Image.Resampling.BICUBIC))
    def surface(rgb,shade):
        return Image.fromarray(np.clip(np.array(rgb)+shade[:,:,None],0,255).astype('uint8'))
    out = {}
    y = np.linspace(0,1,256)[:,None]
    # Ochre end-wall panels with wide black bitumen seams (Street View 2015).
    for i,color in enumerate([(178,160,122),(172,154,118),(184,167,129),(163,147,114)]):
        # Hairline bitumen seals, irregular dark runoff below failed joints.
        runoff = np.maximum(0,field(38,2)+.4*field(90,3))
        shade = (field(256,256)*8 + field(48,41)*3 + field(6,8)*4
                 - (1-y)**6*(13+runoff*17) - y**17*9)
        tile = surface(color,shade)
        pen = ImageDraw.Draw(tile)
        pen.line([(0,255),(0,0),(255,0)],fill='#1d1b19',width=9)
        pen.line([(255,0),(255,255),(0,255)],fill='#26231f',width=7)
        pen.line([(6,8),(250,8)],fill='#c8b68f',width=1)
        out['dk38p'+str(i)] = tile
    # The long fronts are faced with dark exposed-aggregate panels; the
    # window bands between them are a paler painted pink-beige.
    grit = np.random.default_rng(38)
    for i,color in enumerate([(118,108,98),(128,117,104),(110,103,96)]):
        shade = (field(256,256)*6 + field(32,32)*5 - (1-y)**7*12
                 + grit.normal(0,15,(256,256)) + (grit.random((256,256))<.06)*28)
        tile = surface(color,shade)
        pen = ImageDraw.Draw(tile)
        pen.line([(0,255),(0,0),(255,0)],fill='#2b2925',width=5)
        pen.line([(255,0),(255,255),(0,255)],fill='#45403a',width=3)
        out['dk38g'+str(i)] = tile
    out['dk38band'] = surface((176,152,138),field(256,256)*7 + field(24,24)*5 - (1-y)**8*10)
    out['dk38dust'] = surface((139,121,100),field(256,256)*16 + field(16,16)*6)
    # Kindergarten 29: pale mint paint over the panels, faint joints, chalky
    # patches where it has weathered (school site photographs, 1977 and later).
    wall = surface((186,207,186),field(256,256)*5 + field(20,20)*6 - y**9*10
                   + np.maximum(0,field(14,9)-.9)*16)
    pen = ImageDraw.Draw(wall)
    for k in (0,128):
        pen.line([(0,k),(255,k)],fill='#9fb39f',width=2)
    pen.line([(0,0),(0,255)],fill='#a5b8a4',width=2)
    out['dkkidwall'] = wall
    for key,(street,number) in PANEL_BLOCKS.items():
        sign = Image.new('RGB',(512,96),'#204976')
        pen = ImageDraw.Draw(sign)
        pen.rectangle((6,6,505,89),outline='#e8edf0',width=2)
        pen.text((256,45),street.upper()+'   '+number,anchor='mm',font=font(48),fill='#fcf6e4')
        out['dk%splate'%number] = sign.resize((512,128),Image.Resampling.LANCZOS)
    return out


def panel_block(g,key):
    """Entrances face the inner drive. Both short ends are blind."""
    house = next(b for b in BUILDINGS if b['id']==key)
    number = PANEL_BLOCKS[key][1]
    ex,ey = ENTRANCE[key]
    pts = list(Polygon(house['pts']).simplify(.12).exterior.coords)
    height = house['height'] or house['floors']*3.1+.45
    rise = (height-.52)/5
    rng = Random(key)
    for a,b in zip(pts,pts[1:]):
        angle = atan2(b[1]-a[1],b[0]-a[0])
        q = frame(*a,angle)
        def at(u,d=0):
            return q(u,-d)
        length = dist(a,b)
        if length<.5:
            continue
        facade = Elevation(g,at,length,house['id'],height,5,None)
        end = length < 13
        # Counter-clockwise footprint: the outward normal is (dy,-dx).
        nx,ny = (b[1]-a[1])/length,-(b[0]-a[0])/length
        entrance = not end and nx*ex+ny*ey>.7
        n = 4 if end else max(5,round(length/3.0))
        w = length/n
        facade.flat('dkwornbase',0,length,0,.57,0,2.36)
        facade.flat('dkmetal',0,length,.54,.60,.016)
        facade.flat('dkmetal',0,length,height-.12,height+.015,.035)
        for i in range(n):
            left = w*i
            mid = left+w/2
            for floor in range(5):
                base = floor*rise
                if end:
                    mat = 'dk38p'+str(rng.choice((0,0,1,2,3)))
                    facade.flat(mat,left,left+w,base+.56,min(height-.1,base+rise+.56))
                else:
                    mat = 'dk38g'+str(rng.choice((0,0,1,2)))
                    facade.flat(mat,left,left+w,base+.56,min(height-.1,base+rise+.56))
                    facade.flat('dk38band',left,left+w,base+.56+rise*.62,min(height-.1,base+rise*.94+.56),.006)
                if end:
                    continue
                stair = entrance and i%5==2
                if stair and not floor:
                    facade.entry(mid)
                    facade.flat('dkads'+str(i%3),mid+1.85,mid+2.66,1.3,2.18,.094)
                elif stair:
                    facade.window(mid,base+.22,1.32,1.57,1)
                elif floor and ((not entrance and i%5 in (1,3)) or (entrance and i%5==0)):
                    facade.loggia(mid,w-.33,base+.24,rise)
                else:
                    if floor>0 and rng.random()<.08:
                        facade.flat('dkpale',left+.05,left+w-.05,base+.62,base+rise+.5,.018)
                    facade.window(mid,base+1.12,1.93 if i%3 else 1.62,1.52)
                    if floor and rng.random()<.064:
                        facade.aircon(mid+.28,base+.36)
        if end:
            # A tall plinth of dark cast concrete, scrawled with graffiti.
            facade.flat('dkwornbase',0,length,.56,1.32,.012,2.36)
            facade.flat('dkdark',0,length,1.3,1.36,.02)
            for u in [0,w,2*w,3*w,length-.065]:
                facade.flat('dkmetal',u,u+.065,.18,height-.1,.022)
            for j in range(5):
                z = .56+rise*j
                facade.flat('dkdark',0,length,z-.035,z+.034,.019)
            for u in (1.8,5.4,8.7):
                facade.flat('dkbase',u,u+1.28,.13,.43,.036)
                facade.flat('dkmetal',u+.07,u+1.19,.19,.39,.056)
            facade.flat('dk%splate'%number,length-3.14,length-.78,3.58,4.14,.042)
            # External gas riser with two elbows and a dark shut-off collar.
            beam(g,'dkyellow',q(0,-.23,2.5),q(length,-.23,2.5),.037)
            beam(g,'dkyellow',q(.57,-.23,.04),q(.57,-.23,2.5),.048)
            beam(g,'dkmetal',q(.57,-.23,.7),q(.57,-.23,.91),.073)


def recycling(g,x,y,a,rng):
    """Three tapered open bins and a wire bottle cage, with a low concrete surround."""
    q = frame(x,y,a)
    def slab(u,v,w,d,lo,hi,mat,top=None):
        g.solid(rect(*q(u,v),w,d,a),lo,hi,mat,top)
    slab(0,0,6.4,2.65,0,.10,'dkfilth')
    g.solids.append(rect(*q(0,.18),6.27,1.82,a))
    slab(0,.99,6.23,.18,.1,1.34,'dkstuccowear','dkcon')
    for s in (-1,1):
        slab(3.09*s,.08,.15,1.96,.1,1.34,'dkeroded','dkcon')
    for i,u in enumerate((-2.32,-1.07,.18)):
        # The rim is wider than the foot. The dark recessed inner face is visible from a car.
        corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
        def ring(r,z):
            return [q(u+r*dx,.1+r*dy,z) for dx,dy in corners]
        foot,rim,inside = ring(.395,.10),ring(.512,1.16),ring(.42,.39)
        g.quad('dkmetal',*inside)
        for j in range(4):
            g.quad(('dkcon','dkwornbase','dkzinc')[i],foot[j-1],foot[j],rim[j],rim[j-1])
            g.quad('dkdark',inside[j],inside[j-1],rim[j-1],rim[j])
            beam(g,'dkoxide',rim[j-1],rim[j],.031)
        if i!=1:
            for k in range(3):
                bag(g,*q(u+.19*cos(k*2.1),.07+.21*sin(k*2.1)),.63,.23+rng.random()*.08,rng)
    cx = 1.99
    slab(cx,.1,1.57,1.32,.1,.19,'dkoxide')
    # Thin two-sided strips for the mesh. Solid angle iron at the edges.
    for j in range(4):
        edge = frame(*q(cx,.1),a+j*pi/2)
        w,d = (.77,.65) if j%2==0 else (.65,.77)
        def mesh(u,v,z,t):
            pts = [edge(u,-d,z),edge(v,-d,z),edge(v,-d,t),edge(u,-d,t)]
            g.quad('dkoxide',*pts)
            g.quad('dkoxide',*pts[::-1])
        beam(g,'dkoxide',edge(-w,-d,.12),edge(-w,-d,1.68),.036)
        beam(g,'dkoxide',edge(-w,-d,1.67),edge(w,-d,1.67),.025)
        for k in range(1,12):
            u = w*(k/6-1)
            mesh(u-.009,u+.009,.15,1.67)
            mesh(-w,w,.15+k*.125,.168+k*.125)
    for i in range(24):
        u,v = cx-.49+i%4*.32,-.33+(i//4)%3*.35
        slab(u,v,.305,.338,.19+(i//12)*.37,.56+(i//12)*.37,
             rng.choice(('dkbox','dkivory','dkpatina','dkbalc','dkblue')))
    for i in range(29):
        u,v = cx-.576+i%6*.224,-.392+(i//6)*.221
        h = rng.uniform(1.13,1.44)
        tint = rng.choice(('dkblue','dkmint','dkbalc','dkteal','dkgreen'))
        slab(u,v,.138,.143,.93,h,tint)
        slab(u,v,.15,.15,h-.18,h-.09,rng.choice(('dkred','dkcream','dkivory')))
        slab(u,v,.056,.056,h,h+.068,tint)
    bag(g,*q(.92,-.53),.1,.25,rng)
    slab(1.47,-.86,.53,.35,.1,.34,'dkbox')
    for i in range(13):
        u,v = rng.uniform(-2.9,2.7),rng.uniform(-1.18,-.84)
        slab(u,v,.13,.088,.1,.117,rng.choice(('dkivory','dkbox','dkblue')))


def yard_lamp(g,x,y,a,twin=False):
    q = frame(x,y,a)
    beam(g,'dkraw',q(0,0,0),q(0,0,7.8),.123)
    beam(g,'dkbalc',q(0,0,.07),q(0,0,1.31),.131)
    for s in ((1,-1) if twin else (1,)):
        beam(g,'dkoxide',q(0,0,7.5),q(.47*s,0,8.33),.037)
        beam(g,'dkmetal',q(.47*s,0,8.33),q(1.94*s,0,8.66),.038)
        for mat,z in [('dkbalc',8.589),('dkzinc',8.652)]:
            g.solid(rect(*q(2.03*s),.69,.267,a),z,z+.065,mat)


def paths(g):
    # Shortcuts across the grass worn through to pale dust. Do not cover the road surface.
    lines = [
        [(2014,663.4),(2017.3,667.1),(2021,670.4),(2025.6,672.3),(2030,672.5)],
        [(2017.8,680.4),(2020.2,675.1),(2021,670.4),(2021.4,665.8),(2022.8,661.6)],
        [(2016.7,675.6),(2021.3,680.2),(2025.9,683.5)],
        [(2023,661.6),(2030.4,659.9),(2036,660.2)],
        [(2016.3,692),(2010.7,698.1),(2007,705.2),(2004.1,711.6),(1991,719.5)]]
    walks = union_all([LineString(pts).buffer(.47+i%3*.09,quad_segs=2) for i,pts in enumerate(lines)])
    g.lid(walks,.066,'dk38dust',2.43)
    g.obstacles.append(walks)
    for x,y in [(2021,673.2),(2017.2,664),(2034.4,664.5),(2009.3,659.4)]:
        for r,z,mat in [(.62,.105,'dkraw'),(.44,.121,'dkoxide'),(.38,.14,'dkmetal')]:
            g.solid(list(Point(x,y).buffer(r,quad_segs=5).exterior.coords)[::-1],0,z,mat)
        for j in range(-2,3):
            g.solid(rect(x,y+.11*j,.58-.05*abs(j),.026),.14,.159,'dkzinc')
    return walks


def sandpit(g):
    q = frame(1998,719.6,.286)
    g.lid(Polygon(rect(*q(),3.54,3.54,.286)),.13,'dk38dust',1.25)
    for i,color in enumerate(('dkred','dkblue','dkflaked','dkgreen')):
        a = .286+i*pi/2
        edge = frame(*q(),a)
        g.solid(rect(*edge(0,1.77),3.6,.113,a),.02,.31,color)
        g.solid(rect(*edge(0,1.77),3.54,.24,a),.31,.36,'dkflaked')
    beam(g,'dkteal',q(0,0,.09),q(0,0,2.65),.078)
    def rim(i):
        return (*q(1.43*cos(i*pi/5),1.43*sin(i*pi/5),2.01),0,0)
    for i in range(10):
        tri = (rim(i),(*rim(i+1)[:3],1,0),(*q(0,0,2.7),.5,1))
        g.meshes['dkred' if i%2 else 'dkcream'].extend((tri,tri[::-1]))


def street_trees(g,rng):
    """Mature maples, limes and poplars close along the long fronts, taller
    than the five storeys, with a clipped hedge on the street side of No. 32."""
    for key,(nx0,ny0) in {823981270:(1,0),44280557:(1,0),44280556:(1,0),44280555:(0,1)}.items():
        house = next(b for b in BUILDINGS if b['id']==key)
        pts = list(Polygon(house['pts']).simplify(.12).exterior.coords)
        for a,b in zip(pts,pts[1:]):
            length = dist(a,b)
            if length<13:
                continue
            ux,uy = (b[0]-a[0])/length,(b[1]-a[1])/length
            nx,ny = uy,-ux
            front = nx*nx0+ny*ny0>.7
            back = nx*nx0+ny*ny0<-.7
            if not (front or back):
                continue
            s = rng.uniform(2,4)
            while s<length-2:
                off = rng.uniform(3.4,5.2) if front else rng.uniform(5.5,8.5)
                x,y = a[0]+ux*s+nx*off,a[1]+uy*s+ny*off
                g.trees.append((x,y,rng.uniform(13,19.5),rng.choice((0,0,2,1,4,5))))
                s += rng.uniform(4.2,6.4) if front else rng.uniform(7,11)
            if front and key==44280555:
                s = .8
                while s<length-.8:
                    x,y = a[0]+ux*s+nx*7.4,a[1]+uy*s+ny*7.4
                    g.trees.append((x+rng.uniform(-.15,.15),y,rng.uniform(1.15,1.5),3))
                    s += rng.uniform(1.0,1.3)


# The Khimik-2 garden plots east of Nikopolska (OSM way 547571828).
KHIMIK2 = [(2141.2,420.2),(2191.9,413.3),(2228.6,407.1),(2256.6,408.0),(2266.4,416.3),
           (2271.5,442.7),(2273.7,512.6),(2274.2,526.7),(2251.7,613.9),(2237.1,623.3),
           (2227.6,629.5),(2193.0,731.8),(2162.1,808.5),(2124.5,863.3),(2089.9,895.5),
           (2051.0,882.3),(2007.6,868.2),(2141.2,420.2)]


def allotments(g,rng):
    """A tall unclipped hedge along the lane, then apple, cherry and apricot
    trees over the plots. The huts disappear into the green."""
    from src.district import ROADS
    plots = Polygon(KHIMIK2).buffer(0)
    lanes = union_all([LineString(r['pts']).buffer(r['width']/2+1.1) for r in ROADS
                       if r['kind']!='tram' and LineString(r['pts']).distance(plots)<20])
    huts = union_all([f.buffer(1.6) for f in g.footprints if f.distance(plots)<5])
    nik = next(r for r in ROADS if r['id']==473539755)
    line = LineString(nik['pts'])
    # The hedge stands on the east side of the lane, behind a weedy verge.
    for side in (1,-1):
        s = 3.0
        while s<line.length-3:
            p,q = line.interpolate(s),line.interpolate(s+1)
            dx,dy = q.x-p.x,q.y-p.y
            x,y = p.x+dy*side*4.3,p.y-dx*side*4.3
            pt = Point(x,y)
            if plots.buffer(6).contains(pt) and not lanes.contains(pt) and not huts.contains(pt):
                if rng.random()<.86:
                    g.trees.append((x+rng.uniform(-.3,.3),y+rng.uniform(-.3,.3),rng.uniform(2.1,3.1),rng.choice((0,1,2,5))))
                if rng.random()<.07:
                    g.trees.append((x+dy*side*2.5,y-dx*side*2.5,rng.uniform(6,11),rng.choice((0,2,5))))
            s += rng.uniform(1.0,1.5)
    x0,y0,x1,y1 = plots.bounds
    y = y0+2
    while y<y1:
        x = x0+rng.uniform(0,4)
        while x<x1:
            pt = Point(x+rng.uniform(-2,2),y+rng.uniform(-2,2))
            if plots.contains(pt) and not lanes.contains(pt) and not huts.contains(pt):
                if rng.random()<.62:
                    g.trees.append((pt.x,pt.y,rng.uniform(3.6,7.5),rng.choice((0,2,5))))
                elif rng.random()<.5:
                    g.trees.append((pt.x,pt.y,rng.uniform(1.2,2.6),rng.choice((0,1,2,5))))
            x += rng.uniform(6.5,9.5)
        y += rng.uniform(6.5,9)


def water_tank(g,b,p):
    """The rusty riveted tank of the garden plots' well, about seven metres
    tall, half hidden behind an old walnut."""
    x,y = p.centroid.coords[0]
    def disc(r):
        return list(Point(x,y).buffer(r,quad_segs=6).exterior.coords)[::-1]
    g.solid(disc(1.05),0,2.4,'dkraw','dkcon')
    g.solid(disc(2.15),2.4,6.75,'dkoxide','dkrust')
    g.solid(disc(2.22),2.4,2.55,'dkrust')
    g.solid(disc(2.22),6.6,6.78,'dkrust','dkrust')
    for k in range(8):
        a = k*pi/4
        beam(g,'dkmetal',(x+2.25*cos(a),y+2.25*sin(a),6.78),(x+2.25*cos(a),y+2.25*sin(a),7.5),.018)
    for j in range(15):
        beam(g,'dkoxide',(x+2.2,y-.25,.4+j*.45),(x+2.2,y+.25,.4+j*.45),.018)
    beam(g,'dkoxide',(x+2.2,y-.25,.3),(x+2.2,y-.25,7.2),.025)
    beam(g,'dkoxide',(x+2.2,y+.25,.3),(x+2.2,y+.25,7.2),.025)
    g.trees.extend([(x-3.4,y+3.8,10.5,0),(x+1.5,y+4.6,8.2,2)])
    return True


def rubble(g,rng):
    """Dumped slabs and broken kerbs on the open ground east of No. 36."""
    for cx,cy,n in [(2031,641,9),(2016,634,6),(2034,627,7)]:
        for _ in range(n):
            x,y = cx+rng.uniform(-2.6,2.6),cy+rng.uniform(-1.8,1.8)
            a = rng.uniform(0,pi)
            w,d = rng.uniform(.5,1.9),rng.uniform(.3,1.1)
            z = rng.uniform(.05,.35)
            g.solid(rect(x,y,w,d,a),0,z,rng.choice(('dkcon','dkstone','dkivory','dkcon')),
                    rng.choice(('dkcon','dkivory','dkstone')))


def fences32(g,rng):
    """Plot fences of the private houses across the street from No. 30 and 32:
    corrugated sheet, concrete panels and boards between brick posts."""
    from itertools import pairwise
    from src.district import ROADS
    from src.kit import verge
    road = next(r for r in ROADS if r['id']==151769580)
    others = union_all([LineString(r['pts']).buffer(r['width']/2+1.0) for r in ROADS
                        if r['id']!=151769580 and r['kind']!='tram'])
    blocks = union_all([f.buffer(.3) for f in g.footprints])
    half = road['width']/2
    for a,b in pairwise(road['pts']):
        length = dist(a,b)
        if length<10 or (a[0]+b[0])/2<1828:
            continue
        theta = atan2(b[1]-a[1],b[0]-a[0])
        f = frame(a[0],a[1],theta)
        for side in (-1,1):
            fence = side*(half+1.6)
            if f(length/2,fence)[1]<f(length/2,0)[1]:
                continue
            u = 1.5
            while u<length-6:
                v = min(length-1.5,u+rng.uniform(8,12))
                line = LineString([f(u,fence),f(v,fence)])
                if not line.intersects(others) and not line.buffer(.2).intersects(blocks):
                    verge(g,f,u,v,fence,rng)
                u = v


def nikyard(g):
    rng = Random(44280553)
    rubble(g,rng)
    fences32(g,rng)
    # Concrete bin bay at the north end of No. 30, against the street.
    recycling(g,1988.5,861.8,pi,rng)
    for key in PANEL_BLOCKS:
        panel_block(g,key)
    street_trees(g,rng)
    allotments(g,rng)
    walks = paths(g)
    recycling(g,2045.5,665.4,.276+pi,rng)
    recycling(g,2002.6,741.6,1.85,rng)
    for x,y,a,twin in [(1961,640.8,-1.23,True),(2002.8,655.6,-1.23,True),
                       (2012.1,683.2,.3,False),(2036,675.7,-1.29,False),
                       (2010.4,718,.27,False),(1992.1,691.1,-1.29,False)]:
        yard_lamp(g,x,y,a,twin)
    # Pipe vents in the open ground between the side street and the stadium.
    for x,y in [(2036.5,650.6),(2037.3,650.8)]:
        beam(g,'dkfilth',(x,y,.03),(x,y,1.12),.094)
        g.solid(rect(x,y,.33,.33,.27),1.09,1.22,'dkblue')
    bench(g,2000,715,.32)
    sandpit(g)
    # Keep sight lines to both ends of the houses across the open corner.
    g.obstacles.extend([box(2008,648,2053,686),box(1990,690,2020,740)])
    g.trees.extend([
        (1901,628,13,5),(1915,633,12,2),(1937,639,16,4),(1968,646,13,0),
        (1984,652,16,4),(1998,657,12,0),(2005,661,15,2),(2011,668,7,5),
        (2012,680,10,0),(2013,686,8,0),(1997,690,18,4),(1989,694,16,1),
        (2003,700,10,2),(1991,706,17,1),(1994,711,17,4),(2006,714,13,0),
        (2003,728,11,5),(1996,735,14,2),(1995,741,16,1),(1993,752,17,4),
        (2027.3,689,11,0),(2024.2,702,9,2),(2017.2,726,12,0),(2043.3,677,8,2),
        (2048.7,681.3,11,0),(2051.2,664.3,12,5),(2049,649,13,0),
        (2024,647,8,0),(2028,642,11,2),(2017.5,652,7,0)])
    # Hedge fragments beneath the trees, separated by gaps into the yards.
    for start,end,count in [
        ((1964,644),(1974,648),6),((1979,651),(1984,653),4),
        ((1994,655.5),(2001,657.5),5),((2006,662.8),(2010,665.8),3),
        ((1980,638),(1999,644.7),8),((2011.3,677),(2012,683),3),
        ((2028.1,687.8),(2026.6,693.5),4),((2046.8,686),(2044,695.8),5),
        ((2023,648),(2029,643),5),((2048,648),(2051,657),6)]:
        for j in range(count):
            x,y = [a+(b-a)*j/(count-1)+rng.uniform(-.27,.27) for a,b in zip(start,end)]
            g.trees.append((x,y,rng.uniform(1.18,2.52),rng.choice((0,1,2,4,5))))
    # Scattered summer weeds on the path verges. Two thin intersecting sprays per tuft.
    area = box(1980,600,2065,740)
    hard = union_all([p for k in ('dkroad','dkpave','dkpath') for p in g.ground[k]
                      if p.intersects(area)]+[walks])
    for x,y,r in [(2037,652,9),(2021,672,3.3),(2010,662,2.1),(1995,644,1.5),
                  (2000,704,6),(1996,732,4),(2044,677.8,1.1),(2046,661,2.3),
                  (2028,636,12),(2044,628,8),(2016,645,6)]:
        for _ in range(int((22 if r>7 else 14)*r)):
            p = Point(x+r*rng.uniform(-1,1),y+r*rng.uniform(-1,1))
            if hard.distance(p)<.23:continue
            # Wormwood, burdock and dry grass stand knee-high on the open lot.
            h = rng.uniform(.4,1.15) if r>5 and rng.random()<.55 else rng.uniform(.16,.47)
            g.flora.append(('weed_tall' if h>.6 else 'weed',p.x,p.y,.02,rng.random()*2*pi,h/.45))
