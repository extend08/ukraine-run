"""Original procedural surface tiles, signage and weathering for built geometry."""
from PIL import Image,ImageFont,ImageDraw
import numpy as np
from pathlib import Path
import random

def font(sz):
    path=Path('C:/Windows/Fonts/ARIALNB.TTF')
    return ImageFont.truetype(str(path) if path.exists() else 'DejaVuSans-Bold.ttf',sz)

def weathered_tiles():
    rng=random.Random(742)
    noise=np.random.default_rng(44280543)
    def cloud(x,y=0):
        block=noise.random((y or x,x)).astype(np.float32)
        return np.array(Image.fromarray(block).resize((512,512),Image.Resampling.BICUBIC))
    def patina(c,base,loss):
        # Fine spalling on the edges of larger patches, vertical water tracks and a dirty plinth.
        y=np.linspace(0,1,512)[:,None]
        field=cloud(5,8)*.4+cloud(17)*.26+cloud(55)*.18+cloud(127)*.1+cloud(512)*.06
        stripe=cloud(89,4)*cloud(14,2)
        below=field+y**4*.14+(1-y)**13*.12
        raw=np.where((below>loss)[:,:,None],np.array(base),np.array(c))
        grunge=1.06-.22*stripe-.27*y**6-.2*(1-y)**6
        shade=grunge+(cloud(98)-.5)*.14+(cloud(512)-.5)*.16
        cracks=(abs(below-loss)<.009)
        shade[cracks]*=.7
        return Image.fromarray(np.clip(raw*shade[:,:,None],0,255).astype('uint8'))
    out={'dkstuccowear':patina((187,182,161),(102,96,83),.615),
         'dkwornbase':patina((104,106,104),(160,148,122),.618),
         'dkplinth':patina((72,123,111),(183,164,135),.66),
         'dkpale':patina((215,209,185),(150,151,143),.691),
         'dkboard':patina((222,211,181),(103,96,82),.71),
         'dkbox':patina((190,146,92),(145,111,74),.71)}
    d=ImageDraw.Draw(out['dkboard'])
    d.rectangle((12,12,500,500),outline='#834234',width=12)
    d.rectangle((166,280,346,470),outline='#763329',width=14)
    for name,c,note in [('dktags','#27333c','БАМ'),('dkmark','#813b34','36'),('dkmark2','#2b4145','ЛІТО')]:
        im=patina((174,171,153),(95,92,82),.625)
        d=ImageDraw.Draw(im)
        d.text((253,250),note,font=font(188),fill='#c4bfa8',stroke_width=10,stroke_fill=c,anchor='mm')
        d.line([(45,384),(451,338),(365,373)],fill=c,width=7)
        for j in range(4):
            x=rng.randint(135,390)
            d.line((x,320,x,rng.randrange(341,426)),fill=c,width=2)
        for _ in range(4200):
            x=rng.randrange(512);y=rng.randrange(512)
            d.point((x,y),fill=rng.choice(['#736456','#d0cbb0']))
        out[name]=im.resize((512,256))
    # Mismatched notices, some torn off, glued onto painted steel.
    for idx in range(3):
        im=patina((59,88,88),(139,79,51),.60)
        d=ImageDraw.Draw(im)
        for _ in range(25):
            x,y=rng.randrange(5,440),rng.randrange(7,407)
            w,h=rng.randrange(36,98),rng.randrange(42,111)
            d.polygon([(x,y),(x+w,y),(x+w,y+h),(x+w*.53,y+h*.65),(x,y+h)],fill=rng.choice(['#938b72','#b7af95','#e0d7b9']))
        for i in range(12):
            x=(i%4)*123+rng.randrange(5,28);y=(i//4)*152+rng.randrange(18,55)
            d.rectangle((x-2,y-3,x+110,y+154),fill='#60594c')
            d.rectangle((x,y,x+108,y+149),fill=rng.choice(['#f2ecd7','#c9dfd4','#ebcd66','#d8d3c5','#e4dcd2']))
            d.text((x+54,y+17),rng.choice(['РЕМОНТ','ВІКНА','КУПЛЮ','ЗНАЙДЕНО','МАЙСТЕР','ГАРАЖ']),fill='#2a3340',font=font(19),anchor='mm')
            for j in range(10):
                u=y+35+j*8
                d.line((x+7,u,x+rng.randrange(56,103),u),fill='#5c554e',width=2)
            for j in range(rng.randrange(3,9)):
                d.line((x+7+11*j,y+120,x+7+11*j,y+146),fill='#3e4339',width=3)
        out['dkads'+str(idx)]=im
    return out
