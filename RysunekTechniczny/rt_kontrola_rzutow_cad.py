"""Sprawdzenie rzeczywistych obwiedni przekrojów w scenie TechDraw.
Nie zmieniamy skali, kierunku patrzenia ani grupy rzutów ortogonalnych.
"""
from rt_zgodnosc import arkusz_widoku
from rt_dodatkowe_widoki import miejsce, miesci, powieksz

ZAPAS_MM = 5.


def dopasuj_przekroj(v, *, transakcja=True):
    from rt_dodatkowe_cad import czekaj_na_arkusz, otworz
    from rt_warsztat import geometria_strony
    from rt_wymiary import obwiednia_z_geometrii
    from rt_proces_cad import gotowy
    from rt_warsztat import wymiary_widoku
    page=arkusz_widoku(v); doc=page.Document
    if wymiary_widoku(v):
        raise ValueError('Nie przesuwamy automatycznie zwymiarowanego przekroju.')
    czekaj_na_arkusz(v)
    def stan():
        b=obwiednia_z_geometrii(v); z,g=geometria_strony(v,rygorystycznie=True)
        if b is None or g is None: raise ValueError('Nie potwierdzono obwiedni przekroju.')
        return b,g,[powieksz(r,ZAPAS_MM) for _,r in z]
    b,g,z=stan()
    if miesci(powieksz(b,ZAPAS_MM),g,z): return False
    xy=miejsce(g,z,b[1]-b[0]+2*ZAPAS_MM,b[3]-b[2]+2*ZAPAS_MM,
               ((b[0]+b[1])/2,(b[2]+b[3])/2))
    if xy is None: raise ValueError('Brak wolnego miejsca na przekrój przy tej podziałce.')
    dx=xy[0]-(b[0]+b[1])/2; dy=xy[1]-(b[2]+b[3])/2
    if transakcja: doc.openTransaction('Rozmieść przekrój bez kolizji')
    try:
        v.X=float(v.X)+dx; v.Y=float(v.Y)+dy
        doc.recompute(); otworz(page)
        def potwierdz():
            try:
                bb,gg,zz=stan()
                return miesci(powieksz(bb,ZAPAS_MM),gg,zz)
            except (ValueError,RuntimeError): return False
        gotowy(page,limit=5.,warunek=potwierdz)
        if transakcja: doc.commitTransaction()
        return True
    except Exception:
        if transakcja: doc.abortTransaction()
        raise


def uwagi_koncowe(page):
    """Audyt po wszystkich dodatkowych widokach i opisach; bez zmian dokumentu."""
    from rt_audyt_ukladu_cad import diagnostyka
    from rt_dodatkowe_cad import otworz
    try:
        otworz(page)
        wynik=diagnostyka(page)
    except Exception as e:
        return ['Nie potwierdzono końcowej kontroli układu: '+str(e)]
    kol=wynik['kolizje']
    uwagi=[]
    if kol:
        uwagi.append(f'Kontrola układu: {len(kol)} potencjalnych kolizji; '+
                     '; '.join(f'{k}: {a} / {b}' for k,a,b in kol[:12]))
    if wynik['bez_linii']:
        uwagi.append(f'Kontrola układu: nie odczytano przebiegu linii {len(wynik["bez_linii"])} wymiarów.')
    return uwagi
