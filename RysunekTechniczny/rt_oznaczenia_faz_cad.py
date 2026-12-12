"""Ponowny odczyt fazy z BREP i HLR oraz natywnego napisu."""
from rt_oznaczenia_faz import sprawdzone_pary
from rt_oznaczenia_dowod import bez_tolerancji
from rt_tekst_natywny_cad import zwarty


def aktualne_fazy(v,sprawdz):
    from rt_powiazania_cad import kontekst
    from rt_przejscia_cad import odczytaj_przejscia,luki_rzutu
    from rt_krawedzie_przejsciowe import rozpoznaj_przejscia,planuj_przejscia
    from rt_warsztat import proste_widoczne,punkty_widoku
    from rt_plan_calego import Odcinek
    shape,_,_,_,_,c,n,x,_=kontekst(v)
    sci=odczytaj_przejscia(shape)
    p,_=planuj_przejscia(v.Source[0].Name,rozpoznaj_przejscia(sci),sci,
        [Odcinek(r,a,b) for r,a,b in proste_widoczne(v)],luki_rzutu(v),punkty_widoku(v),c,n,x)
    return sprawdzone_pary(v,p,sprawdz)


def potwierdzona_faza(v,dowod):
    from rt_warsztat import wymiary_widoku,refs_wymiaru
    from rt_bryla import ten_sam
    pas=[d for d in wymiary_widoku(v) if str(d.Type)=='DistanceX' and refs_wymiaru(d,v)==tuple(sorted(dowod.refs))]
    if len(pas)!=1: return False
    d=pas[0]
    try:
        return (bez_tolerancji(d) and str(d.MeasureType)=='Projected' and all(ten_sam(o,v) for o,_ in d.References2D)
                and not any(t in d.State for t in ('Error','Invalid','Touched'))
                and zwarty(d,dowod,refs_wymiaru(d,v)))
    except Exception: return False
