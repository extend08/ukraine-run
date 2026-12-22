"""Street fixtures of BAM for tools/unreal/street_detail.py: what stands where."""
from math import atan2,cos,pi,radians,sin,tau

from shapely import LineString,Point
from street_detail import (BLUE,Frame,GOLD,IRON,PAPER,RED,RUST,bench,bicycle,bin_basket,pot,power_box)

# Rows of existing utility poles: first pole, direction, how many follow.
POLES=[(1847,322.7,1.857,4),(1827,392,1.857,2),(638,868,1.85,2),(1811,490,1.85,5)]
# The covered row with the wave roof on the lane in front of No. 45 (dunaiska.py).
COVERED=[(1847.72,325.46),(1855.35,299.56),(1861.3,301.32),(1853.67,327.22)]


def street_sites():
    # Survey positions from the game, the direction of view in degrees
    # counterclockwise from east, then fixture, ahead, right, facing the road.
    groups=[
        # North of the covered row; the impact test drives a car into this group.
        (1838.75,341.58,106.3,[(bench,3.68,4.04,0),(power_box,15.55,4.25,0),(bin_basket,9.,-9.1,1),
                           (bicycle,15.91,5.51,0),(pot,5.79,4.,0)]),
        (1917.5,666,286,[(pot,6.91,-2.07,1),(pot,6.97,-3.19,1),(bicycle,7.58,-4.51,1)]),
        (2027,660,147,[(power_box,10.39,3.43,1),(bench,9.,-.28,1),(bicycle,16.,7.24,0)]),
        (1925.64,383.49,42,[(bicycle,9.74,10.23,0),(pot,6.,7.98,0)]),
        (1931.2,364.7,113.5,[(pot,9.73,-4.67,1),(pot,9.73,-5.76,1),(bench,13.43,7.38,0),(power_box,14.25,-4.33,1)]),
        (1535.12,280.51,324,[(bin_basket,5.43,-3.22,0),(bicycle,8.,-1.1,0)])
    ]
    repairs=[
        dict(at=(1846.5,316),drain=True),dict(at=(1917.5,666)),dict(at=(2027,660)),
        dict(at=(1925.64,383.49),drain=True,road=368825659),  # The long side of the T at building 43.
        dict(at=(1931.2,364.7)),dict(at=(1535.12,280.51),drain=True,**{'from':-6}),dict(at=(1802.02,563.13),drain=True),
        *(dict(at=p) for p in [(1451,376),(1802.7,455),(1643,531),(1785,590),(746,1034),(620,848),(400,1804),
                               (478,1825),(1402,347),(1714,440),(1807,423)])]
    return dict(notices=POLES,keep_out=[COVERED],repairs=repairs,
                groups=[(x,y,radians(a),items) for x,y,a,items in groups])


def street_extras(m,world):
    # Short hanging lines along the narrow lane; anchor on the actual lamp posts.
    line=LineString(next(a['pts'] for a in world['roads'] if a['id']==474754267))
    lamps=[]
    for x,y,a,k in world['lights']:
        if k=='lamp' and 1498<x<1576 and 168<y<339 and abs(line.distance(Point(x,y))-5.5)<.23:
            lamps.append((x,y,a))
    for x,y,a in sorted(lamps):
        f=Frame(x,y,a)
        for k in range(7):
            t=k*tau/7
            p=f.shift(0,0,t)
            m.card(p,0,-.132,1.27,.128,.286,'dkads'+str(k%3))
        m.stats['posted lamps']+=1
    # ATB renovation. The posts, ads and counter occupy the existing footprint.
    q=Frame(1806.78,595.71,.28).shift(-10.36,-24.49,-pi/2)
    for y in [-1.79,1.52]:
        m.card(q,-y,3.178,.34,.84,.553,'dkgoods' if y>0 else 'dkbread')
    m.card(q,-.211,2.368,3.038,2.276,.506,'dkwaters')
    k=q.shift(-3.531,1.038)
    for x in [-.28,.28]:
        for s in [-1,1]:
            m.tube(RUST,k(x,s*.255,.128),k(x,0,1.294),.031,5,True)
    for s in [-1,1]:
        t=k.shift(0,0,0 if s<0 else pi)
        m.card(t,0,-.239,.277,.57,.943,'detail_print',2,.209)
    m.stats['summer boards']+=1
    # A pair of light-coloured stripe towels, sandals, and a carry bag under the parasols.
    a=atan2(760.27-698.42,2194.63-2209.69)
    bank=Frame((2209.69+2194.63)/2,(698.42+760.27)/2,a)
    for i in (0,3,5,7,9):
        p=bank.shift(-23.4+3.84*i+.655,9.81,m.r.uniform(-.25,.25),.045)
        stripe=[BLUE,(29,131,127),RED][i%3]
        for k in range(12):
            y=-.84+.141*k
            h=.012+m.r.random()*.005
            m.quad(stripe if k%3 else PAPER,p(-.372,y,.014),p(.372,y,.014),p(.372,y+.141,h),p(-.372,y+.141,h))
        bag=p.shift(.02,1.042)
        m.box(bag,0,0,0,.407,.201,.273,GOLD)
        m.box(bag,0,0,.259,.411,.207,.033,stripe)
        m.box(bag,0,0,.29,.366,.155,.005,IRON)
        for side in [-1,1]:
            for j in range(7):
                def edge(i):
                    return bag(.126*cos(i*pi/7),side*.093,.282+.145*sin(i*pi/7))
                m.tube((100,79,53),edge(j),edge(j+1),.014,4)
            s=p.shift(-.523+.096*side,-.588,m.r.uniform(-.2,.2))
            m.box(s,0,0,.003,.104,.267,.019,stripe)
            m.box(s,0,.057,.02,.109,.066,.043,PAPER)
        m.stats['beach sets']+=1
    # Waterline markers sit in the pond, clear of the swim ladder.
    for u in range(-23,24,4):
        f=bank.shift(u,-19.4+.42*sin(u*.17))
        m.spin(f,[(.087,-.027,None),(.152,.063,RED),(.132,.151,RED),(.081,.194,PAPER),(0,.212,RED)],24)
        m.stats['buoys']+=1
