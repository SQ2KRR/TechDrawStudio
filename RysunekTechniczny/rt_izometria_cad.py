"""Natywna izometria. W razie braku miejsca zachowujemy arkusz wykonawczy."""
from rt_zgodnosc import arkusz_widoku
import time
from math import isclose
import FreeCAD as App
from rt_bryla import ksztalt_globalny, obwiednia_rzutu
from rt_dodatkowe_cad import czekaj_na_arkusz, na_arkusz, otworz
from rt_dodatkowe_widoki import miesci, powieksz, miejsce
from rt_izometria import osie_izometrii, planuj_izometrie, pomocnicza
from rt_zgodnosc import ustaw_enum
from rt_uklad import opis_skali
from rt_wymiary import obwiednia_z_geometrii
from rt_warsztat import QtCore, geometria_strony, wymiary_widoku


def _sprawdz(v,oczekiwane,limit=12., *, nazwa='izometrii'):
    koniec=time.monotonic()+limit
    while True:
        b=obwiednia_z_geometrii(v)
        if b is not None and not any(k in v.State for k in ('Touched','Invalid','Error')):
            if all(isclose(b[j+1]-b[j],oczekiwane[i],rel_tol=1e-4,abs_tol=.02) for i,j in enumerate((0,2))):
                try:
                    z,g=geometria_strony(v,rygorystycznie=True)
                    if g and miesci(powieksz(b,8.),g,[powieksz(r,8.) for _,r in z]): return
                except (ValueError,RuntimeError): pass
        if time.monotonic()>=koniec: raise RuntimeError('Nie potwierdzono geometrii lub wolnego miejsca '+nazwa+'.')
        QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
        time.sleep(.025); v.Document.recompute()


def utworz_izometrie(front):
    page=arkusz_widoku(front); doc=page.Document
    if any(pomocnicza(v) for v in page.Views): raise ValueError('Arkusz ma już izometrię.')
    granice,przeszkody=czekaj_na_arkusz(front)
    obs=list(front.Source)
    try:
        from rt_czolo import osie_izometrii_czola
        n,x=osie_izometrii_czola([ksztalt_globalny(o) for o in obs],tuple(front.Direction),tuple(front.XDirection))
    except Exception:
        n,x=osie_izometrii(tuple(front.Direction),tuple(front.XDirection))
    nv,xv=App.Vector(*n),App.Vector(*x)
    roz,_=obwiednia_rzutu([ksztalt_globalny(o) for o in obs],nv,xv)
    plan=planuj_izometrie(roz,float(front.getScale()),granice,przeszkody,
                           glowny=obwiednia_z_geometrii(front))
    if plan is None: raise ValueError('Brak miejsca na czytelną izometrię. Zwiększ format lub zmień układ.')
    s,xy,_=plan; xy=na_arkusz(front,xy)
    doc.openTransaction('Widok izometryczny')
    try:
        v=doc.addObject('TechDraw::DrawViewPart','IzometriaRT'); page.addView(v)
        v.Source=obs; v.Direction=nv; v.XDirection=xv
        ustaw_enum(v,'ScaleType','Custom'); v.Scale=s; v.X,v.Y=xy
        v.addProperty('App::PropertyBool','RTIzometria','Rysunek techniczny','Widok pomocniczy, bez automatycznych wymiarów')
        v.RTIzometria=True; v.setEditorMode('RTIzometria',1)
        v.Label='Izometria ('+opis_skali(s)+')'
        if 'HardHidden' in v.PropertiesList: v.HardHidden=False
        doc.recompute(); otworz(page)
        _sprawdz(v,(roz[0]*s,roz[1]*s))
        from rt_bryla import ten_sam
        from math import dist
        if len(v.Source)!=len(obs) or not all(ten_sam(a,b) for a,b in zip(v.Source,obs)) or not isclose(float(v.getScale()),s,abs_tol=1e-8) or dist(tuple(v.Direction),n)>1e-7 or dist(tuple(v.XDirection),x)>1e-7:
            raise ValueError("Nie potwierdzono parametrów izometrii.")
        doc.commitTransaction()
        return v
    except Exception:
        doc.abortTransaction(); raise


def dopasuj_izometrie(page):
    """W istniejącej transakcji zmiany skali: zachowaj niezależną podziałkę.
    Nie przesuwamy ręcznie zwymiarowanego widoku bez decyzji użytkownika.
    """
    for v in page.Views:
        if not pomocnicza(v): continue
        if wymiary_widoku(v): raise ValueError('Izometria z ręcznymi wymiarami wymaga ręcznego rozmieszczenia.')
        otworz(page); b=obwiednia_z_geometrii(v)
        if b is None: raise ValueError('Nieprzeliczona izometria.')
        z,g=geometria_strony(v,rygorystycznie=True)
        if g is None: raise ValueError('Nie potwierdzono granic arkusza.')
        przeszkody=[powieksz(r,8.) for _,r in z]
        if miesci(powieksz(b,8.),g,przeszkody): continue
        xy=miejsce(g,przeszkody,b[1]-b[0]+16.,b[3]-b[2]+16.,(0.,0.))
        if xy is None: raise ValueError('Brak miejsca na izometrię przy wybranym układzie.')
        # Obwiednia nie musi być idealnie wycentrowana.
        xy=(xy[0]-(b[0]+b[1])/2,xy[1]-(b[2]+b[3])/2)
        cel=na_arkusz(v,xy); v.X,v.Y=cel
        page.Document.recompute(); otworz(page)
        _sprawdz(v,(b[1]-b[0],b[3]-b[2]))
