"""Nowy arkusz: wybór źródeł, orientacja, rzuty, przekrój, okno dialogowe i rejestracja poleceń."""
import os
from datetime import date
import FreeCAD as App
import FreeCADGui as Gui
import Part
import TechDrawGui  # noqa: F401 – rejestruje natywne polecenia TechDraw przed rejestruj()
from PySide import QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q = QtGui
from rt_uklad import uklad, opis_skali, skala_z_opisu, SKALE, skale_stylu, uklad_zwarty
from rt_zgodnosc import ustaw_enum, raport_bledu, opis_srodowiska, WERSJA
from rt_szablony import NAZWY, nazwa_szablonu
from rt_dane_tabliczki import nazwa_modelu, nazwa_rysunku
from rt_geometria import orientacja_z_kamery, nazwa_kierunku, czy_skosna
from rt_bryla import zrodla, ksztalt_globalny, obwiednia_rzutu
from rt_wymiary import gabaryty, Gabaryty, Wskaznik, UstawieniaWskaznika
from rt_wskaznik import WskaznikOkregow
from rt_warsztat import Cechy, Osie, Uporzadkuj, Kontrola, Wymagania
from rt_arkusz import RozmiescArkusz
from rt_gwinty import Gwint

KATALOG = os.path.dirname(__file__)
USTAWIENIA = 'User parameter:BaseApp/Preferences/Mod/RysunekTechniczny'
V = App.Vector
KIERUNKI = {'Przód': (V(0, -1, 0), V(1, 0, 0)), 'Tył': (V(0, 1, 0), V(-1, 0, 0)),
            'Lewo': (V(-1, 0, 0), V(0, -1, 0)), 'Prawo': (V(1, 0, 0), V(0, 1, 0)),
            'Góra': (V(0, 0, 1), V(1, 0, 0)), 'Dół': (V(0, 0, -1), V(1, 0, 0))}


def modele():
    from rt_bryla import wybierz_model
    return wybierz_model(App.ActiveDocument, Gui.Selection.getSelection())


def kamera():
    """(kierunek do widza, oś pozioma ekranu) widoku 3D dokumentu albo None.

    Gdy aktywne jest okno arkusza, bierzemy pierwszy widok 3D tego dokumentu.
    """
    try:
        gd = Gui.activeDocument()
        widok = gd.activeView()
        if not hasattr(widok, 'getCameraOrientation'):
            widoki = gd.mdiViewsOfType('Gui::View3DInventor')
            widok = widoki[0] if widoki else None
        rot = widok.getCameraOrientation()
    except Exception:
        return None
    return tuple(rot.multVec(V(0, 0, 1))), tuple(rot.multVec(V(1, 0, 0)))


def orientacja(tryb):
    if tryb == 'Zaznaczona płaszczyzna':
        for zaz in Gui.Selection.getSelectionEx():
            for nazwa in zaz.SubElementNames:
                nazwa = nazwa.split('.')[-1]
                if not nazwa.startswith('Face'):
                    continue
                # Ściana z kształtu globalnego: SubObjects zaznaczenia nie zawierają
                # położenia kontenerów (App::Part), a TechDraw rzutuje w układzie globalnym.
                sciana = ksztalt_globalny(zaz.Object).getElement(nazwa)
                if isinstance(sciana.Surface, Part.Plane):
                    n = sciana.normalAt(0, 0)
                    pion = V(0, 0, 1) if abs(n.z) < .99 else V(0, 1, 0)
                    return n, pion.cross(n).normalize()
        raise ValueError('Zaznacz płaską powierzchnię modelu.')
    if tryb == 'Aktualny widok':
        k = kamera()
        if k is None:
            raise ValueError('Brak aktywnego widoku 3D. Wybierz kierunek widoku głównego ręcznie.')
        n, x = orientacja_z_kamery(*k)
        return V(*n), V(*x)
    return KIERUNKI[tryb]


