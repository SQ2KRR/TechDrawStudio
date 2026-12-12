"""Odczyt BREP FreeCAD. Bez modyfikacji modelu, bez interpretacji technologicznej."""
from math import isfinite, tau
import FreeCAD as App
import Part
from rt_bryla import ksztalt_globalny
from rt_cechy import Cecha, radialny, strona_materialu, pelny_walec, TOL_GEOM


def xyz(p): return (float(p.x),float(p.y),float(p.z))


def analizuj(obs):
    return analizuj_ksztalty((ob.Name,ksztalt_globalny(ob)) for ob in obs)


def analizuj_ksztalty(ksztalty):
    """Ten sam algorytm dla odłączonych kształtów, bez obiektów dokumentu."""
    cechy=[]; uwagi=[]; liczba_scian=0
    for nazwa,s in ksztalty:
        if not s.isValid(): raise ValueError(f'{nazwa}: nieprawidłowy BREP.')
        sciany=s.Faces; liczba_scian+=len(sciany)
        if liczba_scian>2000: raise ValueError('Ponad 2000 ścian w zaznaczeniu; wybierz mniejszy zakres.')
        pojedyncza=len(s.Solids)==1
        if not pojedyncza: uwagi.append(f'{nazwa}: brak pojedynczej bryły, strony materiału pozostają nieustalone.')
        for i,f in enumerate(sciany,1):
            surf=f.Surface; a=float(f.Area); rodzaj='inna'
            dane={}
            try:
                if isinstance(surf,Part.Plane):
                    rodzaj='plaska'; u0,u1,v0,v1=f.ParameterRange
                    dane['os']=xyz(f.normalAt((u0+u1)/2,(v0+v1)/2))
                elif isinstance(surf,Part.Cylinder):
                    rodzaj='walcowa'; u0,u1,v0,v1=map(float,f.ParameterRange)
                    r=float(surf.Radius); os=xyz(surf.Axis); c=xyz(surf.Center)
                    dl=abs(v1-v0); punkt=f.valueAt((u0+u1)/2,(v0+v1)/2)
                    # Rzut punktu powierzchni na oś, w połowie zakresu V.
                    from rt_cechy import jednostkowy
                    os=jednostkowy(os); p=xyz(punkt); t=sum((x-y)*z for x,y,z in zip(p,c,os))
                    centrum=tuple(x+t*y for x,y in zip(c,os))
                    pelna=pelny_walec(a,r,dl,abs(u1-u0)); probki=[]
                    # Przycięta powierzchnia: sprawdzamy stronę materiału także dla
                    # pełnego zakresu kątowego bez kołowego obrzeża. Samo
                    # próbkowanie nie daje dowodu wymiaru ani głębokości.
                    rim=any(isinstance(e.Curve,Part.Circle) and e.isClosed() and abs(float(e.Curve.Radius)-r)<=TOL_GEOM for e in f.Edges) if not pelna else False
                    if pojedyncza and (pelna or rim or abs(abs(u1-u0)-tau)<=1e-5) and all(isfinite(x) for x in (u0,u1,v0,v1)):
                        siatka=((.17,.23),(.49,.51),(.81,.77)) if pelna else tuple((u,v) for u in (.11,.29,.47,.65,.83) for v in (.18,.5,.82))
                        for fu,fv in siatka:
                            p=f.valueAt(u0+(u1-u0)*fu,v0+(v1-v0)*fv)
                            if f.distToShape(Part.Vertex(p))[0]>TOL_GEOM: continue
                            q=xyz(p); probki.append((q,radialny(q,c,os)))
                    strona=strona_materialu(probki,r,lambda p:s.isInside(App.Vector(*p),TOL_GEOM,False))
                    dane=dict(os=os,srodek=centrum,promien=r,dlugosc=dl,strona=strona,pelna=pelna)
                elif isinstance(surf,Part.Cone): rodzaj='stozkowa'
                elif isinstance(surf,Part.Sphere): rodzaj='kulista'
                elif isinstance(surf,Part.Toroid): rodzaj='toroidalna'
                cechy.append(Cecha(nazwa,i,rodzaj,a,**dane))
            except Exception as e:
                uwagi.append(f'{nazwa}/Face{i}: {e}; powierzchnia nierozpoznana.')
                cechy.append(Cecha(nazwa,i,'inna',a))
    if not cechy: raise ValueError('Brak powierzchni do analizy.')
    return cechy,uwagi


def analizuj_zespoly(obs, cechy):
    """Dokładne przecięcia objętości z BREP, bez tworzenia obiektów dokumentu.
    Niepewny wynik lub błąd jądra pozostawia zespół nierozstrzygnięty.
    """
    return analizuj_zespoly_ksztaltow({o.Name:ksztalt_globalny(o) for o in obs},cechy)


