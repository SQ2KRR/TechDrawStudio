"""Punkt kontrolny zapisany w natywnym obiekcie DrawPage, razem z FCStd."""
from hashlib import sha256
from rt_punkt_kontrolny import WERSJA_PUNKTU, liczba, punkt, katalog, mozliwe, zapis, odczyt, porownaj, raport, kontrola_pomiaru

POLE = 'RTPunktKontrolny'


def _wektor(v): return punkt((v.x, v.y, v.z))


def _stan(o):
    if any(k in o.State for k in ('Touched','Invalid','Error')):
        raise ValueError('Nieprzeliczony lub nieprawidłowy obiekt: '+o.Name)


def migawka(page):
    """Zbiera rzeczywiste lokalne odniesienia, nie tylko numery i wartości.
    Nie zapisuje geometrii modeli ani plików zewnętrznych. Katalog pełnej
    projekcji służy wyłącznie diagnostyce bieżącej; nie jest utrwalany.
    """
    from rt_bryla import ksztalt_globalny, ten_sam
    from rt_warsztat import widoki_strony, punkty_widoku
    from rt_wymiary_szczegolu_cad import krawedzie
    from rt_wymiary import obwiednia_z_geometrii
    if page.TypeId!='TechDraw::DrawPage': raise ValueError('Wymagany arkusz TechDraw.')
    d=dict(wersja=WERSJA_PUNKTU,zrodla={},widoki={},wymiary={},pola={str(k):str(v) for k,v in page.Template.EditableTexts.items()})
    katalogi={}; widoki={}
    for v in widoki_strony(page):
        _stan(v)
        if getattr(v,'Perspective',False) or getattr(v,'XSource',[]) or abs(float(v.Rotation))>1e-8 or obwiednia_z_geometrii(v) is None:
            raise ValueError('Niepotwierdzona projekcja widoku: '+v.Name)
        if v.Name in widoki or not v.Source: raise ValueError('Brak jednoznacznego źródła widoku.')
        zrodla=[]
        for o in v.Source:
            if o is None or not ten_sam(page.Document.getObject(o.Name),o): raise ValueError('Obce źródło widoku.')
            _stan(o); zrodla.append(o.Name)
            if o.Name not in d['zrodla']:
                brep=ksztalt_globalny(o).exportBrepToString()
                if isinstance(brep,str): brep=brep.encode('utf-8')
                if not isinstance(brep,bytes) or not brep: raise ValueError('Nie odczytano BREP.')
                d['zrodla'][o.Name]=sha256(brep).hexdigest()
        ramka=dict(typ=v.TypeId,zrodla=zrodla,kierunek=_wektor(v.Direction),poziom=_wektor(v.XDirection))
        if v.isDerivedFrom('TechDraw::DrawViewSection'):
            ramka.update(baza=v.BaseView.Name,normalna=_wektor(v.SectionNormal),poczatek=_wektor(v.SectionOrigin))
        if v.isDerivedFrom('TechDraw::DrawViewDetail'):
            ramka.update(baza=v.BaseView.Name,srodek=_wektor(v.AnchorPoint),promien=liczba(v.Radius))
        d['widoki'][v.Name]=ramka; widoki[v.Name]=v
        katalogi[v.Name]=katalog(krawedzie(v),punkty_widoku(v))
    if not widoki: raise ValueError('Brak widoków do kontroli.')
    for o in page.Views:
        if not o.isDerivedFrom('TechDraw::DrawViewDimension'): continue
        refs=[]; uw=[]; pomiar=None; tekst=''; blad=False
        try:
            _stan(o); pomiar=liczba(o.getRawValue()); tekst=str(o.getText())
        except Exception as e: uw.append('Niepotwierdzony pomiar: '+str(e)); blad=True
        try:
            for v,rr in o.References2D:
                for ref in rr:
                    n=v.Name if v is not None else ''
                    kat=katalogi.get(n,{}) if ten_sam(widoki.get(n),v) else {}
                    g=kat.get(ref)
                    if len(mozliwe(g,kat))!=1:
                        uw.append('Brak jednoznacznego dowodu: '+n+'/'+ref); g=None
                    refs.append([n,ref,g])
        except Exception as e: uw.append('Niepotwierdzone referencje: '+str(e))
        typ=str(o.Type); tryb=str(o.MeasureType); arbitrary=bool(o.Arbitrary)
        if not refs or tryb!='Projected' or arbitrary or typ not in ('Distance','DistanceX','DistanceY','Diameter','Radius','Angle3Pt') or getattr(o,'RTGabaryt',''):
            uw.append('Rodzaj lub tryb wymiaru wymaga oddzielnej kontroli.')
        elif typ=='Angle3Pt' and (getattr(o,'ShowSupplementary',False) or getattr(o,'Inverted',False)):
            uw.append('Kąt dopełniający lub odwrócony wymaga oddzielnej kontroli.')
        else:
            stan=kontrola_pomiaru(typ,refs,pomiar)
            if stan=='sprzeczny': uw.append('Wartość natywna nie odpowiada odczytanej projekcji.'); blad=True
            elif stan=='niepotwierdzony': uw.append('Nie potwierdzono niezależnie wartości z referencji.')
        dodatkowe={k:str(getattr(o,k)) for k in ('ShowSupplementary','Inverted','OverTolerance','UnderTolerance','EqualTolerance','ArbitraryTolerances','RTGwint','RTGwintPomiar','RTSrednicaPrzekroju') if hasattr(o,k)}
        # Oryginalny getText pozostaje bez zmian; dowód jednostki jest osobny.
        if pomiar is not None and not arbitrary and tryb=='Projected' and not blad and not uw:
            from rt_tekst_natywny_cad import jednostka_odczytu
            jednostka=jednostka_odczytu(abs(pomiar),typ)
            if jednostka is not None: dodatkowe['jednostka_odczytu']=jednostka
        d['wymiary'][o.Name]=dict(typ=typ,pomiar=pomiar,tekst=tekst,format=str(o.FormatSpec),tryb=tryb,arbitrary=arbitrary,dodatkowe=dodatkowe,refs=refs,uwaga='; '.join(uw),blad=blad)
    # Normalizacja i sprawdzenie dokładnie tego, co trafi do FCStd.
    return odczyt(zapis(d)), katalogi