def opis_kamery():
    """Tekst do okna: jaki widok główny zostanie przyjęty z bieżącej kamery."""
    k = kamera()
    if k is None:
        return 'brak widoku 3D'
    n, _ = orientacja_z_kamery(*k)
    skosna = ', kamera skośna – przyjęto widok z boku' if czy_skosna(k[0]) else ''
    return f'{nazwa_kierunku(n)}{skosna}'


def rozmiary(obs, n, x):
    """Dokładne zakresy rzutu (szer, wys, głęb) i środek 3D, jak liczy je TechDraw."""
    return obwiednia_rzutu([ksztalt_globalny(o) for o in obs], n, x)


def etykieta_bez_numeru(doc,tekst):
    """TechDraw rysuje etykietę przekroju pod widokiem, a FreeCAD wymaga etykiet
    unikalnych w dokumencie i dopisuje „001”. Kolejny arkusz tego samego modelu
    dostaje więc niewidoczną różnicę (spację na końcu), a nie „Przekrój A–A001”."""
    zajete={o.Label for o in doc.Objects}
    wynik=tekst
    while wynik in zajete and len(wynik)<len(tekst)+40: wynik+=' '
    return wynik


def sekcja(doc,page,baza,obs,normalna,poziom,pozycja,symbol,x,y,skala):
    s=doc.addObject('TechDraw::DrawViewSection','Przekroj')
    page.addView(s)
    s.Source=obs; s.BaseView=baza
    # W aktualnym TechDraw Direction jest wyznaczane przez SectionNormal.
    s.SectionNormal=normalna; s.XDirection=poziom; s.SectionOrigin=pozycja
    if 'SectionDirection' in s.PropertiesList:
        ustaw_enum(s, 'SectionDirection', 'Aligned')
    s.SectionSymbol=symbol; s.Label=etykieta_bez_numeru(doc,'Przekrój '+symbol+'–'+symbol)
    ustaw_enum(s, 'ScaleType', 'Custom'); s.Scale=skala; s.X=x; s.Y=y
    if 'CutSurfaceDisplay' in s.PropertiesList: ustaw_enum(s, 'CutSurfaceDisplay', 'SvgHatch')
    return s


def wypelnij_tabliczke(t, plan, obs, dane):
    pola = dict(t.EditableTexts)
    wartosci = dict(dane or {})
    wartosci['Nazwa']=nazwa_rysunku(obs,wartosci.get('Nazwa'))
    if plan.get('styl','iso') in ('iso','warsztat','gost','lwow1931'):
        from rt_dane_tabliczki import domyslne
        wartosci={**domyslne(nazwa_modelu(obs),date.today().isoformat()),**wartosci}
    wartosci.update(Skala=opis_skali(plan['skala']), Format=plan['format'])
    wartosci.setdefault('Arkusz','1/1')
    for k, v in wartosci.items():
        if k in pola:
            pola[k] = v or '—'
    t.EditableTexts = pola


def rzut_glebokosci(boczny, gorny, przekroj_widok, przekroj):
    """Widok i kierunek wymiaru grubości: rzut boczny, górny, a bez nich przekrój.

    Przekrój pionowy biegnie wzdłuż -n (grubość poziomo), poziomy wzdłuż x (grubość pionowo).
    """
    if boczny is not None:
        return boczny, 0
    if gorny is not None:
        return gorny, 1
    if przekroj_widok is not None:
        return przekroj_widok, 0 if przekroj == 'Pionowy' else 1
    return None, 1