def analizuj_zespoly_ksztaltow(ksztalty, cechy):
    from dataclasses import replace
    from rt_otwory import zespoly, sprawdz, punkt, LIMIT_WERYFIKACJI
    from rt_geometria import skalarny
    from rt_cechy import odejmij
    from math import pi
    wynik=[]; ile=0
    for z in zespoly(cechy):
        if z.strona=='zewnetrzna':
            wynik.append(sprawdz(z,(0,0),None,None)); continue
        if ile>=LIMIT_WERYFIKACJI or len(z.stopnie)>16:
            wynik.append(replace(z,uwaga='Osiągnięto budżet dokładnych badań BREP; wybierz mniejszy zakres.')); continue
        ile+=1
        try:
            s=ksztalty[z.zrodlo]
            if len(s.Solids)!=1 or not s.isValid(): raise ValueError('Wymagana pojedyncza poprawna bryła.')
            bb=s.BoundBox
            t=[skalarny(odejmij((x,y,v),z.punkt_osi),z.os) for x in (bb.XMin,bb.XMax) for y in (bb.YMin,bb.YMax) for v in (bb.ZMin,bb.ZMax)]
            def walec(p,n,a,b,r):
                return Part.makeCylinder(r,b-a,App.Vector(*punkt(p,n,a)),App.Vector(*n))
            def wolny(p,n,a,b,r):
                if b-a<=TOL_GEOM or r<=0: return False
                wsp=s.common(walec(p,n,a,b,r))
                # Każda dodatnia objętość materiału ponad numeryczny próg to przeszkoda.
                if wsp.isNull(): return True
                if not wsp.isValid(): raise ValueError('Nieprawidłowe przecięcie BREP.')
                objetosc=abs(float(wsp.Volume))
                if not isfinite(objetosc): raise ValueError('Nieprawidłowa objętość przecięcia.')
                return objetosc<=1e-12
            def dno(p,n,t,r,kierunek):
                # Płaskie dno: cały krążek na jednej ścianie płaskiej oraz
                # materiał bezpośrednio za dnem. Nie mylimy stożka z dnem płaskim.
                rr=r-max(10*TOL_GEOM,r*1e-6); v=App.Vector(*punkt(p,n,t)); normalna=App.Vector(*n)
                dysk=Part.Face(Part.Wire([Part.makeCircle(rr,v,normalna)]))
                pole=pi*rr*rr
                for f in s.Faces:
                    if not isinstance(f.Surface,Part.Plane): continue
                    u0,u1,v0,v1=f.ParameterRange
                    if abs(abs(f.normalAt((u0+u1)/2,(v0+v1)/2).dot(normalna))-1)>1e-8: continue
                    if abs(float((f.CenterOfMass-v).dot(normalna)))>TOL_GEOM: continue
                    wsp=f.common(dysk)
                    if wsp.isNull() or not wsp.isValid() or abs(float(wsp.Area)-pole)>max(1e-9,pole*1e-6): continue
                    eps=max(20*TOL_GEOM,min(.001,r*1e-4))
                    a,b=sorted((t,t+kierunek*eps)); material=s.common(walec(p,n,a,b,rr))
                    return not material.isNull() and material.isValid() and abs(float(material.Volume)-pole*eps)<=max(1e-12,pole*eps*1e-5)
                return False
            wynik.append(sprawdz(z,(min(t)-1,max(t)+1),wolny,dno))
        except Exception as e:
            wynik.append(replace(z,uwaga='Nie udało się potwierdzić geometrii: '+str(e)))
    from rt_walec_przyciety import zespol_srednicy
    from rt_powiazania import Obrzeze
    from rt_otwory import Zespol,Stopien,os_kanoniczna
    rozpoznane={(z.zrodlo,t.sciana) for z in wynik for t in z.stopnie}
    for c in cechy:
        if c.rodzaj!='walcowa' or (c.zrodlo,c.sciana) in rozpoznane or not c.os or not c.srodek or min(c.promien,c.dlugosc)<=TOL_GEOM: continue
        z=None
        try:
            if not c.pelna and c.strona in ('zewnetrzna','wewnetrzna'):
                f=ksztalty[c.zrodlo].Faces[c.sciana-1]
                obr=[Obrzeze(xyz(e.Curve.Center),xyz(e.Curve.Axis),float(e.Curve.Radius),e.isClosed()) for e in f.Edges if isinstance(e.Curve,Part.Circle)]
                z=zespol_srednicy(c,obr)
                if z is None and c.strona=='wewnetrzna':
                    u0,u1,_,_=f.ParameterRange
                    if abs(abs(u1-u0)-tau)<=1e-5:
                        h=c.dlugosc/2
                        z=Zespol(c.zrodlo,c.strona,c.srodek,os_kanoniczna(c.os),(Stopien(c.sciana,-h,h,c.promien),),'srednica_osiowa','Brak kołowego obrzeża; średnica wymaga przekroju osiowego. Głębokość i położenie pozostają otwarte.')
        except (ValueError,RuntimeError,IndexError,AttributeError,TypeError): pass
        if z is None:
            h=c.dlugosc/2
            z=Zespol(c.zrodlo,'nieustalona',c.srodek,os_kanoniczna(c.os),(Stopien(c.sciana,-h,h,c.promien),),uwaga='Powierzchnia walcowa bez pełnego dowodu; sprawdź średnicę, położenie i głębokość.')
        wynik.append(z)
    return wynik