def diagnostyka(page):
    """Dane dla Precision bez dialogów. Brak punktu nie ukrywa bieżących błędów.
    Licznik dotyczy jedynie lokalnego odczytu pomiarów, nie kompletności rysunku.
    """
    from rt_punkt_kontrolny import Uwaga
    try:
        teraz,kat=migawka(page); tekst=getattr(page,POLE,'')
        if tekst: uw=porownaj(odczyt(tekst),teraz,kat)
        else: uw=[Uwaga('niepotwierdzony',n,w['uwaga'],w['blad']) for n,w in teraz['wymiary'].items() if w['uwaga']]
        bledy=sum(w['blad'] for w in teraz['wymiary'].values())
        stan='zmiany' if any(u.blokuje for u in uw) else 'do_kontroli' if tekst else 'brak_punktu'
        return dict(stan=stan,liczba_wymiarow=len(teraz['wymiary']),zgodne_lokalnie=sum(not w['uwaga'] for w in teraz['wymiary'].values()),bledy=bledy,uwagi=[u.dane() for u in uw],opis=raport(uw))
    except Exception as e:
        return dict(stan='niepotwierdzony',liczba_wymiarow=None,zgodne_lokalnie=None,bledy=None,uwagi=[],opis='Nie ukończono odczytu: '+str(e))


