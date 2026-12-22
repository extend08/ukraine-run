"""East verge of the tram bend at BAM. All lettering and posters are drawn locally."""
import math as m
from random import Random

from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon

from .district import rect
from .wear import font
from .yard import beam, frame


def stop_textures():
    rng = Random(691)
    textures = {}

    def poster(key, colour, size=(1024, 512)):
        nonlocal im, draw
        im = Image.new('RGB', size, colour)
        textures[key] = im
        draw = ImageDraw.Draw(im)

    def label(x, y, text, size, colour):
        draw.text((x, y), text, font=font(size), anchor='mm', fill=colour)

    im = draw = None
    paper, ink = '#f9f6e5', '#293336'
    poster('dksofa', '#e9db78')
    draw.polygon([(0, 0), (332, 0), (384, 512), (0, 512)], '#bc4431')
    draw.rectangle((17, 23, 319, 133), fill=paper)
    label(169, 68, 'МЕБЛІ', 82, '#508742')
    label(170, 115, 'ЗІ СКЛАДУ', 31, ink)
    label(175, 182, 'ЦІНА СЕЗОНУ', 43, paper)
    label(177, 294, '6 990', 151, '#713629')
    label(173, 288, '6 990', 151, paper)
    label(198, 389, 'грн', 58, paper)
    label(688, 58, 'КУТОВИЙ ДИВАН', 64, '#5f4737')
    # Perspective drawing of a section sofa with contrasting piping.
    draw.polygon([(382,328),(561,413),(998,337),(964,290),(537,239)], '#b5a865')
    draw.polygon([(411,219),(851,142),(971,196),(971,316),(547,387),(411,321)], '#453432')
    for j in range(4):
        x, y = 421+109*j, 207-19*j
        draw.polygon([(x,y),(x+3,y-33),(x+106,y-52),(x+112,y+25),(x+8,y+46)], '#b8a595')
        draw.polygon([(x+8,y+46),(x+112,y+25),(x+209,y+71),(x+108,y+94)], '#efdbc0')
        draw.line([(x+109,y+94),(x+209,y+71)], '#937864', 6)
    draw.polygon([(413,226),(517,276),(542,274),(543,365),(413,311)], '#614742')
    draw.polygon([(436,257),(509,293),(509,329),(434,299)], '#af9681')
    draw.rectangle((399, 427, 1001, 488), fill=paper)
    label(700, 455, 'ДОСТАВКА ПО МІСТУ', 49, '#ab3930')

    poster('dkcare', '#e6eff2')
    for n in range(5):
        draw.ellipse((-540+n*53,213+n*44,1200,873), fill=['#bddeed','#86b6ca','#558bb0','#40749a','#305d84'][n])
    # Graphic of two cupped hands around a heart for a local clinic.
    draw.ellipse((45,45,449,449), fill='#f9f9e9', outline='#7bb5d2', width=10)
    for side in (-1,1):
        x = 248 + side*49
        draw.ellipse((x-62,133,x+62,253), fill='#c54d46')
        draw.polygon([(248,321),(248+side*102,225),(248,173)], '#c54d46')
        draw.polygon([(248+side*x,y) for x,y in [(9,352),(9,324),(86,277),(124,221),(145,175),(139,275),(76,359)]], '#32789b')
    label(733,110,'РОДИННА',78,'#2a6398')
    label(733,199,'МЕДИЦИНА',82,'#2a6398')
    label(734,316,'ТУРБОТА ПРО ВАС',49,paper)
    label(743,411,'ПОРУЧ ІЗ ДОМОМ',45,paper)

    poster('dkpress', '#34648d', (512,128))
    label(256,60,'ПРЕСА   •   КАВА',68,paper)
    poster('dkstname', '#275881', (1024,128))
    label(512,60,'ДУНАЙСЬКА',84,paper)
    poster('dktimes', '#e4e4d8', (256,512))
    draw.rectangle((0,0,256,97), fill='#366687')
    label(128,46,'БАМ',70,paper)
    for n, name in enumerate(('22','22А','2')):
        y = 125+129*n
        label(66,y+15,name,51,'#223d59')
        label(171,y+15,'ТРАМВАЙ' if n==2 else 'АВТОБУС',21,ink)
        for j in range(3):
            label(128,y+53+j*17,'05    18    30    45    57',17,ink)
    poster('dkkpapers', '#343b3e', (512,256))
    for row in range(3):
        for col in range(8):
            x, y = 2+col*64, 3+row*85
            draw.rectangle((x,y,x+58,y+78), fill=rng.choice([paper,'#dab865','#a9bfca']))
            draw.rectangle((x+3,y+3,x+55,y+14), fill=rng.choice(['#9f322d','#246091','#819152']))
            draw.rectangle((x+5,y+19,x+31,y+51), fill=rng.choice(['#5a677b','#7b9685','#cf8052']))
            for j in range(12):
                draw.line((x+(34 if j<7 else 4),y+19+j*5,x+54,y+19+j*5),'#736557',2)
    for key, base, shades in [('dkwillow','#647737',['#92a348','#405328','#817d30','#b2b057']),
                              ('dkwshadow','#45542d',['#7d873e','#364529','#586f35','#606829'])]:
        poster(key, base, (256,256))
        for i in range(1650):
            x,y=rng.randrange(256),rng.randrange(256)
            draw.polygon([(x,y),(x+3,y+3),(x+rng.randrange(-6,8),y+rng.randrange(7,20))],rng.choice(shades))
    return textures


