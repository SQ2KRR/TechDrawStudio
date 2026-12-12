"""Zwarte fazy wyłącznie z dwóch niezależnych składowych tej samej cechy BREP."""
from rt_oznaczenia_dowod import faza45


def pary_faz(pomiary):
    grupy={}
    for p in pomiary:
        if p.klucz[0]=='przejscie' and p.rodzaj in ('DistanceX','DistanceY'):
            grupy.setdefault(p.klucz[:2],[]).append(p)
    wynik={}
    for ps in grupy.values():
        if len(ps)!=2 or {p.rodzaj for p in ps}!={'DistanceX','DistanceY'} or ps[0].klucz==ps[1].klucz: continue
        x,y=sorted(ps,key=lambda p:p.rodzaj)
        if (x.a,x.b)!=(y.a,y.b) and (x.a,x.b)!=(y.b,y.a): continue
        # Po zmianie kolejności punktów muszą zmienić się również referencje.
        if x.refs!=y.refs and (x.refs!=y.refs[::-1] or (x.a,x.b)!=(y.b,y.a)): continue
        if x.refs==y.refs and (x.a,x.b)!=(y.a,y.b): continue
        try: d=faza45(x.a,x.b,x.refs,x.wartosc,y.wartosc,y.refs)
        except ValueError: continue
        wynik[x.klucz]=(x,y,d)
    return wynik


def sprawdzone_pary(v,pomiary,sprawdz):
    return {k:(x,y,d) for k,(x,y,d) in pary_faz(pomiary).items()
            if sprawdz(v,x) and sprawdz(v,y)}