def podpis_stron(strony):
    """Lekki względem HLR podpis całej dokumentacji w jednym przebiegu.
    Nie obejmuje wyglądu i położeń napisów, aby pozwolić dodawać wymiary.
    """
    from rt_bryla import ksztalt_globalny, ten_sam
    from rt_warsztat import widoki_strony
    strony=tuple(strony)
    if not strony or len({p.Document.Name for p in strony})!=1: raise ValueError('Wymagany jeden dokument.')
    pamiec={}; wynik=[]
    for page in strony:
        wid=[]
        for v in widoki_strony(page):
            if not v.Source or getattr(v,'XSource',[]): raise ValueError('Niepotwierdzone źródło widoku: '+v.Name)
            zs=[]
            for o in v.Source:
                if o is None or not ten_sam(page.Document.getObject(o.Name),o): raise ValueError('Obce źródło widoku.')
                _stan(o)
                if o.Name not in pamiec:
                    b=ksztalt_globalny(o).exportBrepToString()
                    if isinstance(b,str): b=b.encode('utf-8')
                    if not isinstance(b,bytes) or not b: raise ValueError('Nie odczytano BREP.')
                    pamiec[o.Name]=sha256(b).hexdigest()
                zs.append((o.Name,pamiec[o.Name]))
            dane=[v.Name,v.TypeId,zs,_wektor(v.Direction),_wektor(v.XDirection),liczba(v.Rotation),liczba(v.getScale()),bool(getattr(v,'Perspective',False))]
            if v.isDerivedFrom('TechDraw::DrawViewSection'): dane.extend((v.BaseView.Name,_wektor(v.SectionOrigin),_wektor(v.SectionNormal)))
            if v.isDerivedFrom('TechDraw::DrawViewDetail'): dane.extend((v.BaseView.Name,_wektor(v.AnchorPoint),liczba(v.Radius)))
            wid.append(dane)
        if not wid: raise ValueError('Brak widoków arkusza: '+page.Name)
        wynik.append((page.Name,sorted(wid,key=lambda v:v[0]),getattr(page,'RTBazaPolozenia','')))
    return zapis(wynik)


def sprawdz(page):
    tekst=getattr(page,POLE,'')
    if not tekst: return None
    przed=odczyt(tekst); teraz,kat=migawka(page)
    return porownaj(przed,teraz,kat)


def blokada(page):
    uw=sprawdz(page)
    if uw is not None and any(u.blokuje for u in uw):
        raise ValueError('Punkt kontrolny wykrył zmiany. Sprawdź rewizję przed automatycznym wymiarowaniem.\n'+raport(uw))


def raport_strony(page):
    d=diagnostyka(page)
    opis='Nie zapisano punktu odniesienia. Zgodność między rewizjami nieustalona.\n' if not getattr(page,POLE,'') else ''
    if d['liczba_wymiarow'] is not None:
        opis+=f'Lokalnie sprawdzone wartości: {d["zgodne_lokalnie"]}/{d["liczba_wymiarow"]}. Błędy: {d["bledy"]}.\n'
    return 'PUNKT KONTROLNY REWIZJI\n'+opis+d['opis']


def utrwal(page,oczekiwany):
    teraz,_=migawka(page)
    if teraz!=oczekiwany: raise ValueError('Arkusz zmienił się przed zapisem punktu kontrolnego.')
    if any(w['blad'] for w in teraz['wymiary'].values()): raise ValueError('Nie zapisano punktu: wykryto błędny pomiar.')
    tekst=zapis(teraz); doc=page.Document
    doc.openTransaction('Zapis punktu kontrolnego rewizji')
    try:
        if POLE not in page.PropertiesList:
            page.addProperty('App::PropertyString',POLE,'Rysunek techniczny','Punkt odniesienia rewizji rysunku (JSON)')
        setattr(page,POLE,tekst); doc.recompute()
        if getattr(page,POLE)!=tekst or migawka(page)[0]!=teraz: raise ValueError('Nie potwierdzono zapisu punktu kontrolnego.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return len(teraz['wymiary'])


class PunktKontrolny:
    def GetResources(self):
        return {'MenuText':'Zapisz punkt kontrolny rewizji','ToolTip':'Zapisz aktualne odniesienia w FCStd po sprawdzeniu rysunku. Kolejne zmiany wykryje kontrola.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCADGui as Gui
        from rt_warsztat import Q
        from rt_wymiary import komunikat
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1 or zaz[0].TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz jeden arkusz TechDraw.')
            page=zaz[0]
            from rt_proces_cad import gotowy
            gotowy(page); dane,_=migawka(page)
            braki=sum(bool(w['uwaga']) for w in dane['wymiary'].values())
            opis=raport_strony(page)+f'\n\nZapisać nowy punkt odniesienia? Wymiary: {len(dane["wymiary"])}, bez pełnego dowodu: {braki}. Poprzedni punkt zastąpi nowy. Nie oznacza zatwierdzenia do produkcji.'
            if Q.QMessageBox.question(Gui.getMainWindow(),'Punkt kontrolny rewizji',opis,Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)==Q.QMessageBox.Yes:
                utrwal(page,dane)
        except Exception as e: komunikat('Punkt kontrolny rewizji',e)
