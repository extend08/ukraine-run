"""Open steel school fences with working gates and a kindergarten play area."""
from math import atan2,dist,cos,sin,pi
from random import Random
from shapely import LineString, Polygon
from .district import rect
from .yard import frame,beam,bench

# Surveyed perimeter of kindergarten 29 (OSM 379083616), with a wicket on the
# south return and a double gate on the actual northern service drive.
GARDEN=[(1827.73,649.45),(1796.82,749),(1839.45,760.63),
        (1909.81,779.83),(1925.68,726.91),(1860.56,657.62),(1827.73,649.45)]

def fence(g,a,b,rng,school=False,tall=False):
    length=dist(a,b)
    if length<.4:return
    angle=atan2(b[1]-a[1],b[0]-a[0])
    count=max(1,round(length/(2.92 if school else 2.44)))
    pitch=length/count
    q=frame(*a,angle)
    h=3.38 if tall else (1.92 if school else 1.52)
    g.solids.append(rect(*q(length/2),length,.13,angle))
    # Thin two-sided silhouettes for narrow bars. Box sections for the posts
    # and top rails keep the outline readable when seen end-on.
    def strip(mat,x1,z1,x2,z2,w,d=0):
        m=atan2(z2-z1,x2-x1)
        dx=w*sin(m); dz=-w*cos(m)
        points=[q(x1+dx,d,z1+dz),q(x2+dx,d,z2+dz),q(x2-dx,d,z2-dz),q(x1-dx,d,z1-dz)]
        g.quad(mat,*points);g.quad(mat,*points[::-1])
    for i in range(count+1):
        x=i*pitch
        col='dkoxide' if rng.random()<.19 else 'dkgreen' if school else 'dkteal'
        g.solid(rect(*q(x),.116,.116,angle),0,h+.08,col)
        g.solid(rect(*q(x),.206,.206,angle),0,.24 if school else .38,'dkwornbase')
        if not i:continue
        u=x-pitch
        paint=rng.choice(['dkgreen','dkgreen','dkpatina','dkplinth'] if school else
                         ['dkteal','dkplinth','dkteal','dkfaded','dkgreen'])
        lower=.17 if school else .28
        if not school:
            g.solid(rect(*q(x-pitch/2),pitch,.17,angle),0,.166,'dkfilth','dkraw')
        beam(g,col,q(u,0,h-.07),q(x,0,h-.07),.032)
        strip('dkoxide',u,lower,x,lower,.035)
        n=round(pitch/(.20 if school else .151))
        if school:
            for step in range(1,round((h-.2)/.23)):
                z=lower+step*.225
                strip(paint,u,z,x,z,.007,-.01)
            if i%7==3:strip('dkoxide',u,.2,x,h-.07,.023)
        else:
            strip(paint,u,h-.34,x,h-.34,.022)
        slumped=rng.random()<.1
        for j in range(1,n):
            if rng.random()<.014:continue
            at=u+j*pitch/n
            off=(rng.random()-.5)*.14 if slumped else 0
            tint='dkoxide' if rng.random()<.102 else paint
            strip(tint,at,lower,at+off,h-.07 if school else h-.015,.0095 if school else .018)
            if not school and j%2==1:
                strip('dkbalc' if i%6==0 else 'dkgreen',at+off,h-.33,at+off,h-.1,.034,.008)

def wicket(g,a,b,rng,gate,half,school=False):
    line=LineString([a,b])
    length=line.length
    for lo,hi in [(0,gate-half),(gate+half,length)]:
        if hi<=lo:continue
        fence(g,line.interpolate(lo).coords[0],line.interpolate(hi).coords[0],rng,school)
    for d in (gate-half,gate+half):
        x,y=line.interpolate(d).coords[0]
        g.solid(rect(x,y,.31,.31),0,2.04,'dkstuccowear')
        g.solid(rect(x,y,.375,.375),2.04,2.135,'dkcon')
    return line.interpolate(gate).coords[0]

def stadium_rail(g,a,b,skip_start=False):
    """Low crossed rails seen from No. 36. Keep the two paths into the field open."""
    length=dist(a,b)
    angle=atan2(b[1]-a[1],b[0]-a[0])
    q=frame(*a,angle)
    g.solids.append(rect(*q(length/2),length,.14,angle))
    n=round(length/2.52)
    def joint(i,z):
        lean=.136 if i==4 else -.051 if i==2 else 0
        sag=.16 if i==3 else .06 if i%3==1 else .0
        return q(i*length/n+lean*z,0,z*(1-sag))
    for i in range(n+1):
        if i or not skip_start:
            beam(g,'dkoxide',joint(i,0),joint(i,1.43),.053)
            g.solid(rect(*q(i*length/n),.195,.195,angle),0,.21,'dkfilth')
        if i==0:continue
        for h in (.19,1.34):
            beam(g,'dkrust' if i%4==2 else 'dkrose',joint(i-1,h),joint(i,h),.034)
        for h,t in ((.20,1.32),(1.32,.20)):
            if i==7 and t<1:continue
            beam(g,'dkoxide' if i%3 else 'dkred',joint(i-1,h),joint(i,t),.024)

