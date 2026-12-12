"""Równoważność pomiarów natywnych dla tej samej potwierdzonej referencji.
Nie utożsamia wymiarów różnych cech tylko dlatego, że mają tę samą wartość.
"""
from math import dist, isfinite
from rt_format_wymiaru import TOL_NAPISU


def rownowazny_typ(pomiar, typ, refs):
    """Odległość prosta i składowa osiowa są równoważne tylko na odcinku
    dokładnie równoległym do danej osi. PCD pozostaje osobną informacją.
    """
    if typ==pomiar.rodzaj: return True
    if pomiar.klucz[0]=='rozstaw_pcd': return False
    para={typ,pomiar.rodzaj}
    if para=={'Distance','DistanceX'}: os=0
    elif para=={'Distance','DistanceY'}: os=1
    else: return False
    a,b=pomiar.a,pomiar.b
    for rr,u,v in pomiar.alternatywy_punktow:
        if tuple(sorted(rr))==tuple(sorted(refs)): a,b=u,v; break
    return (len(a)==len(b)==2 and all(isfinite(q) for q in (*a,*b,pomiar.wartosc))
            and abs(a[1-os]-b[1-os])<=TOL_NAPISU
            and abs(abs(a[os]-b[os])-pomiar.wartosc)<=TOL_NAPISU
            and abs(dist(a,b)-pomiar.wartosc)<=TOL_NAPISU)