def utworz(obs,tryb,format_arkusza,lewy,gora,przekroj,ukryte,procent, styl="warsztat", pion=False, dane=None,
           auto_wymiary=True, skala=None, zwarty=False, wypelnij=False, rezerwa=14, odstep_min=22, tabliczka="standard", osie_wlasne=None, symbol_przekroju="A", preferuj_mniejszy=True, zglos_uwage=None, metoda='E', numeruj=True, ukryte_boczne=False):
    doc=App.ActiveDocument
    if osie_wlasne is None:
        n,x=orientacja(tryb)
    else:
        from rt_cechy import jednostkowy, prostopadly
        n,x=osie_wlasne; n=jednostkowy(n); x=prostopadly(n,x); n,x=V(*n),V(*x)
    (w,h,d),centrum=rozmiary(obs,n,x)
    plan=(uklad_zwarty(w,h,d,lewy,gora,przekroj,format_arkusza,styl,pion,skala,
                     wypelnij,rezerwa,odstep_min,preferuj_mniejszy and not wypelnij) if zwarty else
          uklad(w,h,d,lewy,gora,przekroj,format_arkusza,styl,pion,skala))
    from rt_rzutowanie import METODY, plan_metody
    if metoda=='A' and styl not in ('iso','warsztat'): raise ValueError('Trzeci kąt dostępny dla współczesnych arkuszy.')
    plan=plan_metody(plan,metoda)
    from rt_numeracja import numer_do_rysunku, potwierdz_cad
    pref = App.ParamGet(USTAWIENIA)
    dane = dict(dane or {})
    if numeruj:
        dane['Numer'] = numer_do_rysunku(pref, dane.get('Numer'))
    doc.openTransaction('Rysunek techniczny')
    try:
        page=doc.addObject('TechDraw::DrawPage','ArkuszRT'); page.Label='Rysunek – '+nazwa_rysunku(obs,(dane or {}).get('Nazwa'))
        t=doc.addObject('TechDraw::DrawSVGTemplate','SzablonRT')
        if metoda=='A':
            from dataclasses import replace
            from rt_wyglad import plik_szablonu,domyslny
            from rt_wyglad_cad import katalog_szablonow
            wyglad=replace(domyslny(styl),metoda=metoda)
            t.Template=plik_szablonu(katalog_szablonow(),plan['format'],pion,tabliczka,wyglad)
            page.addProperty('App::PropertyString','RTWyglad','Rysunek techniczny','Ustawienia wyglądu arkusza'); page.RTWyglad=wyglad.zapis()
        else: t.Template=os.path.join(KATALOG,'szablony',nazwa_szablonu(plan['format'],styl,pion,tabliczka))
        page.Template=t
        page.Scale=plan['skala']
        if 'ProjectionType' in page.PropertiesList:
            ustaw_enum(page, 'ProjectionType', METODY[metoda])
        wypelnij_tabliczke(t, plan, obs, dane)
        g=doc.addObject('TechDraw::DrawProjGroup','RzutyRT'); page.addView(g); g.Source=obs
        ustaw_enum(g, 'ProjectionType', METODY[metoda])
        ustaw_enum(g, 'ScaleType', 'Custom'); g.Scale=plan['skala']
        # addProjection zwraca nowe opakowanie Pythona; bierzemy obiekt z dokumentu,
        # aby porównania i powiązania dotyczyły tego samego obiektu co we właściwościach.
        front=doc.getObject(g.addProjection('Front').Name); front.Direction=n; front.XDirection=x
        front.Label='Przód'
        gorny=boczny=None
        if gora:
            gorny=doc.getObject(g.addProjection('Top').Name); gorny.Label='Góra'
        if lewy:
            boczny=doc.getObject(g.addProjection('Left').Name); boczny.Label='Lewy'
        from rt_uklad import polozenia_rzutow
        g.AutoDistribute=False; g.spacingX=plan.get('odstep_x',plan['odstep']); g.spacingY=plan.get('odstep_y',plan['odstep']); g.X=plan['x']; g.Y=plan['y']
        xy=polozenia_rzutow(plan,(w,h,d),metoda)
        for v in g.Views:
            if str(v.Type)!='Front': v.X,v.Y=xy[str(v.Type)]
        for v in g.Views:
            # ukryte_boczne: automat pokazuje głębokość kieszeni poza przekrojem w rzutach bocznych.
            if 'HardHidden' in v.PropertiesList: v.HardHidden=ukryte or (ukryte_boczne and str(v.Type)!='Front')
        doc.recompute()
        if przekroj:
            normalna=x if przekroj=='Pionowy' else n.cross(x)
            przesuniecie=(procent/100-.5)*(w if przekroj=='Pionowy' else h)
            poziom = -n if przekroj == 'Pionowy' else x
            s=sekcja(doc,page,front,obs,normalna,poziom,centrum+normalna*przesuniecie,symbol_przekroju,plan['sx'],plan['sy'],plan['skala'])
            doc.recompute(); s.X,s.Y=plan['sx'],plan['sy']
        doc.recompute(); doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    if numeruj:
        potwierdz_cad(App, pref, dane['Numer'])
    Gui.activeDocument().getObject(page.Name).show()
    if przekroj:
        try:
            from rt_kontrola_rzutow_cad import dopasuj_przekroj
            dopasuj_przekroj(s)
        except Exception as e:
            App.Console.PrintWarning('TechDraw Studio: nie potwierdzono położenia przekroju: '+str(e)+'\n')
            if zglos_uwage is not None: zglos_uwage('Położenie przekroju',e)
    if auto_wymiary:
        from rt_proces_cad import ponow_puste_rzuty
        try:
            ponow_puste_rzuty(page)
        except RuntimeError as e:
            App.Console.PrintWarning(str(e)+'\n')
            if zglos_uwage is not None:
                zglos_uwage('Geometria rzutów przed wymiarowaniem', e)
        try:
            gabaryty(doc, front, *rzut_glebokosci(boczny, gorny, s if przekroj else None, przekroj),
                      rzuty_zapasowe=tuple(g.Views))
        except Exception as e:
            App.Console.PrintWarning(raport_bledu('Gabaryty po utworzeniu arkusza', e, App.Version()))
            if zglos_uwage is not None: zglos_uwage('Gabaryty arkusza pomocniczego',e)
            else: Q.QMessageBox.warning(Gui.getMainWindow(),'Rysunek utworzony','Rysunek zachowano. Nie wszystkie automatyczne gabaryty zostały dodane.\n'+str(e))
    return page