def playground(g):
    a=.283
    for x,y in [(1831.5,672),(1856,686),(1814.5,723)]:
        q=frame(x,y,a)
        g.lid(Polygon(rect(x,y,8,5,a)),.037,'dkearth',3.5)
        for v in (-1.8,1.8):
            for u in (-3.1,3.1):beam(g,'dkteal',q(u,v,.03),q(u,v,2.75),.059)
        g.solid(rect(x,y,6.85,4.1,a),2.64,2.83,'dkfaded','dkzinc')
        for j in range(16):
            u=-3.05+.39*j
            g.solid(rect(*q(u,1.8),.366,.08,a),.18,1.35,['dkfaded','dkyellow','dkflaked','dkgreen'][j%4])
        bench(g,*q(0,1),a)
        # Worn semicircular climbing ladder.
        for j in range(11):
            t=j*pi/10
            u,v=4.3+1.7*cos(t),.13+1.7*sin(t)
            beam(g,'dkyellow' if j%2 else 'dkred',q(u,-.58,v),q(u,.58,v),.038)
            if j:
                for s in (-.58,.58):beam(g,'dkgreen',q(prev[0],s,prev[1]),q(u,s,v),.052)
            prev=u,v
    for x,y in [(1842,679),(1876,700)]:
        q=frame(x,y,a)
        g.lid(Polygon(rect(x,y,3.36,3.36,a)),.09,'dkearth',1.6)
        for i in range(4):
            u,v=[(0,1.7),(1.7,0),(0,-1.7),(-1.7,0)][i]
            g.solid(rect(*q(u,v),3.52,.125,a+i*pi/2),0,.38,['dkblue','dkred','dkyellow','dkgreen'][i])
        beam(g,'dkfaded',q(0,0,0),q(0,0,2.49),.079)
        for i in range(8):
            def edge(k):return (*q(1.46*cos(k*pi/4),1.46*sin(k*pi/4),1.88),0,0)
            tri=(edge(i),edge(i+1),(*q(0,0,2.55),1,1))
            g.meshes[['dkblue','dkbalc','dkred','dkyellow'][i%4]].extend((tri,tri[::-1]))

def kid_yard(g,rng):
    """Kindergarten 29 after the site photographs: a big weeping willow, a
    white pipe goal on the worn lawn, half-buried tyres painted in turns, and
    the steel escape stair to the upper floor on the east end."""
    from .stop import willow
    willow(g,1820.5,693,2907)
    # Goal frame of welded pipe, painted white.
    q=frame(1893.2,700.5,.283+pi/2)
    for s in (-1.5,1.5):
        beam(g,'dkivory',q(s,0,0),q(s,0,2.0),.04)
        beam(g,'dkivory',q(s,0,0),q(s,-1.1,0.02),.03)
        beam(g,'dkivory',q(s,0,2.0),q(s,-1.1,0.02),.025)
    beam(g,'dkivory',q(-1.5,0,2.0),q(1.5,0,2.0),.04)
    beam(g,'dkivory',q(-1.5,-1.1,.02),q(1.5,-1.1,.02),.025)
    g.lid(Polygon(rect(*q(0,4.5),4.2,9,.283+pi/2)),.02,'dkearth',2.2)
    # A row of tyres sunk on edge, alternately blue, yellow, red and green.
    a=.283
    for i in range(9):
        c=frame(*frame(1849.5,697.4,a)(i*.86,0),a+pi/2)
        mat=('dkblue','dkyellow','dkred','dkgreen')[i%4]
        prev=None
        for j in range(9):
            t=j*pi/8
            p=c(0,.33*cos(t),.33*sin(t)-.05)
            if prev:beam(g,mat,prev,p,.105)
            prev=p
    # Steel escape stair along the east end, to a door on the upper floor.
    from .district import BUILDINGS
    from .frontage import Elevation
    house=next(b for b in BUILDINGS if b['id']==324330163)
    pts=list(Polygon(house['pts']).simplify(.12).exterior.coords)
    a0,b0=max(zip(pts,pts[1:]),key=lambda ab:(ab[0][0]+ab[1][0]))
    L=dist(a0,b0)
    ang=atan2(b0[1]-a0[1],b0[0]-a0[0])
    ux,uy=(b0[0]-a0[0])/L,(b0[1]-a0[1])/L
    def at(u,d,z):
        return (a0[0]+ux*u+uy*d,a0[1]+uy*u-ux*d,z)
    story=(8.2-.52)/2
    u0,u1=L*.5-6.8,L*.5-.4
    steps=18
    for k in range(steps):
        u=u0+(u1-u0)*k/steps
        z=story*(k+1)/steps
        x,y,_=at(u+.12,.62,0)
        g.solid(rect(x,y,.28,.95,ang),z-.035,z,'dkpatina','dkoxide')
    for d in (.12,1.12):
        beam(g,'dkpatina',at(u0,d,0),at(u1,d,story),.05)
        beam(g,'dkgreen',at(u0,d,.95),at(u1,d,story+.95),.025)
        for k in range(6):
            u=u0+(u1-u0)*k/5
            beam(g,'dkgreen',at(u,d,story*k/5),at(u,d,story*k/5+.95),.018)
    x,y,_=at(u1+.85,.62,0)
    g.solid(rect(x,y,1.7,1.05,ang),story-.06,story,'dkpatina','dkoxide')
    for u in (u1,u1+1.7):
        beam(g,'dkpatina',at(u,1.12,0),at(u,1.12,story),.045)
        beam(g,'dkgreen',at(u,1.12,story),at(u,1.12,story+.95),.025)
    beam(g,'dkgreen',at(u1+1.7,1.12,story+.95),at(u1,1.12,story+.95),.025)
    beam(g,'dkgreen',at(u1+1.7,1.12,story+.95),at(u1+1.7,.12,story+.95),.025)
    e=Elevation(g,lambda s,d=0:(a0[0]+ux*s+uy*d,a0[1]+uy*s-ux*d),L,324330163,8.2,2,None)
    e.flat('dkpatina',u1+.35,u1+1.35,story+.02,story+2.15,.09)
    e.flat('dkivory',u1+.27,u1+1.43,story+2.12,story+2.2,.08)
    g.solids.append(rect(*at(u0+(u1-u0)/2+.4,.62,0)[:2],u1-u0+1.8,1.2,ang))


