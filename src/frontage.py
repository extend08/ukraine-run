"""Facade geometry in metres, in a local frame along each surveyed exterior wall."""
import math
import random
from shapely import Polygon

NIKOPOL=44280553
DUNAI=44280543
TOWERS={44280548,324333739}
SCHOOLS={324330163,324333736,324333733,324345385,44003852,42714875,324333737,324333734,42067500,41359678}
TITLES={44280554:'dk39'}

class Elevation:
    def __init__(self,scene,at,length,key,height,floors,sign):
        self.g=scene
        self.at=at
        self.L=length
        self.key=key
        self.H=height
        self.n=floors
        self.sign=sign or TITLES.get(key)
        self.rng=random.Random(key*17+int(at(0)[0]*100))
        self.story=(height-.52)/floors

    def flat(self,mat,left,right,z,t,d=0,repeat=None):
        if right<=left or t<=z:return
        w,h=((right-left)/repeat,(t-z)/repeat) if repeat else (1,1)
        self.g.wall(mat,self.at(left,d),self.at(right,d),z,t,w,h)

    def block(self,mat,left,right,z,t,d,back=.01,top=None):
        at=self.at
        self.g.solid([at(left,d),at(right,d),at(right,back),at(left,back),at(left,d)],z,t,mat,top)
        self.g.quad(mat,(*at(left,back),z),(*at(right,back),z),(*at(right,d),z),(*at(left,d),z))

    def window(self,x,z,w,h,index=None,depth=.067):
        k=self.rng.randrange(12) if index is None else index
        p=self.at(x-w/2,depth);q=self.at(x+w/2,depth)
        u=(k%4)*.25+.002;v=.75-(k//4)*.25+.002
        a,b,c,d=(*p,z,u,v),(*q,z,u+.246,v),(*q,z+h,u+.246,v+.246),(*p,z+h,u,v+.246)
        self.g.meshes['dkglass'].extend(((a,b,c),(a,c,d)))
        # Kindergarten 29 keeps white painted timber frames in its ribbons.
        self.flat('dkivory' if self.key==324330163 else 'dkmetal',x-w/2-.025,x+w/2+.025,z-.064,z+h+.028,depth-.019)
        if depth<.2:
            self.flat('dkstone',x-w/2-.06,x+w/2+.06,z-.096,z-.034,depth+.033)

    def loggia(self,x,width,floor,rise,tower=False):
        # Shadowed loggias, open steel balustrades and later glazing conversions.
        rnd=self.rng
        left=x-width/2;right=x+width/2
        d=.76 if tower else .98
        self.flat('dkbase',left,right,floor,floor+rise,.10)
        bottom=floor+.10
        style=rnd.randrange(10)
        self.block('dkcon',left-.045,right+.045,floor-.11,bottom,d+.04,.03,'dkstone')
        self.g.wall('dkstucco',self.at(left,.02),self.at(left,d),bottom,floor+rise)
        self.g.wall('dkstucco',self.at(right,d),self.at(right,.02),bottom,floor+rise)
        for edge in (left,right):
            self.flat('dkbalc',edge-.046,edge+.046,bottom,floor+rise,d+.012)
        if style<3:
            self.window(x,floor+.42,width*.74,2.13,5,.155)
            self.flat('dkmetal',left,right,floor+1.15,floor+1.21,d)
            if style==0:
                for j in range(20):
                    s=left+.1+(width-.2)*j/19
                    self.flat('dkmetal',s-.017,s+.017,bottom,floor+1.17,d)
                if rnd.random()<(.2 if tower else .6):
                    self.flat(rnd.choice(['dkblue','dkfaded','dkrose']),x-.7,x+.28,floor+.59,floor+1.19,d+.03)
            else:
                self.flat('dkribs' if style==1 else 'dkbalc',left,right,bottom,floor+1.14,d)
        else:
            # The towers of 41-A in 2010: grey concrete parapets almost all
            # the way up, glazed by the tenants in white or wooden frames.
            mat=(rnd.choice(['dkcon']*7+['dkbalc','dkbalc','dkstucco','dkribs']) if tower else
                 rnd.choice(['dkstucco','dkcon','dkribs','dkfaded','dkbalc','dkcon','dkflaked','dkpale','dkrust','dkwood','dkribs']))
            self.flat(mat,left,right,bottom,floor+1.17,d)
            self.window(x,floor+1.17,width-.12,rise-1.34,rnd.randrange(12,16),d+.035)
            self.flat('dkbase',left,right,floor+rise-.20,floor+rise-.11,d+.012)
            for j in (1,2,3):
                s=left+j*width/4
                self.flat('dkcon',s-.012,s+.012,bottom,floor+1.17,d+.024)

    def balcony(self,x,width,floor,rise,deep=1.12):
        """A cantilevered slab with a cast concrete parapet, as on the brick
        nine-storeys of BAM. Most were glazed by the tenants in wood, some
        stay open with washing on a line, a few are clad in sheet."""
        rnd=self.rng
        l,r=x-width/2,x+width/2
        top=floor+1.08
        ceiling=floor+rise-.12
        # The wall behind: balcony door and a window beside it.
        self.window(x-width*.25,floor+.10,.78,2.24,rnd.randrange(12),.03)
        self.window(x+width*.14,floor+.92,width*.42,1.42,None,.03)
        self.block('dkcon',l-.06,r+.06,floor-.12,floor+.06,deep+.04,0,'dkstone')
        roll=rnd.random()
        # Cast parapets gone grey and streaked; a few clad in sheet or boards.
        skin=rnd.choice(['dkfilth','dkfilth','dkcon']) if roll<.78 else rnd.choice(['dkribs','dkflaked','dkeroded','dkribs','dkfaded','dkrust'])
        self.block(skin,l-.06,r+.06,floor+.06,top,deep+.04,deep-.05,'dkcon')
        for a,b in ((l-.06,l+.03),(r-.03,r+.06)):
            self.block(skin,a,b,floor+.06,top,deep-.05,0,'dkcon')
        # Rust and water stains run down from the slab edge.
        if rnd.random()<.45:
            s=rnd.uniform(l+.2,r-.4)
            self.flat('dkrust',s,s+rnd.uniform(.08,.22),floor-.9,floor-.12,.008)
        kind=rnd.random()
        if kind<.5:
            # Home-made wooden glazing on the parapet, sides boarded.
            wood=rnd.choice(['dkivory','dkflaked','dkfaded','dkwood','dkblue','dkivory','dkflaked'])
            self.window(x,top+.03,width-.14,ceiling-top-.05,rnd.randrange(12,16),deep-.02)
            n=max(2,round(width/.75))
            for j in range(n+1):
                s=l+.04+(width-.08)*j/n
                self.flat(wood,s-.035,s+.035,top,ceiling,deep)
            self.flat(wood,l,r,top,top+.07,deep+.005)
            self.flat(wood,l,r,ceiling-.07,ceiling,deep+.005)
            for e in (l-.02,r+.02):
                self.g.wall(wood,self.at(e,.02),self.at(e,deep),top,ceiling)
                self.g.wall(wood,self.at(e,deep),self.at(e,.02),top,ceiling)
            self.block('dkzinc',l-.09,r+.09,ceiling,ceiling+.05,deep+.13,0)
        elif kind<.78:
            # Open: a washing line and whatever is kept outside.
            line=top+.55
            for e in (l+.12,r-.15):
                self.flat('dkmetal',e,e+.03,top,line+.02,deep-.1)
            self.flat('dkmetal',l+.12,r-.12,line,line+.015,deep-.1)
            for k in range(rnd.randrange(0,4)):
                s=rnd.uniform(l+.3,r-.6);w=rnd.uniform(.25,.55)
                c=rnd.choice(['dkivory','dkred','dkblue','dkcream','dkrose','dkteal'])
                self.flat(c,s,s+w,line-rnd.uniform(.35,.7),line,deep-.11)
            if rnd.random()<.5:
                self.block(rnd.choice(['dkwood','dkraw','dkrust']),l+.15,l+.75,floor+.06,floor+.62,deep-.12,.25)
        elif kind<.9:
            # Clad in corrugated sheet with a small window.
            sheet=rnd.choice(['dkribs','dkrust','dkzinc'])
            self.flat(sheet,l,r,top,ceiling,deep)
            for e in (l-.02,r+.02):
                self.g.wall(sheet,self.at(e,.02),self.at(e,deep),top,ceiling)
                self.g.wall(sheet,self.at(e,deep),self.at(e,.02),top,ceiling)
            self.window(x+rnd.uniform(-.3,.3),top+.35,.9,.95,rnd.randrange(12,16),deep+.02)
        else:
            # Later steel-framed glazing.
            self.window(x,top+.03,width-.12,ceiling-top-.05,5,deep-.02)
            for e in (l-.02,r+.02):
                self.g.wall('dkbalc',self.at(e,.02),self.at(e,deep),top,ceiling)
                self.g.wall('dkbalc',self.at(e,deep),self.at(e,.02),top,ceiling)

    def vents(self,z,pitch=1.72,size=.4):
        """The row of square ventilation holes under the eaves of a brick block."""
        n=max(1,round(self.L/pitch))
        for k in range(n):
            x=(k+.5)*self.L/n
            self.flat('dkdark',x-size/2,x+size/2,z,z+size,.006)
            self.flat('dkcon',x-size/2-.05,x+size/2+.05,z-.06,z,.03)
            if self.rng.random()<.3:
                self.flat('dkfilth',x-.1,x+.1,z-.9,z-.06,.008)

    def aircon(self,x,z):
        self.block('dkbalc',x-.42,x+.42,z,z+.56,.45)
        self.flat('dkunit',x-.42,x+.42,z,z+.56,.461)
        for q in (x-.26,x+.26):
            self.flat('dkmetal',q-.033,q+.033,z-.19,z,.16)

    def entry(self,x,paired=False):
        w=2.53 if paired else 1.68
        self.flat('dkbase',x-w,x+w,0,2.89,.12)
        self.block('dkraw',x-w-.15,x+w+.15,2.86,3.12,1.98,.01,'dkroof')
        self.flat('dkcon',x-w-.16,x+w+.16,2.78,2.86,2)
        for a in [-w+.08,w-.08]+([0] if paired else []):
            if self.key==324330163:
                # Thin steel posts painted green, as on the kindergarten porch.
                self.block('dkgreen',x+a-.05,x+a+.05,.08,2.87,1.84,1.74)
            else:
                self.block('dkeroded',x+a-.089,x+a+.089,.08,2.87,1.84,1.63)
        for c in ([x-1.14,x+1.10] if paired else [x]):
            self.block('dkmetal',c-.93,c+.93,.24,2.66,.20)
            # Brown painted board doors, a few early steel ones (2010).
            door=('dkwood','dkwood','dkmetal','dkwood','dkrust')[abs(self.key)%5]
            self.flat('dkfaded' if paired and c<x else door,c-.83,c+.83,.26,2.56,.215)
            self.flat('dkmetal',c-.053,c+.015,.26,2.56,.228)
            self.flat('dkivory',c-.31,c-.16,1.32,1.66,.237)
            self.flat('dkdark',c+.075,c+.125,1.10,1.44,.24)
            self.flat('dklamp',c-.16,c+.16,2.64,2.73,.223)
            for j in range(4):
                xx=c+.25+j*.126
                self.flat('dkcream' if j%2 else 'dkivory',xx,xx+.105,1.78-j*.035,1.96-j*.035,.25)
        for j in range(3):
            self.block('dkraw',x-w-.23,x+w+.23,j*.11,j*.11+.11,2.49-.32*j,.025,'dkcon')
        if paired or self.key==44280554:
            self.flat('dkads'+str(int(x)%3),x+w+.22,x+w+1.06,1.19,2.11,.111)
        depth=8.6 if paired else 11.1 if self.key==DUNAI else 7.0
        self.g.ground['dkpath'].append(Polygon([self.at(x-1.36),self.at(x-1.36,depth),
                                                self.at(x+1.36,depth),self.at(x+1.36)]))

    def market(self):
        L,H=self.L,self.H
        if L<1:return
        atb=self.sign=='dkatb'
        band='dkred' if atb else 'dkgreen'
        self.flat('dkbase' if atb else 'dkribs',0,L,0,H,0,3.2)
        self.flat('dkmetal',0,L,0,.45,.035)
        n=max(1,round(L/4))
        pitch=L/n
        for j in range(n):
            x=(j+.5)*pitch
            if j==n//2:
                self.window(x,.15,pitch*.74,2.43,12)
                self.flat('dkbalc',x-.043,x+.043,.15,2.6,.102)
                self.flat(band,x-pitch*.37,x+pitch*.37,1.26,1.47,.104)
            else:
                self.window(x,.57,pitch-.22,1.94,15 if atb else 13)
                self.flat('dkcreamtiles',x-pitch*.48,x+pitch*.48,.25,.54,.075)
        if atb:
            self.flat('dkbase',0,L,2.65,H-.21,.071,3.2)
            self.flat('dkred',0,L,H-.3,H,.094)
            w=min(7.0,L*.8)
            c=L*.5
            self.flat(self.sign,c-w/2,c+w/2,3.08,3.08+w*.2,.127)
            self.block('dkmetal',0,L,2.68,2.85,1.41)
            self.flat('dkred',0,L,2.7,2.84,1.43)
            for j in range(n+1):
                x=max(.08,min(L-.08,j*pitch))
                self.block('dkcon',x-.06,x+.06,.03,2.68,1.22,1.08)
        else:
            # The low stalls on the sunken ATB forecourt carry their boards
            # lower, so from the street they stay behind the hedge.
            dz=-.45 if self.key<=-5 else 0.
            if self.key in (-5,-6):
                self.flat('dkred' if self.key==-5 else 'dkcream',0,L,0,.71,.14)
                self.flat('dkbalc',0,L,.71,.82,.142)
                self.flat('dkred' if self.key==-5 else 'dkcream',0,L,2.58+dz,3.37+dz,.10)
            self.flat('dkivory',0,L,H-.14,H,.093)
            w=min(L-.43,5.3)
            self.flat(self.sign,(L-w)/2,(L+w)/2,2.65+dz,3.52+dz,.111)
            n=max(2,round(L/.34))
            for i in range(n):
                x,y=L*i/n,L*(i+1)/n
                mat='dkivory' if i%2 else 'dkred' if self.key in (-2,-5) else 'dkcream' if self.key==-6 else 'dkgreen'
                p=(*self.at(x,1.08),2.41+dz); q=(*self.at(y,1.08),2.41+dz)
                r=(*self.at(y,.10),2.65+dz); t=(*self.at(x,.10),2.65+dz)
                self.g.quad(mat,p,q,r,t)
                self.g.quad(mat,t,r,q,p)
                self.flat(mat,x,y,2.24+dz,2.41+dz,1.08)
            if L>=6:
                self.block('dkwood',.2,2.33,.09,.81,.84,.10,'dkstone')
                for i in range(3):
                    l=.24+i*.68
                    self.block('dkgreen',l,l+.64,.81,1.04,.84,.13)
                    for k in range(4):
                        self.block(['dkred','dkyellow','dkleaf0'][i],l+.04+k*.14,l+.16+k*.14,1.04,1.15,.77,.19)

    def render(self):
        L,H,n=self.L,self.H,self.n
        if self.key<0 or self.key==34208088:
            self.market()
            return
        tower=self.key in TOWERS
        school=self.key in SCHOOLS
        material=('dkkidwall' if self.key==324330163 else
                  'dkcreamtiles' if school and self.key!=324345385 else
                  'dkrusset' if self.key==324345385 else 'dkmason')
        if self.key in (DUNAI,44280554) and 10<L<14:
            if self.key==44280554:
                self.flat('dkmason',0,L,0,H,0,2.1)
                self.flat('dk45weave',L*.10,L*.52,1.14,H-2,.081)
                for x in [L*.10,L*.52]:self.block('dk45sand',x-.067,x+.067,1.07,H-1.97,.16,.01)
                self.flat('dk39',L-1.91,L-.53,2.54,2.81,.05)
                self.flat('dkads1',L-.79,L-.25,1.65,2.26,.06)
            else:self.flat('dkend',0,L,0,H)
            self.flat('dkraw',0,L,0,.71,.04,L/5)
            self.flat('dkbase',0,L,H-.23,H,.05)
            return
        self.flat(material,0,L,0,H,0,2.10)
        self.flat('dkplinth' if self.key==324330163 else 'dkstuccowear',0,L,0,.76,.042,2.4)
        self.flat('dkcon',0,L,H-.56,H,.07)
        self.flat('dkmetal',0,L,H-.105,H+.03,.12)
        if L<2.5:return
        bays=1 if tower else max(1,round(L/23.4))
        section=L/bays
        has_entries=(L>=15 if not tower else L>=24)
        if school:has_entries=L>=17
        if self.key==324330163:
            a,b=self.at(0),self.at(L)
            has_entries=abs(a[0]-1836.58)<.3 and abs(b[0]-1848.25)<.3
            self.flat('dkfaded',0,L,.76,1.05,.055,3.25)
            if not has_entries:self.sign=None
        for part in range(bays):
            start=section*part
            mid=start+.5*section
            count=max(1,round(section/(3.0 if not school else 3.65)))
            if count>4 and not count%2:count-=1
            pitch=section/count
            for i in range(n):
                z=self.story*i
                if school:self.flat('dkcon',start,start+section,z,z+.15,.06)
                for j in range(count):
                    x=start+(j+.5)*pitch
                    stairs=has_entries and j==count//2
                    if i==0 and stairs:continue
                    if tower:balcony=(j<2 or j>=count-2) and count>=5
                    else:balcony=count>=5 and j in (1,count-2)
                    if i and balcony and not school:
                        self.loggia(x,pitch-.15,z,self.story,tower)
                        if i==n-1:self.block('dkcon',x-pitch/2,x+pitch/2,H-.63,H-.43,1.02)
                        continue
                    width=min(2.62 if school else 1.91,pitch*.75)
                    if self.key==324330163:width=pitch*.955
                    if stairs:width=1.28
                    h=self.story*(.56 if school else .48)
                    self.window(x,z+(.94 if i else 1.08),width,h,(12+(j+i+self.key)%4) if school else None)
                    if not stairs and not school and i>0 and self.rng.random()<.13:
                        self.aircon(x+.35,z+.18)
            if has_entries:
                self.entry(mid)
                if self.sign and (bays<4 or part in (0,bays//2,bays-1) or (self.key==DUNAI and part==3)):
                    w=min(4.05,section*.57)
                    z=3.28
                    self.flat('dkmetal',mid-w/2-.06,mid+w/2+.06,z-.05,z+w*.192+.05,.14)
                    self.flat(self.sign,mid-w/2,mid+w/2,z,z+w*.192,.159)
            if section>=8:
                p=start+.15
                self.block('dkzinc',p-.071,p+.071,.18,H-.22,.198)
                for i in range(n):
                    self.flat('dkdark',p-.11,p+.11,i*self.story+.64,i*self.story+.71,.21)
        if not has_entries and self.sign and L>7:self.flat(self.sign,L*.5-1.85,L*.5+1.85,3.24,3.94,.156)