ANGLE = .271
L = frame(1799.94, 464.4, ANGLE)


def willow(g,x=1809.08,y=483.35,seed=4568):
    """Forked bole, arching branches and tapering curtains of narrow leaves."""
    rng = Random(seed)
    sprigs = Random(seed//7)
    local = frame(x, y, 0)
    g.solids.append(rect(*local(), .73, .69))
    beam(g,'dkwood',local(0,0,0),local(-.23,.09,3.4),.34)
    for i in range(12):
        a = i*2.4
        span = rng.uniform(3.3,5.4) if i<9 else rng.uniform(1.3,2.5)
        top = rng.uniform(7.8,9.65) if i<9 else rng.uniform(10,11.24)
        def at(r,h,theta=a):
            return local(m.cos(theta)*r,m.sin(theta)*r,h)
        fork = at(span*.48,top-.86)
        beam(g,'dkwood',at(.07,rng.uniform(1.8,3.1)),fork,.134 if i<9 else .11)
        for j in range(3):
            angle = a+(j-1)*.228
            length = span*rng.uniform(.8,1.09)
            crown = top+rng.uniform(-.4,.61)
            beam(g,'dkwood',fork,at(length*.93,crown-.52,angle),.062)
            for n in range(3):
                t = angle+rng.uniform(-.12,.12)
                radius = length+rng.uniform(-1.3,.84)
                z = crown+rng.uniform(-.52,.55)
                drop = min(z-1.09,rng.uniform(2.7,6.6))
                width = rng.uniform(.36,.92)
                rings = []
                for dr,h,w in [(-1.2,.18,.06),(-.38,0,.82),(.02,-.99,1),(.19,-drop*.62,.34),(.26,-drop*.88,.019)]:
                    centre = at(radius+dr,z+h,t)
                    rings.append([(centre[0]+m.cos(k*m.tau/5)*width*w,
                                   centre[1]+m.sin(k*m.tau/5)*width*w,centre[2]+rng.uniform(-.11,.11))
                                  for k in range(5)])
                for k in range(5):
                    mat='dkwillow' if rng.random()>.36 else 'dkwshadow'
                    for up,lo in zip(rings,rings[1:]):
                        g.quad(mat,lo[k-1],lo[k],up[k],up[k-1],.61,1.36)
                # A few light-catching, trailing shoots break up the outline.
                for _ in range(4):
                    x,y,h = sprigs.choice(rings[2])
                    dx,dy = sprigs.uniform(-.26,.26),sprigs.uniform(-.25,.23)
                    w = sprigs.uniform(.03,.09)
                    dz = min(h-.68,drop*sprigs.uniform(.64,1.22))
                    p,b=(x-w,y,h),(x+w,y,h)
                    c,d=(x+dx+w*.2,y+dy,h-dz),(x+dx-w*.2,y+dy,h-dz+.14)
                    g.quad('dkwillow',d,c,b,p,.11,2.1)
                    g.quad('dkwshadow',c,d,p,b,.11,2.1)


def market2010(g):
    """The little market by the tram bend, August 2010: a pawnshop pavilion
    under a blue sheet roof, a red-framed phone-parts kiosk, two grey gabled
    kiosks against a corrugated fence, on cracked asphalt."""
    a = .283
    def pavilion(x,y,w,d,h,wall,roof):
        q = frame(x,y,a)
        g.solid(rect(x,y,w,d,a),0,h,wall,roof)
        g.solids.append(rect(x,y,w,d,a))
        # Crates and sacks set out in front of the counter.
        if hasattr(g,'props'):
            g.props.append(['kiosk',*[round(c,2) for c in q(0,-d/2)],round(a-m.pi/2,3)])
        return q
    def face(q,mat,u0,u1,v,z0,z1):
        # Faces -v, the side towards the street corner.
        g.wall(mat,q(u0,v),q(u1,v),z0,z1)
    # Pawnshop: cream plaster, barred windows, blue mono-pitch roof.
    q = pavilion(1812.5,509.0,7.0,4.2,2.9,'dkstucco','dkzinc')
    g.quad('dkblue',(*q(-3.9,-2.95),2.85),(*q(3.9,-2.95),2.85),(*q(3.9,2.4),3.35),(*q(-3.9,2.4),3.35))
    g.quad('dkblue',(*q(-3.9,2.4),3.35),(*q(3.9,2.4),3.35),(*q(3.9,-2.95),2.85),(*q(-3.9,-2.95),2.85))
    g.wall('dkblue',q(-3.9,-2.95),q(3.9,-2.95),2.6,2.86)
    face(q,'dkwornbase',-3.5,3.5,-2.12,0,.45)
    for u in (-2.4,-.4):
        face(q,'dkdark',u-.75,u+.75,-2.13,1.0,2.15)
        for k in range(6):
            face(q,'dkmetal',u-.72+k*.29,u-.69+k*.29,-2.16,1.0,2.15)
    face(q,'dkpatina',1.0,2.0,-2.13,.05,2.2)
    face(q,'dkgold',-3.3,.9,-2.17,2.25,2.6)
    face(q,'dklombard',2.25,3.45,-2.17,.9,2.6)
    # Red steel portal of the phone kiosk, sign box on top.
    q = pavilion(1819.6,505.6,3.0,2.8,2.6,'dkivory','dkzinc')
    for u in (-1.62,1.62):
        g.solid(rect(*q(u,-1.45),.22,.22,a),0,3.75,'dkred')
    g.solid(rect(*q(0,-1.45),3.46,.5,a),3.05,3.75,'dkred')
    face(q,'dkmobil',-1.5,1.5,-1.71,3.12,3.68)
    face(q,'dkdark',-1.1,.2,-1.41,.9,2.2)
    face(q,'dkpatina',.45,1.2,-1.41,.05,2.15)
    # Grey gabled kiosks and the corrugated fence behind them.
    for x,y,w in ((1828.6,503.6,3.4),(1833.2,504.9,3.0)):
        q = pavilion(x,y,w,2.6,2.35,'dkribs','dkzinc')
        for s in (-1,1):
            g.quad('dkzinc',(*q(-w/2-.15,s*1.5),2.25),(*q(w/2+.15,s*1.5),2.25),(*q(w/2+.15,0),3.05),(*q(-w/2-.15,0),3.05))
            g.quad('dkzinc',(*q(-w/2-.15,0),3.05),(*q(w/2+.15,0),3.05),(*q(w/2+.15,s*1.5),2.25),(*q(-w/2-.15,s*1.5),2.25))
        for s in (-1,1):
            tri=((*q(s*w/2,-1.3),2.35,0,0),(*q(s*w/2,1.3),2.35,1,0),(*q(s*w/2,0),3.0,.5,1))
            g.meshes['dkribs'].extend((tri,tri[::-1]))
        face(q,'dkdark',-.9,.9,-1.31,.85,1.75)
        face(q,'dkmetal',-.95,.95,-1.33,.8,.86)
    f = frame(1826.0,509.0,a)
    g.wall('dkribs',f(0,0),f(15,0),0,2.05,6,1)
    g.wall('dkribs',f(15,0),f(0,0),0,2.05,6,1)
    g.solids.append(rect(*f(7.5,0),15,.12,a))
    # Cracked asphalt apron in front of the stalls.
    g.ground['dkpath'].append(Polygon(rect(*frame(1821.5,500.5,a)(),30,6.5,a)))


def street_asphalt(g):
    """Old patched asphalt from the carriageway to the hedge parapet in front
    of the ATB, and all round the stop, with the tram rails rolled into it
    (2010 panoramas: no verge grass here)."""
    from . import terrace
    at, local, W = terrace.frame()
    front = Polygon([at(-16, 25.75), at(W+14, 25.75), at(W+14, 35.5), at(-16, 35.5)])
    stop = Polygon([(1792.5, 484.0), (1812.0, 484.0), (1813.5, 530.0), (1791.0, 530.0)])
    pave = front.union(stop).difference(terrace.outline().buffer(.15))
    g.ground['dkpath'].append(pave)


def shelter_frame():
    """The stop stands on the pavement opposite the middle of the ATB, just
    past the steps down through the hedge (owner, December 2026). Its frame
    follows the tram track there, with the shelter's back clear of the hedge
    bed and its front clear of the tram."""
    from . import terrace
    from .district import TRAM
    at, local, W = terrace.frame()
    track = LineString(TRAM)
    q = track.interpolate(track.project(Point(at(W/2+5., 31.))))
    q2 = track.interpolate(track.project(q)+2.)
    tx, ty = q2.x-q.x, q2.y-q.y
    if ty < 0:
        tx, ty = -tx, -ty
    a = m.atan2(-tx, ty)
    x = 8.8   # track centre in the shelter frame: back panel 5.1 m off it
    return frame(q.x-(x*m.cos(a)-48.3*m.sin(a)), q.y-(x*m.sin(a)+48.3*m.cos(a)), a), a


def stop(g):
    street_asphalt(g)
    S, SA = shelter_frame()
    def sbox(x,y,w,d,z,t,mat,roof=None,block=False):
        p=rect(*S(x,y),w,d,SA)
        if block:g.solids.append(p)
        g.solid(p,z,t,mat,roof)
    def srod(a,b,r=.034,mat='dkmetal'):
        beam(g,mat,S(*a),S(*b),r)
    g.obstacles.append(Polygon([L(7,-3),L(24,-3),L(24,55),L(7,55)]))
    def box(x,y,w,d,z,t,mat,roof=None,block=False):
        p=rect(*L(x,y),w,d,ANGLE)
        if block:g.solids.append(p)
        g.solid(p,z,t,mat,roof)
    def rod(a,b,r=.034,mat='dkmetal'):
        beam(g,mat,L(*a),L(*b),r)

    # Independent supports, anti-poster stripes, rear frame and diagonal stays.
    # The furniture-store sign hangs high on a concrete line pole (2010).
    beam(g,'dkraw',(1809.5,480.3,0),(1809.5,480.3,9.2),.13)
    beam(g,'dkmetal',(1809.5,480.3,5.0),(1809.5,479.95,5.0),.04)
    sq=frame(1809.5,479.85,-.095)
    g.solid(rect(*sq(),1.25,.08,-.095),4.6,6.15,'dkyellow')
    g.wall('dkmebli',sq(-.62,-.045),sq(.62,-.045),4.65,6.1)
    for x,y,a,key in [(1817.1,470.7,-.283,'dkcare')]:
        q=frame(x,y,a)
        g.solids.append(rect(x,y,.69,.74,a))
        g.solid(rect(x,y,.69,.74,a),.02,.48,'dkbase')
        g.solid(rect(x,y,.39,.39,a),.4,4.38,'dkzinc')
        for j in range(7):
            g.solid(rect(x,y,.403,.403,a),.49+j*.188,.677+j*.188,'dkmetal' if j%2 else 'dkbalc')
        g.solid(rect(*q(0,-.23),6.26,.18,a),2.91,6.11,'dkmetal')
        g.wall(key,q(-3.06,-.328),q(3.06,-.328),2.98,6.04)
        for side in (-1,1):
            beam(g,'dkzinc',q(0,0,2.33),q(side*2.68,0,4.18),.067)
        for z in (3.14,4.43,5.89):
            beam(g,'dkzinc',q(-3,.01,z),q(3,.01,z),.058)
    willow(g,1820.0,486.0)
    market2010(g)
    # Blue fascia and shuttered side of the press kiosk.
    box(14.83,28.6,3.87,5.1,0,2.71,'dkbalc','dkzinc',True)
    box(14.83,28.6,3.92,5.16,.014,.43,'dkwornbase')
    box(14.66,28.6,4.6,5.54,2.63,3.18,'dkblue','dkzinc')
    g.wall('dkpress',L(12.58,25.818),L(16.74,25.818),2.687,3.12)
    g.wall('dkpress',L(12.35,30.51),L(12.35,26.69),2.675,3.13)
    g.wall('dkroll',L(13.64,26.041),L(16.06,26.041),.68,2.36)
    for y in (27.46,29.72):
        g.wall('dkmetal',L(12.88,y+1.04),L(12.88,y-1.04),.69,2.46)
        g.wall('dkkpapers',L(12.87,y+.95),L(12.87,y-.95),.79,2.35)
        box(12.75,y,.35,2.15,.68,.75,'dkzinc')
    # The shelter on the plain asphalt; its back to the hedge, the open
    # side to the tram, the stop sign on a post beside it.
    for y in (45.1,48.3,51.5):
        for x in (11.66,13.47):
            srod((x,y,.1),(x,y,2.69),.064,'dkteal')
            srod((x,y,2.22),(12.47,y,2.69),.035,'dkzinc')
    sbox(12.52,48.3,2.73,7.08,2.66,2.91,'dkblue','dkzinc')
    sbox(13.52,48.3,.097,6.51,.27,2.67,'dkpatina',block=True)
    g.wall('dkstname',S(11.625,51.47),S(11.625,45.13),2.16,2.67)
    for i in range(4):
        sbox(12.43+i*.127,48.3,.105,4.86,.536,.603,'dkflaked')
    for y in (46.12,48.3,50.48):
        sbox(12.61,y,.49,.09,.12,.54,'dkmetal')
    for h in (.75,.909):
        sbox(12.99,48.3,.077,4.86,h,h+.134,'dkflaked')
    g.solids.append(rect(*S(12.68,48.3),.67,4.89,SA))
    sbox(11.35,43.6,.095,.095,.06,3.2,'dkmetal')
    sbox(11.35,43.6,.72,.111,1.78,3.13,'dkblue')
    g.wall('dktimes',S(11.025,43.534),S(11.675,43.534),1.82,3.08)
    for y in (44.79,52.38):
        sbox(13.04,y,.45,.45,.12,.82,'dkpatina','dkdark')
        sbox(13.04,y,.47,.47,.78,.84,'dkoxide','dkdark')
    rng=Random(499)
    for x,y,h,k in [(18.9,17.8,6.6,0),(21.62,28.71,8.25,5),(17.47,34.96,8.6,4),
                    (16.05,39.34,9.08,1),(18.53,48.78,10.4,0),(15.33,55.3,8.74,5)]:
        g.trees.append((*L(x,y),h,k))
    for i in range(21):
        g.trees.append((*L(rng.uniform(17,19),32+i*.95),rng.uniform(.61,1.69),rng.choice((0,4,5))))
