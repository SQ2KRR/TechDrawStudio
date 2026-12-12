"""Wersjonowany wybór prezentacyjny w DrawPage; bez globalnych preferencji.
Nie zmienia natywnych widoków, wymiarów ani modelu. Starsze FCStd: automat.
"""
import json
from math import isfinite
from rt_wybor_rzutow import unikalne

POLE = 'RTWyborRzutowJSON'
WERSJA = 1


def _waliduj(kierunki, izo, przekroje):
    if type(izo) is not bool or type(przekroje) is not bool or not isinstance(kierunki,(list,tuple)) or not 1<=len(kierunki)<=12:
        raise ValueError('Nieprawidłowe ustawienia wyboru rzutów.')
    if any(not isinstance(k,(list,tuple)) or len(k)!=3 or any(type(v) not in (int,float) or abs(v)>1e6 or not isfinite(v) for v in k) for k in kierunki):
        raise ValueError('Nieprawidłowy kierunek rzutu.')
    k=unikalne(kierunki)
    if len(k)!=len(kierunki): raise ValueError('Powtórzony kierunek rzutu.')
    return k,izo,przekroje


def zapis(ustawienia):
    if ustawienia is None: return ''
    k,i,p=_waliduj(*ustawienia)
    return json.dumps(dict(wersja=WERSJA,kierunki=k,izometria=i,przekroje=p),ensure_ascii=False,separators=(',',':'),allow_nan=False)


def odczyt(tekst):
    if tekst=='': return None
    if not isinstance(tekst,str) or len(tekst)>4096: raise ValueError('Nieprawidłowy zapis wyboru rzutów.')
    def unikalne_pola(pary):
        d={}
        for k,v in pary:
            if k in d: raise ValueError('Powtórzone pole wyboru rzutów.')
            d[k]=v
        return d
    try: d=json.loads(tekst,object_pairs_hook=unikalne_pola)
    except (ValueError,RecursionError) as e: raise ValueError('Uszkodzony zapis wyboru rzutów.') from e
    if not isinstance(d,dict) or set(d)!={'wersja','kierunki','izometria','przekroje'} or type(d['wersja']) is not int or d['wersja']!=WERSJA:
        raise ValueError('Nieobsługiwana wersja wyboru rzutów. Nie nadpisano danych.')
    return _waliduj(d['kierunki'],d['izometria'],d['przekroje'])


def z_arkusza(page):
    return odczyt(getattr(page,POLE,''))


def zapisz_na_arkuszu(page,ustawienia):
    tekst=zapis(ustawienia)
    if page.TypeId!='TechDraw::DrawPage': raise ValueError('Wymagany arkusz TechDraw.')
    stary=getattr(page,POLE,'')
    odczyt(stary)  # Nie niszczymy nieznanej przyszłej wersji.
    if tekst==stary: return False
    doc=page.Document
    doc.openTransaction('Wybór rzutów planszy epoki')
    try:
        if POLE not in page.PropertiesList:
            page.addProperty('App::PropertyString',POLE,'TechDraw Studio','Wersjonowany wybór rzutów planszy prezentacyjnej.')
        setattr(page,POLE,tekst)
        if getattr(page,POLE)!=tekst: raise ValueError('Nie potwierdzono zapisu wyboru.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return True
