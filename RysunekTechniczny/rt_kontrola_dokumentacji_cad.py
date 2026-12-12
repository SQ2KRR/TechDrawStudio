"""Odczyt rzeczywistych tabliczek i wymiarów, bez zmian dokumentu."""
from rt_kontrola_dokumentacji import Arkusz,kontroluj
from rt_warsztat import widoki_strony
from rt_szablony import rozpoznaj_szablon


def odniesienia_wymiaru(d, page):
    """Puste podelementy są prawidłowe wyłącznie dla natywnej obwiedni.

    Sprawdzamy również Source, kierunek oraz dokument obiektu. Nie jest to
    dowód poprawności technologicznej ani ważności dowolnego indeksu krawędzi.
    """
    rr = list(d.References2D or [])
    def wlasny(o):
        return o is not None and o.Document.Name == page.Document.Name
    if not rr or not all(wlasny(o) for o,_ in rr):
        return ()
    if all(pod and all(isinstance(n,str) and n for n in pod) for _,pod in rr):
        return tuple(o.Name for o,_ in rr)
    if d.TypeId != 'TechDraw::DrawViewDimExtent' or len(rr)!=1:
        return ()
    o,pod = rr[0]
    if list(pod or []) not in ([],['']):
        return ()
    if not o.isDerivedFrom('TechDraw::DrawViewPart'):
        return ()
    src = list(d.Source or [])
    if (len(src)!=1 or not wlasny(src[0][0]) or src[0][0].Name!=o.Name
            or list(src[0][1] or []) not in ([],[''])):
        return ()
    typy = {0:'DistanceX',1:'DistanceY',2:'Distance'}
    if typy.get(int(d.DirExtent)) != str(d.Type):
        return ()
    return (o.Name,)


def odczytaj(page):
    pola=dict(page.Template.EditableTexts); fmt,*_=rozpoznaj_szablon(page.Template.Template)
    wid=widoki_strony(page); nazwy=tuple(v.Name for v in wid)
    zrodla=set(); grupy=[o for o in page.Views if o.isDerivedFrom('TechDraw::DrawProjGroup')]
    for v in [*wid,*grupy]:
        zrodla.update(o.Name for o in getattr(v,'Source',[]) if o is not None)
    skala=float(grupy[0].Scale) if len(grupy)==1 else float(page.Scale) if not grupy else float('nan')
    wymiary=[]
    for d in page.Views:
        if not d.isDerivedFrom('TechDraw::DrawViewDimension'): continue
        try:
            refs=odniesienia_wymiaru(d,page)
            raw=float(d.getRawValue()); stan=tuple(d.State)
        except Exception:
            refs=(); raw=None; stan=('Error',)
        wymiary.append((d.Name,refs,raw,stan))
    return Arkusz(f'{page.Label} [{page.Name}]',pola,fmt,skala,tuple(sorted(zrodla)),tuple(wymiary),nazwy,identyfikator=page.Name)


def raport_zestawu(strony):
    dane=[]; uw=[]
    for p in strony:
        try: dane.append(odczytaj(p))
        except Exception as e: uw.append(p.Label+': nie ukończono odczytu danych arkusza — '+str(e))
    # Nie oceniamy numeracji na niepełnym podzbiorze, gdy odczyt zawiódł.
    if len(dane)==len(strony): uw.extend(kontroluj(dane))
    return '\n'.join(['KONTROLA SPÓJNOŚCI DOKUMENTACJI',*(uw or ['Nie wykryto niespójności w sprawdzonym zakresie.']), 'Nie jest to zatwierdzenie dokumentacji wykonawczej.'])
