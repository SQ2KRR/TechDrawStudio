"""Ponowny odczyt dowodów całej grupy, bez zmian dokumentu CAD."""
from rt_zgodnosc import krawedzie_rzutu
from rt_plan_calego import Pomiar
from rt_powiazania import rzutuj


def filtruj_dowody(v,dowody,sprawdz_natywny):
    """Weryfikacja wszystkich okręgów i każdej natywnej pary w grupie.
    Brak dowodu jednego obwodu wyklucza zwarty opis całej grupy.
    """
    wynik={}
    for kl,dd in dowody.items():
        if not dd: continue
        d=next(iter(dd.values()))
        if not d.osie or len(d.obwody)!=len(d.osie): continue
        mapa={r:p for r,p,_ in d.osie}
        try:
            if not all(sprawdz_natywny(v,Pomiar(kl,'Diameter',(ref,),p,(p[0]+s/2,p[1]),s))
                       for _,ref,p,s in d.obwody): continue
            if {r for q in dd.values() for r in q.refs}!=set(mapa): continue
            # Zwarty opis dotyczy całej grupy, a nie tylko wybranej pary.
            if all(sprawdz_natywny(v,Pomiar(kl,'Distance',q.refs,
                   mapa[q.refs[0]],mapa[q.refs[1]],q.wartosc)) for q in dd.values()):
                wynik[kl]=dict(dd)
        except Exception:
            wynik.pop(kl,None)
    return wynik


def aktualne_dowody(v, sprawdz_natywny):
    from rt_powiazania_cad import kontekst
    from rt_warsztat import punkty_widoku
    from rt_cechy_cad import xyz
    from rt_rozstawy import planuj_rozstawy
    shape,zs,_,pas,_,c,n,x,_=kontekst(v)
    s=float(v.getScale())
    konce=[(q.Point.x/s,q.Point.y/s) for e in krawedzie_rzutu(v.getVisibleEdges) for q in e.Vertexes]
    w3=[rzutuj(xyz(q.Point),c,n,x) for q in shape.Vertexes]
    dowody={}
    planuj_rozstawy(zs,pas,punkty_widoku(v),konce,w3,c,n,x,dowody=dowody)
    return filtruj_dowody(v,dowody,sprawdz_natywny)
