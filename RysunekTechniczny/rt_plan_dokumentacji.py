"""Scalanie planów arkuszy jednej dokumentacji, bez zależności od CAD."""
from dataclasses import replace
from rt_plan_calego import wybierz


def scal(plany):
    """Kolejność stron jest preferencją, lecz poprawny istniejący wymiar
    na dowolnej stronie ma pierwszeństwo, konflikt zaś blokuje całą cechę.
    Nie deduplikujemy różnych części ani układów bazowych na podstawie liczby.
    Klucze pochodzą z jednego aktualnego dokumentu FreeCAD.
    """
    widoki={}; inw={}; kand=[]; wpisy={}; uwagi=[]
    for i,(ident,p) in enumerate(plany):
        w,iw,ks,_,ws,uw=p
        if set(w).intersection(widoki): raise ValueError('Ten sam widok występuje na kilku wybranych arkuszach.')
        widoki.update(w)
        for k,opis in iw.items():
            if k not in inw: inw[k]=opis
        uwagi.extend(f'{ident}: {u}' for u in uw)
        for k in ks:
            if k.widok not in w or k not in ws: raise ValueError('Niepełny plan arkusza.')
            nowy=replace(k,priorytet=100*i+k.priorytet)
            if nowy in wpisy and wpisy[nowy]!=ws[k]: raise ValueError('Sprzeczne dane kandydata.')
            kand.append(nowy); wpisy[nowy]=ws[k]
    wybrane,kom=wybierz(kand)
    uwagi.extend(f'{k}: {u}' for k,u in kom)
    return widoki,inw,kand,wybrane,wpisy,uwagi