def yards(g):
    rng=Random(379083616)
    for i,(a,b) in enumerate(zip(GARDEN,GARDEN[1:])):
        if i in (1,2):
            ln=LineString([a,b])
            fence(g,a if i==1 else ln.interpolate(3.45).coords[0],
                  b if i==2 else ln.interpolate(-3.45).coords[0],rng)
        elif i==5:
            gate=wicket(g,a,b,rng,15.1,2.42)
            g.ground['dkpave'].append(LineString([(1840.55,640.09),gate,(1849,694)]).buffer(1.78))
        elif i==4:
            wicket(g,a,b,rng,59,2.35)
        else:fence(g,a,b,rng)
    playground(g)
    kid_yard(g,rng)
    for x,y,h in [(1809,730,12),(1814,716,10),(1825,668,10),
                  (1834,655,9),(1840,656,11),(1856,660,12),(1860,665,8),
                  (1865,669,12),(1874,683,9),(1880,687,13),(1887,694,10),
                  (1894,703,10),(1900,710,11),(1915,734,9),(1832,683,9),
                  (1843,701,10),(1858,700,8),(1852,677,7),(1869,691,7)]:
        g.trees.append((x,y,h,rng.choice([0,1,4,5])))
    # The northern run is parallel to the road opposite No. 36. Openings at
    # the pitch approach, school-side steps and the paved footpath to the east.
    q=frame(1999.75,593.5,.258)
    def run(a,b,tall=False):fence(g,q(*a),q(*b),rng,True,tall)
    stadium_rail(g,q(-24.6,48),q(-14.1,48.9))
    stadium_rail(g,q(-8.8,49.35),q(19.8,51.9))
    stadium_rail(g,q(19.8,51.9),q(19.8,44),skip_start=True)
    run((23.8,40),(23.8,-45))
    run((23.8,-45),(12,-48))
    run((12,-48),(-18,-48))
    run((-18,-48),(-23,-42))
    run((-23,-42),(-23,-27))
    run((-23,31),(-24.6,48))
    for v in [-32.1,32.1]:run((-9,v),(9,v),True)
    g.solids.append(rect(*q(-18.6,2.03),.32,47.03,.258))
    g.ground['dkpath'].append(LineString([q(-11.5,52),q(-11.5,45),q(-9.3,38)]).buffer(1.38))
    for i in range(18):
        x,y=q(26+rng.random()*1.3,i*4.7-43)
        g.trees.append((x,y,rng.uniform(8,14),rng.choice([1,1,4,5])))
    for i in [-23,-20,-16,10,14,18]:
        g.trees.append((*q(i,45.2),rng.uniform(7,10),rng.choice([0,1,4,5])))
