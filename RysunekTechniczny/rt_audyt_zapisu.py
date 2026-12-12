"""Porównanie zapisanego FCStd po odczycie kopii. Nie zapisuje oryginału.
Inspiracja free-drawing: sprawdzamy wartości, referencje i źródła, nie sam PDF.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile


def roznice(przed, po):
    """Raportuje każdą zmianę na poziomie nazwanych elementów, także brak."""
    wynik=[]
    for nazwa in sorted(set(przed)|set(po)):
        if nazwa not in przed or nazwa not in po:
            wynik.append(f'{nazwa}: arkusz dodany lub usunięty.'); continue
        a,b=przed[nazwa],po[nazwa]
        for sekcja in sorted(set(a)|set(b)):
            x,y=a.get(sekcja),b.get(sekcja)
            if isinstance(x,dict) and isinstance(y,dict):
                for k in sorted(set(x)|set(y)):
                    if k not in x or k not in y or x[k]!=y[k]: wynik.append(f'{nazwa}/{sekcja}/{k}: zmiana lub brak danych.')
            elif x!=y: wynik.append(f'{nazwa}/{sekcja}: zmiana.')
    return wynik


def _hash(path):
    h=sha256()
    with open(path,'rb') as f:
        for blok in iter(lambda:f.read(1024*1024),b''): h.update(blok)
    return h.hexdigest()


def _migawki(doc, nazwy):
    from rt_punkt_kontrolny_cad import migawka
    from rt_proces_cad import gotowy
    wynik={}
    for n in nazwy:
        page=doc.getObject(n)
        if page is None or page.TypeId!='TechDraw::DrawPage': continue
        gotowy(page); d,_=migawka(page)
        # Skala oraz pozycja nie należą do istniejącej migawki rewizji.
        from rt_warsztat import widoki_strony
        from rt_punkt_kontrolny import liczba
        d['uklad']={v.Name: [liczba(v.getScale()),liczba(v.X),liczba(v.Y),liczba(v.Rotation)] for v in widoki_strony(page)}
        d['polozenia_wymiarow']={o.Name:[liczba(o.X),liczba(o.Y)] for o in page.Views
                                if o.isDerivedFrom('TechDraw::DrawViewDimension')}
        wynik[n]=d
    return wynik


def _sprawdz_zapisany(doc):
    """Flaga Modified należy do dokumentu GUI, nie App.Document.
    Brak możliwości odczytu traktujemy jako brak dowodu, nie jako zapis.
    """
    import FreeCADGui as Gui
    g=Gui.getDocument(doc.Name)
    if g is None or not hasattr(g,'Modified'):
        raise ValueError('Nie można potwierdzić stanu zapisu dokumentu GUI.')
    if bool(g.Modified) or doc.isTouched():
        raise ValueError('Dokument ma niezapisane lub nieprzeliczone zmiany. Zapisz go przed audytem.')


def sprawdz_kopie(doc,nazwy):
    import FreeCAD as App
    p=Path(doc.FileName)
    if not doc.FileName or not p.is_file() or p.suffix.lower()!='.fcstd': raise ValueError('Najpierw zapisz dokument FCStd poleceniem FreeCADa.')
    # Względne odsyłacze i skrypty obcych dokumentów nie są obsługiwane.
    # Audyt wykonujemy tylko dla własnego dokumentu, po jawnej decyzji użytkownika.
    nazwy=tuple(nazwy)
    if len(set(nazwy))!=len(nazwy): raise ValueError('Powtórzony arkusz.')
    if not nazwy or len(nazwy)>9: raise ValueError('Wybierz 1–9 arkuszy.')
    _sprawdz_zapisany(doc)
    for o in doc.Objects:
        if any(z.Document.Name!=doc.Name for z in o.OutList):
            raise ValueError('Audyt kopii nie obsługuje dokumentów z zewnętrznymi powiązaniami.')
    podpis=_hash(p); przed=_migawki(doc,nazwy)
    if set(przed)!=set(nazwy): raise ValueError('Nie ukończono odczytu arkuszy źródłowych.')
    with TemporaryDirectory(prefix='techdraw-odbior-') as katalog:
        kopia=Path(katalog)/p.name; copyfile(p,kopia)
        if _hash(kopia)!=podpis or _hash(p)!=podpis: raise ValueError('Plik zmienił się podczas kopiowania.')
        inny=None
        istniejace=set(App.listDocuments())
        try:
            inny=App.openDocument(str(kopia))
            if inny is None or inny.Name in istniejace:
                inny=None; raise RuntimeError('FreeCAD nie otworzył odrębnej kopii.')
            inny.recompute(); po=_migawki(inny,nazwy)
        finally:
            try:
                if inny is not None: App.closeDocument(inny.Name)
            finally:
                App.setActiveDocument(doc.Name)
        if _hash(p)!=podpis: raise ValueError('Oryginalny plik zmienił się podczas kontroli.')
    if set(App.listDocuments())!=istniejace: raise ValueError('Podczas audytu zmienił się zbiór otwartych dokumentów.')
    if przed!=_migawki(doc,nazwy): raise ValueError('Dokument źródłowy zmienił się podczas kontroli.')
    zmiany=roznice(przed,po)
    # Równe, ale niepoprawne wymiary nie są sukcesem.
    braki=[f'{n}/{w}' for n,d in po.items() for w,v in d['wymiary'].items() if v['blad'] or v['uwaga']]
    liczba=sum(len(d['wymiary']) for d in po.values())
    return dict(stan='roznice' if zmiany else 'do_weryfikacji' if braki or not liczba else 'zgodna_migawka',
                zmiany=zmiany,niepotwierdzone=braki,liczba_wymiarow=liczba,
                uwaga='Porównanie w tym samym procesie FreeCAD; nie zastępuje niezależnego odbioru po uruchomieniu programu ani kontroli technologii.')


PROTOKOL_ODBIORU = 1


def punkt_odbioru(podpis, migawki, wersja, pid):
    """Punkt odniesienia do jawnej próby w świeżym procesie FreeCAD.
    Nie zawiera danych źródłowych BREP ani ścieżki do pliku użytkownika.
    """
    import re
    if not isinstance(podpis,str) or not re.fullmatch(r'[0-9a-f]{64}',podpis): raise ValueError('Nieprawidłowy podpis FCStd.')
    if not isinstance(migawki,dict) or not 1<=len(migawki)<=9: raise ValueError('Wymagane 1–9 migawek arkuszy.')
    if not isinstance(wersja,(list,tuple)) or not wersja or any(not isinstance(v,str) for v in wersja): raise ValueError('Nieustalona wersja środowiska.')
    if type(pid)!=int or pid<=0: raise ValueError('Nieustalony proces FreeCAD.')
    return dict(protokol=PROTOKOL_ODBIORU,sha256=podpis,wersja=list(wersja),pid=pid,migawki=migawki)


def porownaj_punkty(przed,po):
    """Ocenia wyłącznie powtarzalność odczytu, nie zgodność normową.
    Odrzuca porównanie w tym samym procesie, na innej wersji lub innym pliku.
    """
    def sprawdz(p):
        if not isinstance(p,dict) or set(p)!={'protokol','sha256','wersja','pid','migawki'} or p['protokol']!=PROTOKOL_ODBIORU:
            raise ValueError('Nieobsługiwany format punktu odbioru.')
        return punkt_odbioru(p['sha256'],p['migawki'],p['wersja'],p['pid'])
    a,b=sprawdz(przed),sprawdz(po)
    if a['pid']==b['pid']: raise ValueError('Uruchom nowy proces FreeCAD, nie tylko zamknij dokument.')
    if a['sha256']!=b['sha256']: raise ValueError('Nie jest to identyczny zapis FCStd.')
    if a['wersja']!=b['wersja']: raise ValueError('Niezgodna wersja FreeCAD lub TechDraw Studio.')
    zmiany=roznice(a['migawki'],b['migawki']); braki=[]; liczba=0
    for n,d in b['migawki'].items():
        if not isinstance(d,dict) or not isinstance(d.get('wymiary'),dict): raise ValueError('Niepełna migawka arkusza.')
        for w,v in d['wymiary'].items():
            liczba+=1
            if v.get('blad') is not False or v.get('uwaga')!='': braki.append(f'{n}/{w}')
    return dict(stan='roznice' if zmiany else 'do_weryfikacji' if braki or not liczba else 'zgodna_migawka',
                zmiany=zmiany,niepotwierdzone=braki,liczba_wymiarow=liczba,
                procesy=[a['pid'],b['pid']],uwaga='Odczyt w dwóch procesach; nie jest to potwierdzenie kompletności ani poprawności technologicznej.')


def punkt_z_dokumentu(doc,nazwy):
    """Pobiera punkt wyłącznie z zapisanego, aktywnego zaufanego dokumentu."""
    import FreeCAD as App
    import os
    from rt_zgodnosc import WERSJA
    nazwy=tuple(nazwy)
    if not 1<=len(nazwy)<=9 or len(set(nazwy))!=len(nazwy): raise ValueError('Wymagane 1–9 różnych arkuszy.')
    if App.ActiveDocument is None or App.ActiveDocument.Name!=doc.Name: raise ValueError('Wybierz aktywny dokument.')
    if not doc.FileName or not Path(doc.FileName).is_file() or Path(doc.FileName).suffix.lower()!='.fcstd': raise ValueError('Wymagany zapisany FCStd.')
    _sprawdz_zapisany(doc); h=_hash(doc.FileName)
    for o in doc.Objects:
        if any(z.Document.Name!=doc.Name for z in o.OutList): raise ValueError('Zewnętrzne powiązania wymagają oddzielnej kontroli.')
    d=_migawki(doc,nazwy)
    _sprawdz_zapisany(doc)
    if set(d)!=set(nazwy) or _hash(doc.FileName)!=h: raise ValueError('Niepełne migawki lub zmieniony plik.')
    return punkt_odbioru(h,d,[WERSJA,*map(str,App.Version())],os.getpid())
