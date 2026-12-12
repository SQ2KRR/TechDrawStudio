"""Ograniczona, transakcyjna korekta nowych lub jawnie wskazanych wymiarów.
Nie zmieniamy skali, referencji, napisów, widoków ani ręcznie przesuniętych wymiarów.
"""
from rt_korekta_ukladu import podziel, poprawa, symuluj
from rt_audyt_ukladu import audyt

LIMIT_WIDOKOW=4
LIMIT_WYMIAROW=24


def korekta(page,dozwolone):
    from rt_audyt_ukladu_cad import odczytaj
    from rt_punkt_kontrolny_cad import migawka, podpis_stron
    from rt_warsztat import widoki_strony, wymiary_widoku, geometria_wymiaru, plan
    from rt_wymiary import nieprzesuniety,postaw
    from rt_dodatkowe_cad import na_arkusz
    from rt_proces_cad import gotowy
    from rt_oznaczenia_dowod import bez_tolerancji
    from rt_przekroje import format_pomiaru
    from math import dist
    doc=page.Document; dozwolone=set(dozwolone); zmienione=0
    if not dozwolone: return 0
    gotowy(page)
    def pozycje():
        return {d.Name:(float(d.X),float(d.Y)) for v in widoki_strony(page) for d in wymiary_widoku(v)}
    poczatek=odczytaj(page); a0,b0=podziel(audyt(*poczatek))
    problemy0=[n for _,a,b in a0|b0 for n in (a,b)]
    widok_dim={d.nazwa:d.widok for d in poczatek[3]}
    licz={}
    for n in problemy0:
        if n in dozwolone and n in widok_dim: licz[widok_dim[n]]=licz.get(widok_dim[n],0)+1
    for v in sorted(widoki_strony(page),key=lambda v:(-licz.get(v.Name,0),v.Name))[:LIMIT_WIDOKOW]:
        dane=odczytaj(page); raport=audyt(*dane); a,b=podziel(raport)
        if not a and not b: break
        problemy={n for _,a1,b1 in a|b for n in (a1,b1)}
        ruchome={}; wpisy={}
        for d in wymiary_widoku(v):
            if d.Name not in problemy or d.Name not in dozwolone or not nieprzesuniety(d): continue
            # Gabaryty mają własny kontrakt, a pozostałe specjalne oznaczenia
            # i wymiary tolerowane wymagają odrębnej kontroli, nie przesuwamy ich.
            if not bez_tolerancji(d): continue
            w=geometria_wymiaru(v,d)
            if w is None or w.rodzaj not in ('DistanceX','DistanceY','Distance') or not format_pomiaru(str(d.FormatSpec),w.rodzaj): continue
            ruchome[d.Name]=d; wpisy[d.Name]=w
        if not wpisy or len(wpisy)>LIMIT_WYMIAROW: continue
        xy,brak=plan(v,list(wpisy.values()),set(wpisy),rygorystycznie=True)
        if brak or set(xy)!=set(wpisy): continue
        if not poprawa(raport,symuluj(dane,v.Name,na_arkusz(v,(0,0)),wpisy,xy)): continue
        przed=pozycje(); mig,_=migawka(page); podpis=podpis_stron((page,))
        if any(not nieprzesuniety(d) for d in ruchome.values()): continue
        doc.openTransaction('Korekta kolizji wymiarów')
        try:
            for k,p in xy.items(): postaw(ruchome[k],p)
            doc.recompute(); gotowy(page)
            po=odczytaj(page); po_mig,_=migawka(page); aktualne=pozycje()
            if (po[:3]!=dane[:3] or podpis_stron((page,))!=podpis or po_mig!=mig
                    or set(aktualne)!=set(przed) or any(dist(aktualne[k],xy.get(k,p))>1e-6 for k,p in przed.items())
                    or not poprawa(raport,audyt(*po))):
                raise ValueError('Nie potwierdzono poprawy bez zmiany wartości, referencji i pozostałych położeń.')
            doc.commitTransaction()
            zmienione+=sum(dist(przed[k],p)>1e-6 for k,p in xy.items())
        except Exception:
            doc.abortTransaction(); doc.recompute(); raise
    return zmienione


class KorektaKolizji:
    def GetResources(self):
        return {'MenuText':'Korekta kolizji arkusza','ToolTip':'Przeplanuj tylko nieprzesunięte automatyczne wymiary liniowe, z kontrolą całego arkusza.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCAD as App
        import FreeCADGui as Gui
        from rt_warsztat import Q, widoki_strony, wymiary_widoku
        from rt_wymiary import komunikat
        from rt_bryla import ten_sam
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1 or zaz[0].TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz jeden arkusz TechDraw.')
            page=zaz[0]; doc=page.Document
            if Q.QMessageBox.question(Gui.getMainWindow(),'Korekta kolizji','Spróbować poprawić położenie automatycznych wymiarów liniowych? Ręczne wymiary i widoki pozostaną nieruchome.')!=Q.QMessageBox.Yes: return
            if App.ActiveDocument is None or not ten_sam(App.ActiveDocument.getObject(page.Name),page): raise ValueError('Zmieniono dokument.')
            n=korekta(page,{d.Name for v in widoki_strony(page) for d in wymiary_widoku(v)})
            Q.QMessageBox.information(Gui.getMainWindow(),'Korekta kolizji',f'Przesunięto {n} wymiarów. Pozostałe problemy sprawdź w raporcie odbioru.')
        except Exception as e: komunikat('Korekta kolizji',e)
