"""Wektorowe kreskowanie potwierdzonego przecięcia bryły.
Próbkowanie służy wyłącznie planszy, nigdy pomiarom ani deklaracji materiału.
"""
from math import ceil, floor, sqrt, isfinite, hypot
from rt_budzet_siatki import teseluj_sciane

LIMIT_TROJKATOW=12000
LIMIT_KRESEK=12000


def kreskuj(trojkaty, odstep, margines=0.):
    """Równoległe 45° w XY. Łączymy przedziały trójkątów na każdej linii.
    Otwory pozostają puste: nie wypełniamy obwiedni ani wypukłej otoczki.
    Odstęp i margines podane w jednostkach przekazanych współrzędnych.
    """
    if not isfinite(odstep) or odstep<=0 or not isfinite(margines) or margines<0:
        raise ValueError('Nieprawidłowy odstęp kreskowania.')
    if len(trojkaty)>LIMIT_TROJKATOW: raise ValueError('Za dużo trójkątów przekroju.')
    q=sqrt(.5); pasy={}; liczba=0
    for t in trojkaty:
        if len(t)!=3 or any(len(p)!=2 or not all(isfinite(a) for a in p) for p in t):
            raise ValueError('Nieprawidłowa geometria przekroju.')
        uv=[((x+y)*q,(y-x)*q) for x,y in t]
        v0=min(v for u,v in uv); v1=max(v for u,v in uv)
        if v1-v0<1e-12: continue
        dol=ceil(v0/odstep-.5); gora=floor(v1/odstep-.5)
        liczba+=max(0,gora-dol+1)
        if liczba>LIMIT_KRESEK*12: raise ValueError('Przekroczono budżet kreskowania.')
        for i in range(dol,gora+1):
            v=(i+.5)*odstep; punkty=[]
            for (a,b),(c,d) in zip(uv,uv[1:]+uv[:1]):
                if (b<=v<d) or (d<=v<b): punkty.append(a+(c-a)*(v-b)/(d-b))
            if len(punkty)==2 and abs(punkty[0]-punkty[1])>1e-12:
                pasy.setdefault(i,[]).append(tuple(sorted(punkty)))
    wynik=[]
    def dopisz(a,b,v):
        a+=margines; b-=margines
        if b>a:
            wynik.append((((a-v)*q,(a+v)*q),((b-v)*q,(b+v)*q)))
            if len(wynik)>LIMIT_KRESEK: raise ValueError('Za dużo kresek przekroju.')
    for i,odcinki in sorted(pasy.items()):
        v=(i+.5)*odstep; a,b=sorted(odcinki)[0]
        for c,d in sorted(odcinki)[1:]:
            if c<=b+1e-9: b=max(b,d)
            else: dopisz(a,b,v); a,b=c,d
        dopisz(a,b,v)
    return tuple(wynik)


def granica_zgodna(punkty, kreski, tolerancja=.12):
    """Każda próbka brzegu przekroju musi mieć pokrycie na natywnym HLR.
    Siatka przestrzenna ogranicza koszt. Brak dowodu oznacza brak kreskowania.
    """
    if not punkty or len(punkty)>20000 or not 0<tolerancja<=1:
        return False
    krok=max(tolerancja*8,.5); komorki={}; budzet=0
    for k in kreski:
        for a,b in zip(k,k[1:]):
            dx=b[0]-a[0]; dy=b[1]-a[1]; d=hypot(dx,dy)
            if d<1e-12: continue
            # Rozcinamy długie odcinki tylko do indeksu, nie do rysowania.
            n=max(1,ceil(d/krok)); budzet+=n
            if budzet>120000: return False
            for j in range(n):
                p=(a[0]+dx*j/n,a[1]+dy*j/n); r=(a[0]+dx*(j+1)/n,a[1]+dy*(j+1)/n)
                for ix in range(floor((min(p[0],r[0])-tolerancja)/krok),floor((max(p[0],r[0])+tolerancja)/krok)+1):
                    for iy in range(floor((min(p[1],r[1])-tolerancja)/krok),floor((max(p[1],r[1])+tolerancja)/krok)+1):
                        komorki.setdefault((ix,iy),[]).append((p,r))
    for x,y in punkty:
        def blisko(a,b):
            dx=b[0]-a[0]; dy=b[1]-a[1]; l=dx*dx+dy*dy
            if l<=1e-18: return False
            u=max(0.,min(1.,((x-a[0])*dx+(y-a[1])*dy)/l))
            return hypot(x-a[0]-u*dx,y-a[1]-u*dy)<=tolerancja
        if not any(blisko(a,b) for a,b in komorki.get((floor(x/krok),floor(y/krok)),())): return False
    return True


