"""Pamięć jednego przebiegu, z ochroną przed zmianą źródła podczas obsługi Qt.
Nie zapisuje dokumentu, uchwytów CAD ani wyników HLR między przebiegami.
"""
from hashlib import sha256
from time import perf_counter


class ZmianaModelu(ValueError):
    pass


class PamiecPrzebiegu(dict):
    """Pamięć wyników BREP i pomiar rzeczywistego czasu analiz, nie prognoza."""
    def __init__(self):
        super().__init__()
        self.trafienia=0
        self.obliczenia=0
        self.czas_analiz_s=0.
        self.czas_podpisow_s=0.

    def raport(self):
        return (f'Pamięć BREP przebiegu: {self.trafienia} trafień, '
                f'{self.obliczenia} wykonanych analiz; czas analiz '
                f'{self.czas_analiz_s:.3f} s, podpisów {self.czas_podpisow_s:.3f} s. '
                'Nie obejmuje HLR ani całego czasu generowania.')


def odczytaj(pamiec, nazwa, ksztalt, analiza):
    """Klucz obejmuje dokładny BREP wraz z położeniem. Brak serializacji
    nie zezwala na użycie wyniku z pamięci. Zmiana unieważnia cały plan.
    Wyniki analiz muszą być czystymi danymi; odniesienia HLR odczytuje się na nowo.
    """
    if pamiec is None: return analiza()
    stat=pamiec if isinstance(pamiec,PamiecPrzebiegu) else None
    def oblicz():
        t=perf_counter()
        try: return analiza()
        finally:
            if stat is not None:
                stat.obliczenia+=1; stat.czas_analiz_s+=perf_counter()-t
    t=perf_counter()
    try:
        # OCCT podczas cięcia może zmienić flagę Free zewnętrznego
        # elementu BREP. Niezależna kopia przywraca ten sam stan flagi,
        # zachowując położenie, orientację i geometrię całego źródła.
        kopia = ksztalt.copy(False) if hasattr(ksztalt, 'copy') else ksztalt
        dane=kopia.exportBrepToString()
        if isinstance(dane,str): dane=dane.encode('utf-8')
        if not isinstance(dane,bytes) or not dane: raise ValueError('Brak BREP')
        podpis=sha256(dane).hexdigest()
    except (AttributeError,RuntimeError,ValueError,TypeError):
        if nazwa in pamiec: raise ZmianaModelu('Nie potwierdzono źródła: '+nazwa)
        podpis=None
    finally:
        if stat is not None: stat.czas_podpisow_s+=perf_counter()-t
    if podpis is None: return oblicz()
    if nazwa in pamiec:
        stary,zs,uw=pamiec[nazwa]
        if stary!=podpis: raise ZmianaModelu('Model zmienił się w czasie planowania: '+nazwa)
        if stat is not None: stat.trafienia+=1
        return zs,list(uw)
    zs,uw=oblicz(); pamiec[nazwa]=(podpis,zs,tuple(uw))
    return zs,list(uw)


def odczytaj_dziedzine(pamiec,nazwa,dziedzina,ksztalt,analiza):
    """Osobny klucz dla topologii, kieszeni i profili, nie dla indeksów HLR.
    Dwukropek nie występuje w wewnętrznych nazwach obiektów FreeCAD.
    """
    if dziedzina not in ('topologia','kieszenie','profile','przejscia') or ':' in nazwa:
        raise ValueError('Nieprawidłowy klucz pamięci geometrii.')
    return odczytaj(pamiec,dziedzina+':'+nazwa,ksztalt,analiza)