class Okno(Q.QDialog):
    """Ustawienia nowego arkusza; ostatnie wybory zapamiętywane w preferencjach dodatku."""
    def __init__(self, nazwa=""):
        super().__init__(Gui.getMainWindow())
        p = App.ParamGet(USTAWIENIA)
        self.setWindowTitle(f'Rysunek techniczny {WERSJA} — nowy arkusz'); self.setMinimumWidth(440)
        f=Q.QFormLayout(self)
        self.orient=Q.QComboBox()
        self.orient.addItem(f'Aktualny widok ({opis_kamery()})', 'Aktualny widok')
        self.orient.addItem('Zaznaczona płaszczyzna', 'Zaznaczona płaszczyzna')
        for k in KIERUNKI:
            self.orient.addItem(k, k)
        self.orient.setCurrentIndex(p.GetInt('Orientacja', 0)); f.addRow('Widok główny',self.orient)
        self.format=Q.QComboBox(); self.format.addItems(['Auto','A4','A3'])
        self.format.setCurrentText(p.GetString('Format', 'Auto')); f.addRow('Format arkusza',self.format)
        self.skala=Q.QComboBox(); self.skala.addItems(['Auto', 'Auto – wypełnij arkusz'] + [opis_skali(s) for s in SKALE]); self.skala.setEditable(True)
        self.skala.setCurrentText(p.GetString('Skala', 'Auto')); f.addRow('Skala',self.skala)
        self.rezerwa=Q.QSpinBox(); self.rezerwa.setRange(14,40); self.rezerwa.setValue(p.GetInt('RezerwaWymiarow',22)); self.rezerwa.setSuffix(' mm'); f.addRow('Rezerwa wokół rzutów',self.rezerwa)
        self.odstep=Q.QSpinBox(); self.odstep.setRange(22,70); self.odstep.setValue(p.GetInt('Odstep',22)); self.odstep.setSuffix(' mm'); f.addRow('Minimalny odstęp rzutów',self.odstep)
        self.pion=Q.QCheckBox('Arkusz pionowy'); self.pion.setChecked(p.GetBool('Pion', False)); f.addRow(self.pion)
        self.styl=Q.QComboBox()
        for k,n in NAZWY.items():
            if k not in ('lwow','1955','1980'): self.styl.addItem(n,k)
        zapisany=p.GetString('Styl', 'warsztat')
        indeks=self.styl.findData('lwow1931' if zapisany=='lwow' else zapisany)
        self.styl.setCurrentIndex(indeks if indeks>=0 else self.styl.findData('iso'))
        f.addRow('Profil arkusza',self.styl)
        def odswiez_podzialki(*_):
            wartosc=self.skala.currentText()
            self.skala.clear(); self.skala.addItems(['Auto','Auto – wypełnij arkusz']+[opis_skali(q) for q in skale_stylu(self.styl.currentData())])
            self.skala.setCurrentText(wartosc)  # nie kasujemy jawnej skali ręcznej
        self.styl.currentIndexChanged.connect(odswiez_podzialki); odswiez_podzialki()
        profil_info=Q.QLabel('Auto: podziałki zalecane dla wybranego profilu. Wypełnienie: dopuszcza dowolną podziałkę.'); profil_info.setWordWrap(True); f.addRow(profil_info)
        self.lewy=Q.QCheckBox('Widok z lewej'); self.lewy.setChecked(p.GetBool('Lewy', True)); f.addRow(self.lewy)
        self.gora=Q.QCheckBox('Widok z góry'); self.gora.setChecked(p.GetBool('Gora', True)); f.addRow(self.gora)
        self.ukryte=Q.QCheckBox('Krawędzie niewidoczne'); self.ukryte.setChecked(p.GetBool('Ukryte', False)); f.addRow(self.ukryte)
        self.przekroj=Q.QComboBox(); self.przekroj.addItems(['Brak','Pionowy','Poziomy'])
        self.przekroj.setCurrentIndex(p.GetInt('Przekroj', 0)); f.addRow('Przekrój',self.przekroj)
        self.polozenie=Q.QSpinBox(); self.polozenie.setRange(1,99); self.polozenie.setValue(50); self.polozenie.setSuffix(' %'); f.addRow('Położenie cięcia',self.polozenie)
        self.auto_wymiary=Q.QCheckBox('Automatyczne wymiary gabarytowe'); self.auto_wymiary.setChecked(p.GetBool('AutoWymiary', True)); f.addRow(self.auto_wymiary)
        from rt_numeracja import nastepny
        self.dane={}
        for k,etykieta,domyslna in [('Nazwa','Nazwa części',nazwa),('Numer','Numer rysunku',nastepny(p)),('Material','Materiał / gatunek',''),('Autor','Opracował',p.GetString('Autor', '')),('Data','Data',date.today().isoformat()),('Rewizja','Rewizja',''),('Tolerancje','Tolerancje ogólne',''),('Technologia','Technologia','')]:
            ed=Q.QLineEdit(domyslna); self.dane[k]=ed; f.addRow(etykieta,ed)
        f.addRow(Q.QLabel('Metoda europejska (pierwszego kąta) • mm'))
        b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.accepted.connect(self.accept); b.rejected.connect(self.reject); f.addRow(b)

    def zapamietaj(self):
        p = App.ParamGet(USTAWIENIA)
        p.SetInt('Orientacja', self.orient.currentIndex()); p.SetString('Format', self.format.currentText())
        p.SetString('Skala', self.skala.currentText()); p.SetBool('Pion', self.pion.isChecked())
        p.SetString('Styl', self.styl.currentData()); p.SetBool('Lewy', self.lewy.isChecked())
        p.SetBool('Gora', self.gora.isChecked()); p.SetBool('Ukryte', self.ukryte.isChecked())
        p.SetInt('Przekroj', self.przekroj.currentIndex()); p.SetBool('AutoWymiary', self.auto_wymiary.isChecked())
        p.SetString('Autor', self.dane['Autor'].text().strip()); p.SetInt('RezerwaWymiarow',self.rezerwa.value()); p.SetInt('Odstep',self.odstep.value())

    def parametry(self):
        tekst_skali=self.skala.currentText().strip()
        skala = None if tekst_skali in ('Auto','Auto – wypełnij arkusz') else skala_z_opisu(tekst_skali)
        return dict(tryb=self.orient.currentData(), format_arkusza=self.format.currentText(),
                    lewy=self.lewy.isChecked(), gora=self.gora.isChecked(),
                    przekroj=None if self.przekroj.currentIndex() == 0 else self.przekroj.currentText(),
                    ukryte=self.ukryte.isChecked(), procent=self.polozenie.value(), styl=self.styl.currentData(),
                    pion=self.pion.isChecked(), dane={k: ed.text().strip() for k, ed in self.dane.items()},
                    auto_wymiary=self.auto_wymiary.isChecked(), skala=skala, zwarty=True,
                    wypelnij=tekst_skali=='Auto – wypełnij arkusz', rezerwa=self.rezerwa.value(), odstep_min=self.odstep.value())


