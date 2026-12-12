"""Punkt wejścia konsolowego FreeCAD. Żadnego dokumentu GUI ani dostępu do sieci."""
from hashlib import sha256
import os
from pathlib import Path
from rt_analiza_procesowa import PROTOKOL, WERSJA, LIMIT_BREP, LIMIT_ZRODEL, zapis_planu, wersja_freecad
from rt_zadanie_procesowe import odczytaj_json, zapisz_json
from rt_kreator import Ustawienia


def main():
    import FreeCAD as App
    import Part
    from rt_analiza_brep import analizuj
    katalog=Path(os.environ['RT_ANALIZA_KATALOG']).resolve()
    z=odczytaj_json(katalog/'zadanie.json')
    w=dict(protokol=PROTOKOL,wersja=WERSJA,freecad=wersja_freecad(App),ident=z.get('ident'))
    try:
        if z['protokol']!=PROTOKOL or z['wersja']!=WERSJA or z['freecad']!=w['freecad']: raise ValueError('Niezgodna wersja FreeCAD lub kontraktu.')
        if App.listDocuments() or not Path(App.getUserAppDataDir()).resolve().is_relative_to(katalog): raise ValueError('Nie potwierdzono pustej, izolowanej instancji FreeCAD.')
        u=Ustawienia.odczytaj(z['ustawienia']); wpisy=z['zrodla']
        if not 1<=len(wpisy)<=LIMIT_ZRODEL or len({n for n,_ in wpisy})!=len(wpisy) or type(z['pelny_raport']) is not bool: raise ValueError('Nieprawidłowe żądanie analizy.')
        ksztalty={}; pozostalo=LIMIT_BREP
        for i,(n,oczekiwana) in enumerate(wpisy):
            with (katalog/f'{i}.brep').open('rb') as f: dane=f.read(pozostalo+1)
            pozostalo-=len(dane)
            if pozostalo<0 or sha256(dane).hexdigest()!=oczekiwana: raise ValueError('Nieprawidłowa migawka BREP.')
            s=Part.Shape(); s.importBrepFromString(dane.decode('utf-8'))
            if s.isNull() or not s.isValid(): raise ValueError('Nie odtworzono poprawnego BREP.')
            ksztalty[n]=s
        p,raport=analizuj(ksztalty,u,z['pelny_raport'])
        w.update(plan=zapis_planu(p),raport=raport,zrodla=wpisy,ustawienia=u.dane())
    except Exception as e: w['blad']=str(e)
    zapisz_json(katalog/'wynik.json',w)