def z_przekroju(v,kreski):
    """Płaski przekrój pojedynczej bryły, bez transformacji dokumentu.
    Osie i środek jak w odebranym adapterze rt_przekroje_cad.
    """
    import FreeCAD as App
    import Part
    from rt_bryla import ksztalt_globalny,osie_widoku,ten_sam
    if v.TypeId!='TechDraw::DrawViewSection' or getattr(v,'Perspective',False) or abs(float(v.Rotation))>1e-8:
        raise ValueError('Obsługiwany jest prosty nieobrócony przekrój.')
    baza=v.BaseView
    if baza is None or any(baza.isDerivedFrom(t) for t in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail')):
        raise ValueError('Przekrój musi pochodzić ze zwykłego rzutu.')
    obs=list(baza.Source); zrodla=list(v.Source)
    if len(obs)!=1 or getattr(baza,'XSource',[]) or getattr(v,'XSource',[]) or (zrodla and (len(zrodla)!=1 or not ten_sam(obs[0],zrodla[0]))):
        raise ValueError('Niejednorodne źródła przekroju.')
    if any(s in list(o.State) for o in (v,baza,*obs) for s in ('Touched','Invalid','Error')):
        raise ValueError('Przelicz najpierw źródło przekroju.')
    if v.XDirection.Length<1e-9: raise ValueError('Brak osi poziomej przekroju.')
    ox,oy,on=osie_widoku(v.Direction,v.XDirection); n=App.Vector(v.SectionNormal).normalize()
    if abs(on.dot(n))<1-1e-7: raise ValueError('Niezgodna normalna przekroju.')
    c=v.SectionOrigin; s=float(v.getScale()); shape=ksztalt_globalny(obs[0]); bb=shape.BoundBox
    if not isfinite(s) or s<=0 or not shape.isValid() or len(shape.Solids)!=1 or len(shape.Edges)>1500:
        raise ValueError('Wymagana pojedyncza poprawna bryła i ograniczona złożoność.')
    zasieg=max((App.Vector(a,b,d)-c).Length for a in (bb.XMin,bb.XMax) for b in (bb.YMin,bb.YMax) for d in (bb.ZMin,bb.ZMax))+1
    p=[c+ox*(i*zasieg)+oy*(j*zasieg) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    plaszczyzna=Part.Face(Part.makePolygon(p+[p[0]])); ciecie=shape.common(plaszczyzna)
    if ciecie.isNull() or not ciecie.isValid() or not ciecie.Faces:
        raise ValueError('Nie potwierdzono pola przecięcia.')
    def xy(q): return ((q-c).dot(ox)*s,(q-c).dot(oy)*s)
    wynik=[]; brzeg=[]; eps=max(1e-5,zasieg*1e-7)
    for f in ciecie.Faces:
        pts,faces=teseluj_sciane(f,min(.05,.025/s))
        if not faces or len(wynik)+len(faces)>LIMIT_TROJKATOW: raise ValueError('Za złożony przekrój.')
        # Odróżniamy przecięty materiał od płaszczyzny tylko dotykającej modelu.
        # Sprawdzamy środki wszystkich trójkątów; granica nie jest dowodem wnętrza.
        for i,j,k in faces:
            a,b,d=pts[i],pts[j],pts[k]; sr=(a+b+d)*(1/3)
            if not all(shape.isInside(sr+on*(znak*eps),eps*.1,False) for znak in (-1,1)):
                raise ValueError('Niepotwierdzone wnętrze materiału po obu stronach cięcia.')
            wynik.append((xy(a),xy(b),xy(d)))
        for e in f.Edges:
            probki=[xy(q) for q in e.discretize(Deflection=min(.05,.025/s))]
            # Deflection dla prostych zwraca czasem tylko końce. Pokrycie
            # środka odcinka jest równie ważne jak pokrycie jego wierzchołków.
            for a,b in zip(probki,probki[1:]):
                n=max(1,ceil(hypot(b[0]-a[0],b[1]-a[1])/.5))
                if len(brzeg)+n+1>20000: raise ValueError('Za dużo próbek brzegu przekroju.')
                brzeg.extend((a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(n))
            if probki: brzeg.append(probki[-1])
            if len(brzeg)>20000: raise ValueError('Za dużo próbek brzegu przekroju.')
    if not granica_zgodna(brzeg,kreski): raise ValueError('Przecięcie nie pokrywa się z natywnym HLR.')
    return tuple(wynik)