class Polecenie:
    def GetResources(self):
        return {'MenuText':'Nowy rysunek automatyczny','ToolTip':'Utwórz rzuty, opcjonalny przekrój i gabaryty','Pixmap':os.path.join(KATALOG,'ikona.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try: obs=modele()
        except ValueError as e:
            Q.QMessageBox.information(Gui.getMainWindow(),'Rysunek techniczny',str(e)); return
        if not obs:
            Q.QMessageBox.information(Gui.getMainWindow(),'Rysunek techniczny','Zaznacz bryłę lub kilka obiektów w drzewie modelu.'); return
        o=Okno(nazwa_modelu(obs))
        if not o.exec_(): return
        try:
            parametry=o.parametry(); o.zapamietaj()
            page=utworz(obs, **parametry)
            if parametry['styl'] in ('gost','lwow1931'):
                from rt_wyglad import domyslny
                from rt_wyglad_cad import zastosuj_wyglad
                zastosuj_wyglad(page,domyslny(parametry['styl']))
        except Exception as e:
            App.Console.PrintError(raport_bledu('Nowy rysunek', e, App.Version()))
            Q.QMessageBox.critical(Gui.getMainWindow(),'Nie utworzono rysunku',f'{e}\n\n{opis_srodowiska(App.Version())}\nSzczegóły: widok raportu FreeCAD.')


def rejestruj():
    Gui.addCommand('RT_Nowy',Polecenie())
    Gui.addCommand('RT_Gabaryty',Gabaryty())
    Gui.addCommand('RT_Okregi',WskaznikOkregow())
    Gui.addCommand('RT_Wskaznik',Wskaznik())
    Gui.addCommand('RT_Czulosc',UstawieniaWskaznika())
    Gui.addCommand('RT_Cechy', Cechy())
    Gui.addCommand('RT_Osie', Osie())
    Gui.addCommand('RT_UkladWymiarow', Uporzadkuj())
    Gui.addCommand('RT_Kontrola', Kontrola())
    Gui.addCommand('RT_RozmiescArkusz', RozmiescArkusz())
    Gui.addCommand('RT_Gwint', Gwint())
    Gui.addCommand('RT_Wymagania', Wymagania())
    lista=['RT_Nowy','RT_Gabaryty','RT_Okregi','RT_Wskaznik','RT_Czulosc',
           'RT_Cechy','RT_UkladWymiarow','RT_RozmiescArkusz','RT_Gwint','RT_Osie','RT_Wymagania','RT_Kontrola']
    try:
        from rt_szczegoly import Szczegol
        Gui.addCommand('RT_Szczegol', Szczegol()); lista.append('RT_Szczegol')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Narzędzie szczegółów',e,App.Version()))
    try:
        from rt_dodatkowe_cad import DodatkoweWidoki
        for id,rodzaj in (("RT_AutoSzczegoly","szczegoly"),("RT_AutoPrzekroje","przekroje")):
            Gui.addCommand(id,DodatkoweWidoki(rodzaj)); lista.append(id)
    except Exception as e:
        App.Console.PrintWarning(raport_bledu("Widoki uzupełniające",e,App.Version()))
    try:
        from rt_powiazania_cad import Wymiary3D
        Gui.addCommand('RT_Wymiary3D', Wymiary3D()); lista.append('RT_Wymiary3D')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Wymiary z modelu 3D',e,App.Version()))
    try:
        from rt_plan_calego_cad import PlanArkusza
        Gui.addCommand('RT_PlanArkusza', PlanArkusza()); lista.append('RT_PlanArkusza')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Plan wymiarów arkusza',e,App.Version()))
    try:
        from rt_plan_dokumentacji_cad import PlanDokumentacji
        Gui.addCommand("RT_PlanDokumentacji", PlanDokumentacji()); lista.append("RT_PlanDokumentacji")
        Gui.addCommand("RT_ZwarteRozstawy", PlanDokumentacji(zwarte=True)); lista.append("RT_ZwarteRozstawy")
        Gui.addCommand("RT_ZwarteFazy", PlanDokumentacji(fazy=True)); lista.append("RT_ZwarteFazy")
    except Exception as e:
        App.Console.PrintWarning(raport_bledu("Plan dokumentacji",e,App.Version()))
    try:
        from rt_rozmieszczenie_cad import RozmiescUzupelnienia
        Gui.addCommand('RT_RozmiescUzupelnienia', RozmiescUzupelnienia()); lista.append('RT_RozmiescUzupelnienia')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Układ widoków uzupełniających',e,App.Version()))
    try:
        from rt_katy_cad import Katy
        Gui.addCommand('RT_Katy', Katy()); lista.append('RT_Katy')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Wymiary kątowe',e,App.Version()))
    try:
        from rt_proces_cad import OpracujArkusze
        Gui.addCommand('RT_OpracujArkusze', OpracujArkusze()); lista.append('RT_OpracujArkusze')
    except Exception as e:
        App.Console.PrintWarning(raport_bledu('Opracowanie istniejących arkuszy',e,App.Version()))
    from rt_korekta_ukladu_cad import KorektaKolizji
    Gui.addCommand('RT_KorektaKolizji', KorektaKolizji()); lista.append('RT_KorektaKolizji')
    from rt_baza_zapisana_cad import BazaPolozenia
    Gui.addCommand('RT_BazaPolozenia', BazaPolozenia()); lista.append('RT_BazaPolozenia')
    from rt_punkt_kontrolny_cad import PunktKontrolny
    Gui.addCommand('RT_PunktKontrolny', PunktKontrolny()); lista.append('RT_PunktKontrolny')
    from rt_wymagania_cad import DecyzjeTechnologiczne
    Gui.addCommand('RT_DecyzjeTechnologiczne', DecyzjeTechnologiczne()); lista.append('RT_DecyzjeTechnologiczne')
    from rt_odbior_wykonawczy_cad import OdbiorWykonawczy
    Gui.addCommand('RT_OdbiorWykonawczy', OdbiorWykonawczy()); lista.append('RT_OdbiorWykonawczy')
    from rt_narzedzia_084 import Narzedzie
    for ident,tryb in (('RT_MinimumRzutow','minimum'),('RT_RozpoznanieDodatkowe','cechy'),('RT_AudytZapisu','zapis'),('RT_ProxyIlustracja','proxy')):
        Gui.addCommand(ident,Narzedzie(tryb)); lista.append(ident)
    dostepne = Gui.listCommands()
    # Natywne narzędzia TechDraw dołączamy tylko wtedy, gdy ta wersja je udostępnia.
    for id in ('TechDraw_DiameterDimension','TechDraw_RadiusDimension','TechDraw_HorizontalDimension',
               'TechDraw_VerticalDimension','TechDraw_HorizontalExtentDimension','TechDraw_VerticalExtentDimension',
               'TechDraw_LengthDimension','TechDraw_SectionView','TechDraw_Dimension','TechDraw_DetailView',
               'TechDraw_ExtensionThreadHoleSide','TechDraw_ExtensionThreadHoleBottom',
               'TechDraw_ExtensionThreadBoltSide','TechDraw_ExtensionThreadBoltBottom'):
        if id in dostepne: lista.append(id)
    return lista
