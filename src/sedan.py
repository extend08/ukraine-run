"""Original square-body VAZ 2106 for Aurora. +Y is forward and +Z is up."""

from .aurora import _Body, write_creature


def write_sedans(out):
    """Use the existing dkauto palette and S-type appearance 176 (c_dog)."""
    b = _Body()
    # Dimensions here are in road metres. Only the final export is scaled.
    b.shell("rubber", (.16,1.33,-1.89,1.89,.15), (.37,1.52,-2.04,2.04,.08))
    b.shell("rust", (.26,1.48,-2.026,2.00,.10), (.46,1.58,-2.067,2.063,.064),
            (.62,1.595,-2.06,2.064,.06))
    b.shell("red", (.617,1.595,-2.06,2.064,.06), (.842,1.593,-2.062,2.04,.045),
            (.907,1.528,-2.028,1.99,.063))
    # Trapezoidal greenhouse with a chrome surround and a flatter steel roof.
    b.shell("chrome", (.884,1.54,-1.412,1.014,.069), (.95,1.516,-1.397,.963,.059))
    b.shell("glass", (.935,1.499,-1.376,.952,.059), (1.368,1.329,-1.035,.448,.055))
    b.shell("red", (1.357,1.406,-1.094,.496,.061), (1.453,1.329,-1.032,.427,.079),
            (1.468,1.181,-.989,.368,.078))
    b.box("red",0,1.471,.915,1.358,.958,.022)
    b.box("red",0,-1.733,.917,1.382,.526,.028)
    # Four circular headlamps flank a black grille with horizontal brightwork.
    b.box("black",0,2.061,.678,1.506,.035,.252)
    for k in range(5):
        b.box("silver",0,2.087,.589+.042*k,.717,.019,.014)
    b.box("chrome",0,2.096,.68,.084,.018,.127)
    b.box("rust",0,2.106,.68,.052,.01,.09)
    for end in (-1,1):
        b.box("chrome",0,end*2.079,.419,1.687,.139,.092)
        b.box("black",0,end*2.153,.422,1.631,.025,.039)
        b.box("pearl",0,end*2.111,.577,.437,.027,.111)
        for k in range(7):
            b.box("ink",(k-3)*.048,end*2.127,.579,.021,.009,.057)
    for s in (-1,1):
        for x in (.458,.646):
            b.tube("metal",(x*s,2.067,.682),(x*s,2.091,.682),.094,n=12)
            b.tube("lamp",(x*s,2.09,.682),(x*s,2.101,.682),.074,n=12)
        b.box("amber",s*.572,2.076,.52,.257,.024,.046)
        b.box("black",s*.544,-2.064,.695,.399,.041,.187)
        b.box("tail",s*.488,-2.089,.702,.236,.021,.132)
        b.box("amber",s*.664,-2.089,.702,.097,.021,.132)
        b.box("chrome",s*.794,.005,.753,.023,3.961,.028)
        b.box("rubber",s*.783,.024,.361,.035,3.861,.081)
        b.box("black",s*.801,.053,.633,.009,1.989,.032)
        for y in (-1.056,-.105,.854):
            b.box("rust",s*.797,y,.626,.014,.014,.477)
        for y in (-.937,-.009):
            b.box("chrome",s*.815,y,.807,.043,.174,.042)
        for y,top,w in ((-.134,-.143,.042),(.619,.374,.018),(.898,.392,.036)):
            b.tube("chrome",(s*.749,y,.944),(s*.668,top,1.37),w,n=5)
        pillar=[(s*.75,-1.35,.944),(s*.75,-1.05,.948),
                (s*.667,-.886,1.364),(s*.667,-1.041,1.363)]
        b.face("red",pillar[::s])
        b.tube("chrome",(.747*s,.655,.963),(.904*s,.634,1.019),.024)
        b.box("rubber",s*.895,.643,1.036,.169,.074,.095)
        b.box("chrome",s*.896,.601,1.036,.149,.013,.071)
        b.tube("black",(.67*s,.935,.951),(.215*s,.852,1.035),.012)
        for k in range(6):
            b.box("graphite",s*(.148+k*.063),1.069,.932,.028,.111,.012)
    wheels = [(s*.761,y,.288,.288,.177) for s in (-1,1) for y in (-1.248,1.177)]
    write_creature(out, "c_dog", {"dkauto": b.tris}, wheels=wheels, scale=.42, height=.617)
