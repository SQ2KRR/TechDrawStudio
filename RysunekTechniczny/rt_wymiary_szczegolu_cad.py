"""Natywne referencje szczegółu z dowodu bazowego; bez modyfikacji dokumentu."""
from dataclasses import replace
from math import dist, isfinite
from rt_wymiary_szczegolu import Krawedz, dopasuj, przenies
from rt_plan_calego import Pomiar, Kandydat
from rt_powiazania import TOL_POZ
from rt_bryla import ten_sam
from rt_warsztat import proste_widoczne, widoczne_luki, punkty_widoku
from rt_przejscia_cad import luki_rzutu
from rt_wymiary import luki_widoku, obwiednia_z_geometrii


def krawedzie(v):
    import Part
    wynik=[]
    for ref,a,b in proste_widoczne(v):
        e=v.getEdgeBySelection(ref)
        if not isinstance(e.Curve,(Part.Line,Part.LineSegment)) or len(e.Vertexes)!=2: continue
        p,q=((u.Point.x,u.Point.y) for u in e.Vertexes)
        if min(max(dist(a,p),dist(b,q)),max(dist(a,q),dist(b,p)))<=TOL_POZ:
            wynik.append(Krawedz(ref,'linia',(a,b),dlugosc=dist(a,b)))
    for l in widoczne_luki(v):
        if l['rozpietosc']<359.999: continue
        ref=f'Edge{l["indeks"]}'; e=v.getEdgeBySelection(ref); c=e.Curve
        if isinstance(c,Part.Circle) and e.isClosed() and dist((c.Center.x,c.Center.y),l['srodek'])<=TOL_POZ and abs(c.Radius-l['promien'])<=TOL_POZ:
            wynik.append(Krawedz(ref,'okrag',srodek=l['srodek'],promien=l['promien'],dlugosc=e.Length))
    for l in luki_rzutu(v):
        wynik.append(Krawedz(l.ref,'luk',(l.a,l.b,l.polowa),l.srodek,l.promien,l.dlugosc))
    return wynik


def przygotuj(v, widoki, kand, wpisy, sprawdz_natywny, stan_pomiaru):
    b=v.BaseView
    if b is None or b.Name not in widoki or not ten_sam(b,widoki[b.Name]) or b.isDerivedFrom('TechDraw::DrawViewDetail'):
        raise ValueError('Brak zweryfikowanego widoku bazowego na tym arkuszu.')
    if any(abs(float(o.Rotation))>1e-8 or getattr(o,'Perspective',False) or any(t in o.State for t in ('Touched','Invalid','Error')) for o in (v,b)):
        raise ValueError('Nieprzeliczony lub obrócony widok.')
    if len(v.Source)!=len(b.Source) or not v.Source or any(not ten_sam(a,c) for a,c in zip(v.Source,b.Source)) or getattr(v,'XSource',[]) or getattr(b,'XSource',[]):
        raise ValueError('Niezgodne źródła szczegółu i bazy.')
    for a,c in ((v.Direction,b.Direction),(v.XDirection,b.XDirection)):
        if a.Length<1e-9 or c.Length<1e-9 or (a/a.Length-c/c.Length).Length>1e-7: raise ValueError('Niezgodne osie szczegółu i bazy.')
    s=float(v.getScale()); sb=float(b.getScale()); r=float(v.Radius); anchor=(v.AnchorPoint.x,v.AnchorPoint.y)
    if not all(isfinite(t) for t in (s,sb,r,*anchor)) or s<=sb or s<2 or sb<=0 or r<=0 or abs(v.AnchorPoint.z)>TOL_POZ:
        raise ValueError('Nieprawidłowy obszar lub podziałka szczegółu.')
    ob=obwiednia_z_geometrii(v)
    if ob is None or any(abs(x)>r*s+.02 for x in ob): raise ValueError('Niepotwierdzona obwiednia szczegółu.')
    eb,ed=krawedzie(b),krawedzie(v); pb,pd=punkty_widoku(b),punkty_widoku(v); pary=dopasuj(eb,ed,anchor,r)
    wynik=[]; uwagi=[]; luki=luki_widoku(v)
    for k in kand:
        if k.widok!=b.Name: continue
        w,refs,opis=wpisy[k]
        # Dowód całej grupy i zapisana baza należą do konkretnego rzutu.
        if w.dowod_oznaczenia is not None or w.zapis_bazy or getattr(w,'dowod_przekroju',''): continue
        p=Pomiar(k.klucz,w.rodzaj,refs,tuple(x/sb for x in w.a),tuple(x/sb for x in w.b),w.wartosc)
        q=przenies(p,eb,ed,pb,pd,anchor,r,pary)
        if q is None or not sprawdz_natywny(v,q): continue
        stan=stan_pomiaru(v,q,luki)
        # Preferujemy powiększenie, gdy podstawowa informacja ma mniej niż 8 mm na papierze.
        priorytet=-1 if w.wartosc*sb<8 else 99
        nowy=Kandydat(k.klucz,v.Name,q.refs,stan,q.wartosc,priorytet)
        nw=replace(w,dowody_rozstawu=(),klucz=f'3DPlan:{v.Name}:{len(wynik)}',a=tuple(x*s for x in q.a),b=tuple(x*s for x in q.b))
        wynik.append((nowy,(nw,q.refs,opis+' — szczegół')))
    if not wynik: uwagi.append(v.Label+': brak w pełni potwierdzonych lokalnych wymiarów ze źródła.')
    return wynik,uwagi
