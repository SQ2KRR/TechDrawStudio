"""Panel TechDraw Studio (STUDIO Precision 1.0): model → styl → rzuty → arkusz → opracuj.

Niemodalny panel, bez zmian globalnych preferencji TechDraw. Wszystkie
dotychczasowe funkcje pozostają dostępne — rzadziej używane są w zwijanej
sekcji „Zaawansowane” i w menu ⋯, a nie usunięte.
"""
from rt_jezyk import tr, jezyk_sesji
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtSvg
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_style import PROFILE_WYBORU as PROFILE, PROFILE_MENU, PLANSZE_HISTORYCZNE, styl_zapamietany, profil_wykonawczy
from rt_wyglad import Wyglad, domyslny, miniatura_stylu, kontrast
from rt_wyglad_cad import zastosuj_wyglad
from rt_szablony import TABLICZKI, POLA, pola_stylu
from rt_gost_pl import POLA_DODATKOWE
from datetime import date
from time import monotonic
from rt_panel_model import GRUPY, planuj, podglad
from rt_uklad import opis_skali, skala_z_opisu
from rt_zgodnosc import raport_bledu
from rt_dane_tabliczki import nazwa_modelu, nazwa_dokumentu, nazwa_nowego_modelu
from rt_przeplyw_studio import wybierz_arkusz, dane_po_zmianie, opis_przyczyny
import rt_studio_ui as S

_panel=None
STYLE_PLANSZ=('leonardo','tesla','edison','plakat')
# Krótkie opisy stylów w kartach wyboru (epoka i to, co powstaje).
OPISY={
    'leonardo':('ok. 1500','Studium piórem: szkice przestrzenne, kreskowanie leworęczne, notatki lustrzane z danych modelu.'),
    'plakat':('plakat','Plakat z modelu: tytuł kursywą, widok ogólny piórem, rzuty w podziałce z wymiarami, dane z pomiarów, róża wiatrów, pieczęć i tabliczka.'),
    'edison':('1880','Arkusz patentowy: cienka, równa kreska, dużo bieli, delikatny światłocień.'),
    'tesla':('1888','Arkusz patentowy: mocny kontur, linie cienia, gęste tworzące walców, odnośniki literowe.'),
    'lwow1931':('1931','Natywny arkusz wykonawczy: pismo kreślarskie pochyłe, hierarchia kresek wg podręcznika 1931.'),
    'gost':('1968–1981','Natywny arkusz wykonawczy z polską tabliczką wzorowaną na ESKD (rama 20/5 mm).'),
    'iso':('współczesny','Natywna dokumentacja wykonawcza: marginesy 20/10 mm, strefy, pismo wymiarów 3,5 mm i zalecane podziałki.'),
    'warsztat':('współczesny','Natywny arkusz warsztatowy: marginesy 5 mm, grubsze kontury i większe pismo wymiarów. Domyślna podwójna ramka.'),
}
ARCHIWALNE=(('lwow','Szkoła lwowska 1935 (dawny profil)'),('1955','Polska 1955'),('1980','PN 1980'),('1989','Ploter 1989'))


class ObserwatorZaznaczenia:
    """Odświeża opis kroku „Model” po zmianie zaznaczenia w drzewie lub w 3D."""
    def __init__(self,panel): self.panel=panel
    def _zmiana(self,*_):
        p=self.panel
        if p is not None: QtCore.QTimer.singleShot(0,p.zaznaczenie_zmienione)
    addSelection=removeSelection=setSelection=clearSelection=_zmiana


class Panel(Q.QDockWidget):
    def __init__(self):
        super().__init__('TechDraw Studio', Gui.getMainWindow())
        self.setObjectName('RTPanelGlowny')
        self.setAllowedAreas(QtCore.Qt.LeftDockWidgetArea | QtCore.Qt.RightDockWidgetArea)
        import rt_polecenia as R
        self.R=R; self.pref=App.ParamGet(R.USTAWIENIA); self.zajety=False
        self.cel_skali=None; self.wczytywanie=False
        self.obwiednia=(60,30,20); self.opis_obwiedni='Przykład 60 × 30 × 20 mm'
        self.styl=styl_zapamietany(self.pref.GetString('Styl','iso'))
        if self.styl in ('lwow',): self.styl='lwow1931'
        self._podglad_obraz=None; self._obserwator=None
        self._zmiany_danych=set(); self._wczytywanie_danych=False; self._litery_plansz={}
        self._pochodzenie_nazwy=None
        self._diag=[]; self._etap=''; self._cel_modelu=None; self._ustawienia_ostatnie=None
        self.zbuduj()
        try: wczytany=Wyglad.odczytaj(self.pref.GetString('WygladJSON','')); wczytany=wczytany if wczytany.styl==self.styl else domyslny(self.styl)
        except (ValueError,TypeError): wczytany=domyslny(self.styl)
        from dataclasses import replace
        from rt_ramki import RAMKI
        r=self.pref.GetString('Ramka_'+self.styl,wczytany.ramka)
        from dataclasses import replace
        if self.styl in ('iso','warsztat'): wczytany=replace(wczytany,metoda=self.metoda.currentData() or 'E',barwy_siatki=self.barwy_siatki,siatka=self.siatka.currentData() or 'brak',siatka_druk=self.siatka_druk.isChecked())
        self.ustaw_wyglad(replace(wczytany,ramka=r if r in RAMKI else 'auto')); self.zaznacz_styl(self.styl)
        self.timer=QtCore.QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(120); self.timer.timeout.connect(self.odswiez)
        self.timer_podgladu=QtCore.QTimer(self); self.timer_podgladu.setSingleShot(True); self.timer_podgladu.setInterval(700); self.timer_podgladu.timeout.connect(self.odswiez_podglad)
        for sygnal in (self.format.currentIndexChanged,self.tabliczka.currentIndexChanged,self.pion.toggled,self.tryb_skali.currentIndexChanged,self.procent.valueChanged,self.rezerwa.valueChanged,self.odstep.valueChanged,self.lewy.toggled,self.gora.toggled,self.przekroj.currentIndexChanged,self.orient.currentIndexChanged): sygnal.connect(self.odloz)
        self.orient.currentIndexChanged.connect(self.reset_obwiedni)
        for sygnal in (self.papier.currentIndexChanged,self.postarzenie.valueChanged,self.faktura.valueChanged,self.charakter.valueChanged,self.pismo.currentFontChanged,self.wysokosc.valueChanged,self.kontur.valueChanged,self.grubosc_ukrytych.valueChanged,self.grubosc_wymiarow.valueChanged,self.stylizuj.toggled): sygnal.connect(self.odloz)
        for sygnal in (self.orient.currentIndexChanged,self.lewy.toggled,self.gora.toggled,self.przeciwlegly.toggled,self.izometria.toggled,self.ukryte.toggled,self.przekroj.currentIndexChanged,self.ciecie.valueChanged,self.faktura.valueChanged,self.format.currentIndexChanged,self.pion.toggled,self.tabliczka.currentIndexChanged,*(p.toggled for p in self.przelaczniki_planszy.values())):
            sygnal.connect(self.zaplanuj_podglad)
        for kk,e in self.dane.items():
            e.editingFinished.connect(self.zaplanuj_podglad); e.editingFinished.connect(self.odswiez_opisy)
            e.editingFinished.connect(lambda kk=kk:self.zapamietaj_pole(kk))
            e.textChanged.connect(lambda _,kk=kk:self.zmieniono_dane(kk))
        self.odswiez()


    # ------------------------------------------------------------ budowa
    def zbuduj(self):
        korzen=Q.QWidget(); korzen.setProperty('studio_root','true'); self.korzen=korzen
        uklad_k=Q.QVBoxLayout(korzen); uklad_k.setContentsMargins(0,0,0,0); uklad_k.setSpacing(0)
        from pathlib import Path
        self.naglowek=S.Naglowek('TechDraw Studio','Rysunek techniczny • plansze epok',Path(__file__).with_name('ikona.svg'),modul='tech')
        uklad_k.addWidget(self.naglowek)
        self.status=S.Komunikat('Wybierz model i styl, następnie generuj.'); self.status.setTextFormat(QtCore.Qt.PlainText)
        w=Q.QWidget(); u=Q.QVBoxLayout(w); u.setContentsMargins(8,8,8,0); u.addWidget(self.status)
        self.opis_postepu=S.rola(Q.QLabel(''),'opis'); self.opis_postepu.setWordWrap(True); u.addWidget(self.opis_postepu)
        self.wiersz_postepu = Q.QWidget()
        pasek = Q.QHBoxLayout(self.wiersz_postepu)
        pasek.setContentsMargins(0, 0, 0, 0)
        self.pasek_postepu = Q.QProgressBar()
        self.pasek_postepu.setMinimumHeight(22)
        self.pasek_postepu.setTextVisible(False)
        self.procent_postepu = Q.QLabel()
        self.procent_postepu.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        pasek.addWidget(self.pasek_postepu, 1)
        pasek.addWidget(self.procent_postepu)
        u.addWidget(self.wiersz_postepu)
        self.opis_postepu.hide()
        self.wiersz_postepu.hide()
        self.szczegoly_diag=Q.QPushButton(tr('Szczegóły ostatniej operacji…')); self.szczegoly_diag.clicked.connect(self.pokaz_diagnoze); self.szczegoly_diag.hide(); u.addWidget(self.szczegoly_diag); uklad_k.addWidget(w)
        obszar=Q.QScrollArea(); self.obszar_ustawien=obszar; obszar.setWidgetResizable(True); obszar.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        obszar.setFrameShape(Q.QFrame.NoFrame); uklad_k.addWidget(obszar,1)
        zaw=Q.QWidget(); obszar.setWidget(zaw); self.uklad=Q.QVBoxLayout(zaw); self.uklad.setContentsMargins(8,8,8,8); self.uklad.setSpacing(8)
        self.pasek=S.PasekAkcji(); uklad_k.addWidget(self.pasek)
        self.glowny=self.pasek.glowny('Opracuj rysunek','Tworzy natywny arkusz TechDraw z zaznaczonej bryły według kroków 1–4. Style epok tworzą także planszę prezentacyjną.')
        self.glowny.clicked.connect(self.opracuj_rysunek)
        zapisz = self.pasek.pomocniczy('Zapisz jako…', 'Eksport bieżącego arkusza TechDraw do PNG, PDF, SVG lub JPG.')
        zapisz.clicked.connect(self.zapisz_arkusz)
        png = self.pasek.pomocniczy('PNG…', 'Zapisz bieżący arkusz jako PNG w 300 DPI.')
        png.clicked.connect(lambda: self.zapisz_arkusz(tylko_png=True))
        self.szczegolowe_arkusze=S.przelacznik('Dodatkowe arkusze i szczegóły',False,'Domyślnie powstaje jeden arkusz. Włącz, aby automat tworzył dodatkowe przekroje i widoki szczegółowe. Może to znacznie wydłużyć pracę.')
        u.addWidget(self.szczegolowe_arkusze)
        self.pomocniczy_arkusz=Q.QPushButton(tr('Utwórz arkusz wykonawczy…')); self.pomocniczy_arkusz.setToolTip(tr('Osobne polecenie: tworzy dokumentację wykonawczą z bieżącego modelu. Nie jest wymagana do generowania planszy historycznej.')); self.pomocniczy_arkusz.clicked.connect(self.nowy_arkusz_z_ustawien); u.addWidget(self.pomocniczy_arkusz)
        self.plansza_epoki=self.pasek.pomocniczy('Plansza epoki','Plansza Leonarda, Tesli lub Edisona z istniejącego arkusza (zaznacz arkusz). Arkusz wykonawczy pozostaje bez zmian.')
        self.plansza_epoki.clicked.connect(self.plansza_historyczna)
        self.setWidget(korzen); self.setMinimumWidth(396)
        self.krok_model(); self.krok_styl(); self.krok_podstawowe(); self.krok_podglad()
        # Szczegóły na drugim poziomie: zwinięta karta „Więcej ustawień” z dotychczasowymi krokami.
        self.krok_wiecej=S.Krok('','Więcej ustawień',self.pref.GetBool('RozwinWiecejV10',False))
        self.krok_wiecej.przelaczono.connect(lambda v:self.pref.SetBool('RozwinWiecejV10',v))
        self.krok_wiecej.setToolTip(tr('Rzadziej zmieniane nastawy: wszystkie pola tabliczki, kierunki rzutów, ramka, siatka, odbitki i teksty planszy.'))
        self.uklad.addWidget(self.krok_wiecej)
        glowny_uklad=self.uklad; self.uklad=self.krok_wiecej.uklad
        try:
            self.krok_dane(); self.krok_rzuty(); self.krok_arkusz(); self.krok_plansza()
        finally:
            self.uklad=glowny_uklad
        for k in (self.krok_danych,self.krok3,self.krok4,self.krok5): k.numer.hide()
        self.krok_zaawansowane()
        self.wypelnij_podstawowe()
        # Długie nazwy w rozwijanych listach nie powinny poszerzać całej karty.
        for lista in (self.ramka, self.kolor_odbitki, self.kolor_plakatu):
            lista.setSizeAdjustPolicy(Q.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            lista.setMinimumContentsLength(15)
            lista.setSizePolicy(Q.QSizePolicy.Expanding, Q.QSizePolicy.Fixed)
        self.ostatni_arkusz=None; self.opis_przycisku()
        self.uklad.addStretch(1)
        self.menu_naglowka()
        self.podpowiedzi=S.Podpowiedzi(korzen,self.pref.GetBool('Podpowiedzi',True))
        self.naglowek.podpowiedzi.setChecked(self.podpowiedzi.wlaczone)
        self.naglowek.podpowiedzi.toggled.connect(self.przelacz_podpowiedzi)
        self.zastosuj_motyw(self.pref.GetString('MotywUI','system'))

    def krok_model(self):
        k=S.Krok(1,'Model',True); self.uklad.addWidget(k); self.krok1=k
        self.opis_modelu=S.opis('—'); k.uklad.addWidget(self.opis_modelu)
        from rt_proces import TRYBY
        self.tryb_pracy=S.Segmenty([(a,{'auto':'Automatycznie','polauto':'Z potwierdzeniem','reczny':'Ręcznie'}.get(a,b)) for a,b in TRYBY.items()],
                                    'auto')
        self.tryb_pracy.zmieniono.connect(lambda v:self.pref.SetString('TrybPracy',v))
        self.tryb_pracy.zmieniono.connect(self.opis_przycisku)
        self.tryb_pracy.setToolTip(tr('Automatycznie: rzuty, przekroje, wymiary i raport braków. Z potwierdzeniem: zatwierdzasz propozycje. Ręcznie: sam arkusz z rzutami i gabarytami.'))
        # Wybór sposobu opracowania dotyczy dokumentacji, nie plansz.
        self.tryb_pracy.hide()

    def krok_styl(self):
        k=S.Krok(2,'Styl rysunku',True); self.uklad.addWidget(k); self.krok2=k
        kafle=[]
        for klucz,p in PROFILE_MENU.items():
            obraz=self.miniatura_kafla(klucz)
            kafel=S.Kafel(klucz,p.nazwa,OPISY.get(klucz,(p.epoka,''))[0],obraz)
            kafel.setToolTip(tr(OPISY.get(klucz,('',p.epoka))[1])); kafle.append(kafel)
        self.siatka_stylow=S.SiatkaKafli(kafle); self.siatka_stylow.wybrano.connect(self.wybierz_styl)
        k.uklad.addWidget(self.siatka_stylow)
        self.opis_stylu=S.opis(''); k.uklad.addWidget(self.opis_stylu)
        # Zgodność ze starszym kodem: miniatura stylu jako ukryta etykieta.
        self.miniatura=Q.QLabel(); self.miniatura.hide()

    def krok_dane(self):
        k=S.Krok('','Dane i teksty',self.pref.GetBool('RozwinDaneV10',False)); self.uklad.addWidget(k); self.krok_danych=k
        k.przelaczono.connect(lambda v:self.pref.SetBool('RozwinDaneV10',v))
        f=k.formularz(); self.formularz_danych=f
        from rt_pomoc_pol import wiersz
        self.dane={}; self.wiersze_danych={}
        for kk in ('Nazwa','Numer','Material','Autor','Data'):
            ed=Q.QLineEdit(); self.dane[kk]=ed; w=wiersz(Q,ed,kk,self); self.wiersze_danych[kk]=w
            (self.formularz_podstawowy if kk!='Data' else f).addRow(tr(POLA[kk]),w)
        self.dane['Nazwa'].setPlaceholderText(tr('Automatycznie: nazwa dokumentu')); self.dane['Nazwa'].setToolTip(tr('Domyślnie najwyższa nazwa w drzewie FreeCAD. Wpisz własny tytuł, aby ją zastąpić.')); self.dane['Material'].setPlaceholderText(tr('np. stal C45 — tylko znany materiał'))
        self.wiecej_pol=Q.QWidget(); f2=Q.QFormLayout(self.wiecej_pol); f2.setContentsMargins(0,0,0,0)
        self.formularz_dodatkowy=f2
        for kk in ('Rewizja','Tolerancje','Technologia',*POLA_DODATKOWE):
            ed=Q.QLineEdit(); self.dane[kk]=ed; w=wiersz(Q,ed,kk,self); self.wiersze_danych[kk]=w; f2.addRow(tr(pola_stylu('gost')[kk]),w)
        self.wiecej_pol.hide()
        b=Q.QToolButton(); self.przycisk_wiecej_pol=b; b.setText(tr('Więcej pól tabliczki')); b.setCheckable(True); b.setArrowType(QtCore.Qt.RightArrow); b.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        b.toggled.connect(lambda v:(self.wiecej_pol.setVisible(v),b.setArrowType(QtCore.Qt.DownArrow if v else QtCore.Qt.RightArrow)))
        f.addRow(b); f.addRow(self.wiecej_pol)
        from rt_dane_tabliczki import domyslne, KLUCZE_PREFERENCJI
        dane=domyslne('',date.today().isoformat())
        for kk,pk in KLUCZE_PREFERENCJI.items(): dane[kk]=self.pref.GetString(pk,dane[kk])
        from rt_numeracja import nastepny
        dane['Numer']=nastepny(self.pref)
        for kk,ed in self.dane.items(): ed.setText(dane.get(kk,''))
        self.dane['Numer'].setToolTip(tr('Numer następnego rysunku. Zwiększa się po utworzeniu arkusza, także po ponownym uruchomieniu. Możesz wpisać np. RT-009; następny będzie RT-010. Identyfikator bez cyfr na końcu nie zmienia serii.'))
        self.dane['Data'].setToolTip(tr('Domyślnie aktualna data systemowa. Możesz ją zmienić dla bieżącego rysunku.'))
        self.dane['Tolerancje'].setPlaceholderText(tr('np. ±0,15 mm lub uzgodniona norma i klasa'))
        self.dane['Technologia'].setPlaceholderText(tr('np. toczenie, frezowanie, gratowanie'))
        e=Q.QPushButton(tr('Edytuj tabliczkę istniejącego arkusza…')); self.przycisk_tabliczki=e; e.clicked.connect(self.edytuj_tabliczke)
        e.setToolTip(tr('Edytuje zaznaczony lub ostatni arkusz. Zmienia tylko dane tabliczki, nie rzuty i wymiary.'))
        f.addRow(e)
        b=Q.QPushButton(tr('Wstaw przykłady do pustych pól…')); b.setToolTip(tr('Wypełnia nieustalone pola danymi demonstracyjnymi, nie danymi modelu.')); b.clicked.connect(self.wstaw_przyklady_tabliczki); f.addRow(b)


    def wstaw_przyklady_tabliczki(self,*_):
        from rt_pomoc_pol import PRZYKLADOWA_TABLICZKA
        from rt_dane_tabliczki import brak_danych
        if Q.QMessageBox.question(self,tr('Dane demonstracyjne'),tr('Wstawić przykładowe dane? Materiał, tolerancje, masa i nazwiska w przykładzie nie pochodzą z modelu.'))!=Q.QMessageBox.Yes: return
        for k in pola_stylu(profil_wykonawczy(self.styl)):
            if k not in ('Nazwa','Numer') and k in self.dane and k in PRZYKLADOWA_TABLICZKA and brak_danych(self.dane[k].text()):
                self.dane[k].setText(PRZYKLADOWA_TABLICZKA[k])
        self.przycisk_wiecej_pol.setChecked(True)


    def krok_podstawowe(self):
        """Karta 3: tylko nastawy potrzebne przy każdym rysunku. Resztę ukrywa „Więcej ustawień”."""
        k=S.Krok(3,'Najważniejsze ustawienia',True); self.uklad.addWidget(k); self.krok_podst=k
        self.formularz_podstawowy=k.formularz()

    def wypelnij_podstawowe(self):
        """Pośredniki zsynchronizowane z kontrolkami szczegółowymi (jedno źródło prawdy)."""
        f=self.formularz_podstawowy
        # --- arkusz wykonawczy
        self.grupa_arkusza=Q.QWidget(); fa=Q.QFormLayout(self.grupa_arkusza); fa.setContentsMargins(0,0,0,0)
        fa.setFieldGrowthPolicy(Q.QFormLayout.AllNonFixedFieldsGrow); fa.setHorizontalSpacing(10); fa.setVerticalSpacing(6)
        fmt=S.Segmenty([('Auto','Auto'),('A4','A4'),('A3','A3')],self.format.currentText())
        fmt.zmieniono.connect(self.format.setCurrentText); self.format.currentTextChanged.connect(fmt.ustaw)
        fmt.setToolTip(tr('Auto dobiera A4 albo A3 do wielkości części i liczby rzutów.'))
        fa.addRow(tr('Format'),fmt)
        ori=S.Segmenty([('L','Poziomo'),('P','Pionowo')],'P' if self.pion.isChecked() else 'L')
        ori.zmieniono.connect(lambda v:self.pion.setChecked(v=='P')); self.pion.toggled.connect(lambda v:ori.ustaw('P' if v else 'L'))
        fa.addRow(tr('Orientacja'),ori)
        skala=S.Segmenty([('0','Zalecana'),('1','Wypełnij'),('2','Ręczna')],str(self.tryb_skali.currentIndex()))
        skala.zmieniono.connect(lambda v:self.tryb_skali.setCurrentIndex(int(v))); self.tryb_skali.currentIndexChanged.connect(lambda i:skala.ustaw(str(i)))
        skala.setToolTip(tr('Zalecana: podziałka z szeregu PN-EN ISO 5455. Wypełnij: największa mieszcząca się. Ręczna: wartość w procentach.'))
        self.procent_podst=Q.QSpinBox(); self.procent_podst.setRange(10,500); self.procent_podst.setSuffix(' %'); self.procent_podst.setValue(self.procent.value())
        self.procent_podst.valueChanged.connect(self.procent.setValue); self.procent.valueChanged.connect(self.procent_podst.setValue)
        w=Q.QWidget(); h=Q.QHBoxLayout(w); h.setContentsMargins(0,0,0,0); h.addWidget(skala,1); h.addWidget(self.procent_podst)
        self.procent_podst.setVisible(self.tryb_skali.currentIndex()==2)
        self.tryb_skali.currentIndexChanged.connect(lambda i:self.procent_podst.setVisible(i==2))
        fa.addRow(tr('Podziałka'),w)
        prz=S.Segmenty([('Brak','Bez przekroju'),('Pionowy','Pionowy'),('Poziomy','Poziomy')],self.przekroj.currentText())
        prz.zmieniono.connect(self.przekroj.setCurrentText); self.przekroj.currentTextChanged.connect(prz.ustaw)
        prz.setToolTip(tr('Przekrój osiowy A–A. W trybie automatycznym program sam dodaje przekroje, gdy model ma ukryte wnętrze.'))
        fa.addRow(tr('Przekrój'),prz)
        izo=S.przelacznik('Widok izometryczny',self.izometria.isChecked(),'Widok poglądowy od strony czoła części, bez wymiarów.')
        izo.toggled.connect(self.izometria.setChecked); self.izometria.toggled.connect(izo.setChecked)
        fa.addRow(izo)
        f.addRow(self.grupa_arkusza)
        # --- plansza epoki
        self.grupa_planszy=Q.QWidget(); fp=Q.QFormLayout(self.grupa_planszy); fp.setContentsMargins(0,0,0,0)
        fp.setFieldGrowthPolicy(Q.QFormLayout.AllNonFixedFieldsGrow); fp.setHorizontalSpacing(10); fp.setVerticalSpacing(6)
        self.pismo_planszy=S.Segmenty([('pioro','Pióro historyczne'),('druk','Druk klasyczny')],self.pref.GetString('PismoPlanszy','pioro'))
        self.pismo_planszy.setToolTip(tr('Pióro historyczne: litery rysowane piórem jak na oryginalnych arkuszach (domyślne). Druk klasyczny: kroje drukarskie Old Standard i Fondamento. „Fig.” Tesli zawsze kaligrafią.'))
        self.pismo_planszy.zmieniono.connect(lambda v:(self.pref.SetString('PismoPlanszy',v),self.probka_pisma(),self.zaplanuj_podglad()))
        fp.addRow(tr('Pismo'),self.pismo_planszy)
        self.probka=Q.QLabel(); self.probka.setAlignment(QtCore.Qt.AlignLeft|QtCore.Qt.AlignVCenter); self.probka.setMinimumHeight(34)
        self.probka.setToolTip(tr('Próbka wybranego pisma dla bieżącego stylu.'))
        fp.addRow('',self.probka)
        fak=S.Suwak(QtCore.Qt.Horizontal); fak.setRange(0,100); fak.setValue(self.faktura.value())
        fak.valueChanged.connect(self.faktura.setValue); self.faktura.valueChanged.connect(fak.setValue)
        fak.setToolTip(tr('0% — czysty biały papier. Więcej — postarzały papier i ślady druku.'))
        fp.addRow(tr('Papier'),fak)
        lustro=self.przelaczniki_planszy['Lustro']
        self.lustro_podst=S.przelacznik('Pismo lustrzane',lustro.isChecked(),'Leonardo: notatki od prawej do lewej, jak w kodeksach.')
        self.lustro_podst.toggled.connect(lustro.setChecked); lustro.toggled.connect(self.lustro_podst.setChecked)
        fp.addRow(self.lustro_podst)
        fpl=S.Segmenty([('arkusz','Jak arkusz'),('A4','A4'),('A3','A3'),('A2','A2')],self.format_planszy.wartosc() or 'arkusz')
        fpl.zmieniono.connect(lambda v:(self.format_planszy.ustaw(v),self.pref.SetString('FormatPlanszy',v),self.zaplanuj_podglad()))
        self.format_planszy.zmieniono.connect(fpl.ustaw)
        fp.addRow(tr('Format'),fpl)
        f.addRow(self.grupa_planszy)
        self.odswiez_podstawowe()

    def odswiez_podstawowe(self):
        plansza=self.styl in STYLE_PLANSZ
        self.grupa_arkusza.setVisible(not plansza)
        self.grupa_planszy.setVisible(plansza)
        self.lustro_podst.setVisible(self.styl=='leonardo')
        self.krok_podst.streszczenie.setText(tr('plansza' if plansza else 'arkusz wykonawczy'))
        self.probka_pisma()

    def probka_pisma(self):
        """Próbka pisma rysowana tym samym silnikiem co plansza."""
        if not hasattr(self,'probka') or self.styl not in STYLE_PLANSZ: return
        try:
            from rt_plansza_cad import liternictwo
            lit=liternictwo(); lit.tryb=self.pismo_planszy.wartosc() or 'pioro'
            styl='leonardo' if self.styl=='plakat' else self.styl
            tekst={'leonardo':'Pokrętło moletowane, Ø40','tesla':'Pokrętło moletowane. Nr 385 065.','edison':'Pokrętło moletowane. Nr 231 043.'}[styl]
            rola='notatka' if styl=='leonardo' else 'tytul'
            w=lit.napis(styl,rola,tekst,2,9,6.,'#2a2118')
            szer=max(40.,w.szerokosc_mm+4)
            svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{szer*4:.0f}" height="48" viewBox="0 0 {szer:.2f} 12">{w.svg}</svg>'
            self.obraz_svg(svg,self.probka,300,40)
        except Exception as e:
            self.probka.setText(tr('Próbka niedostępna: ')+str(e)[:80])

    def krok_rzuty(self):
        k=S.Krok('','Rzuty i przekroje',self.pref.GetBool('RozwinRzutyV10',False)); self.uklad.addWidget(k); self.krok3=k
        k.przelaczono.connect(lambda v:self.pref.SetBool('RozwinRzutyV10',v))
        f=k.formularz(); R=self.R
        self.orient=Q.QComboBox()
        for n in ['Aktualny widok','Zaznaczona płaszczyzna']+list(R.KIERUNKI): self.orient.addItem(tr(n),n)
        self.orient.setCurrentIndex(min(self.orient.count()-1,max(0,self.pref.GetInt('Orientacja',0))))
        self.orient.setToolTip(tr('Kierunek rzutu głównego. „Aktualny widok” bierze kierunek kamery 3D (przy kamerze skośnej — najbliższy bok). „Zaznaczona płaszczyzna” — patrzymy prostopadle na wskazaną ścianę.'))
        f.addRow(tr('Rzut główny'),self.orient)
        self.uklad_rzutow = Q.QComboBox()
        self.uklad_rzutow.addItem(tr('Dobór automatyczny'), 'auto')
        self.uklad_rzutow.addItem(tr('3 rzuty i maks. 1 przekrój'), 'trzy')
        self.uklad_rzutow.setCurrentIndex(int(self.pref.GetBool('TrzyRzuty', False)))
        self.uklad_rzutow.currentIndexChanged.connect(self.zmien_uklad_rzutow)
        self.uklad_rzutow.setToolTip(tr('Trzy rzuty w jednej podziałce, wyrównane według metody rzutowania. '
                                       'Podziałka automatyczna wypełnia arkusz. Przy 50% przekrój przechodzi przez rozpoznany główny kanał.'))
        f.addRow(tr('Układ rzutów'), self.uklad_rzutow)
        siatka=Q.QGridLayout(); siatka.setHorizontalSpacing(12)
        self.gora=S.przelacznik('Z góry',self.pref.GetBool('Gora',True),'Rzut z góry: pod głównym w pierwszym kącie, nad głównym w trzecim.')
        self.lewy=S.przelacznik('Z lewej',self.pref.GetBool('Lewy',True),'Rzut z lewej: po prawej w pierwszym kącie, po lewej w trzecim.')
        self.przeciwlegly=S.przelacznik('Od przeciwnej strony',self.pref.GetBool('Przeciwlegly',False),'Dodatkowy rzut czoła przeciwległego (np. tył detalu). Na arkuszu wykonawczym dodawany po utworzeniu, gdy jest miejsce; na planszy pomijany, jeśli jest identyczny z innym.')
        self.izometria=S.przelacznik('Izometria',self.pref.GetBool('Izometria',True),'Widok poglądowy. Na arkuszu bez wymiarów; na planszach epok — figura główna z pełnym światłocieniem.')
        self.ukryte=S.przelacznik('Linie niewidoczne',self.pref.GetBool('Ukryte',False),'Kreski niewidoczne we wszystkich rzutach. Wyłączone: automat dodaje je sam, gdy otwory nie mają przekroju. Plansze patentowe pomijają je, gdy arkusz ma przekrój.')
        self.gabaryty=S.przelacznik('Gabaryty',self.pref.GetBool('AutoWymiary',True),'Natywne wymiary szerokości, wysokości i głębokości całego modelu.')
        for i,w in enumerate((self.gora,self.lewy,self.przeciwlegly,self.izometria,self.ukryte,self.gabaryty)): siatka.addWidget(w,i//2,i%2)
        self.izometria.toggled.connect(lambda v:self.pref.SetBool('Izometria',v)); self.przeciwlegly.toggled.connect(lambda v:self.pref.SetBool('Przeciwlegly',v))
        f.addRow(siatka)
        self.przekroj=Q.QComboBox(); self.przekroj.addItems(['Brak','Pionowy','Poziomy']); self.przekroj.setCurrentIndex(min(2,max(0,self.pref.GetInt('Przekroj',0)))); self.przekroj.hide()
        seg=S.Segmenty([('Brak','Bez przekroju'),('Pionowy','Pionowy'),('Poziomy','Poziomy')],self.przekroj.currentText())
        seg.zmieniono.connect(lambda v:self.przekroj.setCurrentText(v)); self.przekroj.currentTextChanged.connect(seg.ustaw)
        seg.setToolTip(tr('Przekrój osiowy A–A przez zaznaczone położenie. Pole przekroju jest kreskowane tylko tam, gdzie jest materiał (bez zgadywania).'))
        f.addRow(tr('Przekrój'),seg)
        self.ciecie=Q.QSpinBox(); self.ciecie.setRange(1,99); self.ciecie.setValue(50); self.ciecie.setSuffix(' %'); self.ciecie.setToolTip(tr('Położenie płaszczyzny cięcia w procentach głębokości detalu.'))
        f.addRow(tr('Położenie cięcia'),self.ciecie)
        r=Q.QHBoxLayout()
        self.rzuty_miniatury=Q.QPushButton(tr('Wybierz z miniatur…')); self.rzuty_miniatury.clicked.connect(self.wybor_rzutow)
        self.rzuty_miniatury.setToolTip(tr('Sześć rzutów z miniaturami HLR do wyboru dla planszy epoki zaznaczonego arkusza (np. czoło przeciwległe).'))
        b=Q.QPushButton(tr('Dodaj rzuty do arkusza…')); b.clicked.connect(self.dodaj_rzuty)
        b.setToolTip(tr('Dodaje brakujące natywne rzuty do zaznaczonego arkusza. Istniejące rzuty i wymiary zostają; przy braku miejsca nic się nie zmienia.'))
        r.addWidget(self.rzuty_miniatury); r.addWidget(b); f.addRow(r)

    def zmien_uklad_rzutow(self, *_):
        trzy = self.trzy_rzuty()
        self.pref.SetBool('TrzyRzuty', trzy)
        if trzy and self.tryb_skali.currentIndex() == 0:
            self.tryb_skali.setCurrentIndex(1)
        self.odloz()

    def trzy_rzuty(self):
        return self.uklad_rzutow.currentData() == 'trzy'

    def krok_arkusz(self):
        k=S.Krok('','Arkusz wykonawczy',self.pref.GetBool('RozwinArkuszV10',False)); self.uklad.addWidget(k); self.krok4=k
        k.przelaczono.connect(lambda v:self.pref.SetBool('RozwinArkuszV10',v))
        f=k.formularz()
        self.format=Q.QComboBox(); self.format.addItems(['Auto','A4','A3']); self.format.setCurrentText(self.pref.GetString('Format','Auto')); self.format.hide()
        seg=S.Segmenty([('Auto','Auto'),('A4','A4'),('A3','A3')],self.format.currentText()); seg.zmieniono.connect(self.format.setCurrentText); self.format.currentTextChanged.connect(seg.ustaw)
        seg.setToolTip(tr('Auto porównuje A4 i A3 w wybranej orientacji. Nie obraca arkusza.'))
        self.wersja_pn=Q.QPushButton(tr('Utwórz osobny rysunek PN-EN'))
        self.wersja_pn.setToolTip(tr('Nowy arkusz do weryfikacji. Biały papier, metoda E, zalecana podziałka. Auto i A3 w poziomie. A4 również w pionie. Ustawienia robocze pozostaną bez zmian.'))
        self.wersja_pn.clicked.connect(lambda *_: self.analiza_modelu(tryb='auto',pn=True))
        self.kontrola_pn=Q.QPushButton(tr('Tabliczka i kontrola PN-EN…'))
        self.kontrola_pn.clicked.connect(self.sprawdz_pn)
        f.addRow(self.wersja_pn)
        f.addRow(self.kontrola_pn)
        f.addRow(tr('Format'),seg)
        self.pion=Q.QCheckBox(tr('Pionowo')); self.pion.setChecked(self.pref.GetBool('Pion',False)); self.pion.hide()
        orient=S.Segmenty([('L','Poziomo'),('P','Pionowo')],'P' if self.pion.isChecked() else 'L')
        orient.zmieniono.connect(lambda v:self.pion.setChecked(v=='P')); self.pion.toggled.connect(lambda v:orient.ustaw('P' if v else 'L'))
        f.addRow(tr('Orientacja'),orient)
        self.tryb_skali=Q.QComboBox(); self.tryb_skali.addItems([tr(n) for n in ['Auto — zalecane','Auto — wypełnienie','Ręczna']])
        self.tryb_skali.setToolTip(tr('Zalecane: podziałka z szeregu PN-EN ISO 5455 (lub szeregu profilu). Wypełnienie: dowolna podziałka wypełniająca arkusz. Ręczna: suwak poniżej.'))
        f.addRow(tr('Podziałka'),self.tryb_skali)
        self.suwak=S.Suwak(QtCore.Qt.Horizontal); self.suwak.setRange(10,500); self.suwak.setValue(100)
        self.procent=Q.QSpinBox(); self.procent.setRange(10,500); self.procent.setSuffix(' %'); self.procent.setValue(100)
        w=Q.QWidget(); h=Q.QHBoxLayout(w); h.setContentsMargins(0,0,0,0); h.addWidget(self.suwak,1); h.addWidget(self.procent); f.addRow('',w)
        zapisana=self.pref.GetString('SkalaV7','Auto')
        if zapisana=='Auto – wypełnij arkusz': self.tryb_skali.setCurrentIndex(1)
        elif zapisana!='Auto':
            try:
                wartosc=round(100*skala_z_opisu(zapisana))
                if 10<=wartosc<=500: self.tryb_skali.setCurrentIndex(2); self.procent.setValue(wartosc); self.suwak.setValue(wartosc)
            except ValueError: pass
        self.suwak.valueChanged.connect(self.procent.setValue); self.procent.valueChanged.connect(self.suwak.setValue)
        self.procent.valueChanged.connect(self.skala_reczna)
        self.tabliczka=Q.QComboBox()
        for kk,n in TABLICZKI.items(): self.tabliczka.addItem(tr(n),kk)
        self.tabliczka.setCurrentIndex(max(0,self.tabliczka.findData(self.pref.GetString('Tabliczka','standard'))))
        self.tabliczka.setToolTip(tr('Układ pól tabliczki. GOST i Szkoła lwowska mają własne tabliczki historyczne.'))
        f.addRow(tr('Tabliczka'),self.tabliczka)
        self.jezyk_tabliczki=Q.QComboBox()
        for kod,nazwa in (('pl','Polski'),('en','English')): self.jezyk_tabliczki.addItem(nazwa,kod)
        self.jezyk_tabliczki.setCurrentIndex(max(0,self.jezyk_tabliczki.findData(self.pref.GetString('JezykTabliczkiV1','pl'))))
        self.jezyk_tabliczki.setToolTip(tr('Język nagłówków nowej tabliczki ISO lub warsztatowej. Nie tłumaczy danych użytkownika. Osobny arkusz PN-EN pozostaje polski.'))
        f.addRow(tr('Język tabliczki'),self.jezyk_tabliczki)
        self.jezyk_tabliczki.currentIndexChanged.connect(self.zmien_jezyk_tabliczki)
        from rt_ramki import RAMKI
        self.ramka=Q.QComboBox()
        for kk,n in RAMKI.items(): self.ramka.addItem(tr(n),kk)
        self.ramka.setToolTip(tr('Wybór oprawy niezależny od ISO lub stylu warsztatowego. Nie zmienia wymiarów modelu ani skali.'))
        self.formularz_arkusza=f
        f.addRow(tr('Ramka'),self.ramka)
        self.miniatura_ramki=Q.QLabel(); self.miniatura_ramki.setAlignment(QtCore.Qt.AlignCenter); f.addRow(self.miniatura_ramki)
        self.ramka.currentIndexChanged.connect(self.odswiez_ramke)
        self.metoda=Q.QComboBox(); self.metoda.addItem(tr('Pierwszy kąt (E) — europejski'),'E'); self.metoda.addItem(tr('Trzeci kąt (A) — amerykański'),'A')
        self.metoda.setToolTip(tr('Pierwszy kąt: góra poniżej, lewy po prawej. Trzeci kąt: góra powyżej, lewy po lewej. Dotyczy nowego arkusza, nie zmienia istniejących referencji.'))
        self.metoda.setCurrentIndex(max(0,self.metoda.findData(self.pref.GetString('MetodaRzutowania','E')))); f.addRow(tr('Rzutowanie'),self.metoda)
        from rt_podklad import SIATKI
        self.barwy_siatki=self.pref.GetString('BarwySiatki1','')
        self.siatka=Q.QComboBox()
        for kk,n in SIATKI.items(): self.siatka.addItem(tr(n),kk)
        self.siatka.setCurrentIndex(max(0,self.siatka.findData(self.pref.GetString('SiatkaArkusza','brak'))))
        self.siatka.setToolTip(tr('Siatka w milimetrach arkusza, niezależna od podziałki. Widoczna w podglądzie panelu; opcjonalnie także na natywnym arkuszu i wydruku.'))
        self.papiery=Q.QWidget()
        rzad=Q.QHBoxLayout(self.papiery)
        rzad.setContentsMargins(0,0,0,0)
        for kod,opis in [('5','Kratka 5 mm'),('1','Milimetrowy'),('brak','Gładki')]:
            przycisk=Q.QPushButton(tr(opis))
            przycisk.clicked.connect(lambda _,typ=kod:self.papier_roboczy(typ))
            rzad.addWidget(przycisk)
        f.addRow(self.papiery)
        f.addRow(tr('Siatka'),self.siatka)
        self.przycisk_papieru=Q.QPushButton(tr('Papier i kolory siatki…'))
        def dobierz_papier(*_):
            from rt_papier_qt import edytuj_arkusz
            edytuj_arkusz(self)
        self.przycisk_papieru.clicked.connect(dobierz_papier)
        f.addRow(self.przycisk_papieru)
        self.siatka_druk=S.przelacznik('Siatka na arkuszu',self.pref.GetBool('SiatkaDruk',False),'Włącz, by umieścić siatkę w szablonie i wydruku. Wyłącz, by zachować ją tylko w podglądzie panelu.')
        f.addRow(self.siatka_druk)
        for sygnal in (self.metoda.currentIndexChanged,self.siatka.currentIndexChanged,self.siatka_druk.toggled): sygnal.connect(self.zmieniono_podklad)
        self.zmien_ramke_arkusza=Q.QPushButton(tr('Zastosuj ramkę i siatkę do arkusza'))
        self.zmien_ramke_arkusza.clicked.connect(self.zastosuj_ramke); f.addRow(self.zmien_ramke_arkusza)
        from rt_odbitka_epoki import PROFILY_KOLORU
        self.kolor_odbitki=Q.QComboBox()
        for kk,v in PROFILY_KOLORU.items(): self.kolor_odbitki.addItem(tr(v.nazwa),kk)
        self.kolor_odbitki.setCurrentIndex(max(0,self.kolor_odbitki.findData(self.pref.GetString('KolorOdbitki','kolor_bialy'))))
        self.kolor_odbitki.setToolTip(tr('Kolorowa kopia całego gotowego arkusza, wraz z wymiarami, tekstami i kreskowaniem. Oryginał pozostaje edytowalny i bez zmian.'))
        self.kolor_odbitki.currentIndexChanged.connect(lambda _:self.pref.SetString('KolorOdbitki',self.kolor_odbitki.currentData()))
        f.addRow(tr('Kolor odbitki'),self.kolor_odbitki)
        self.przycisk_odbitki=Q.QPushButton(tr('Podgląd i zapis odbitki…')); self.przycisk_odbitki.clicked.connect(self.kolorowa_odbitka); f.addRow(self.przycisk_odbitki)


    def krok_plansza(self):
        k=S.Krok('','Wygląd planszy',self.pref.GetBool('RozwinPlanszeV10',False)); self.uklad.addWidget(k); self.krok5=k
        k.przelaczono.connect(lambda v:self.pref.SetBool('RozwinPlanszeV10',v))
        f=k.formularz()
        self.faktura=S.Suwak(QtCore.Qt.Horizontal); self.faktura.setRange(0,100); self.faktura_liczba=Q.QSpinBox(); self.faktura_liczba.setRange(0,100); self.faktura_liczba.setSuffix(' %')
        w=Q.QWidget(); u=Q.QHBoxLayout(w); u.setContentsMargins(0,0,0,0); u.addWidget(self.faktura,1); u.addWidget(self.faktura_liczba)
        w.setToolTip(tr('0% — czysty biały papier (do druku). Więcej — postarzały papier, plamy i ślady zużycia druku. Geometria i tusz bez zmian.'))
        self.faktura.valueChanged.connect(self.faktura_liczba.setValue); self.faktura_liczba.valueChanged.connect(self.faktura.setValue)
        f.addRow(tr('Papier'),w)
        siatka=Q.QGridLayout(); siatka.setHorizontalSpacing(12)
        self.przelaczniki_planszy={}
        for i,(kk,n,d,opis) in enumerate((('Swiatlocien','Światłocień',True,'Linie cienia od strony padania światła i kreski formy na walcach, stożkach i płaszczyznach.'),
                                       ('Odnosniki','Odnośniki literowe',True,'Litery przy rzeczywistych cechach (otwór, czop, część zespołu) — ta sama litera we wszystkich figurach. Legenda w raporcie.'),
                                       ('Naglowek','Nagłówek patentowy',True,'(No Model.), nazwisko, tytuł, numer i data patentu — jak na arkuszach z lat 80. XIX w. Treść edytujesz w „Opisy i nazwiska”.'),
                                       ('Podpisy','Podpisy i świadkowie',True,'Tesla/Edison: świadkowie, wynalazca i pełnomocnik pisani ręcznie. Leonardo: podpis autora. Przykładowe nazwiska możesz zmienić.'),
                                       ('Lustro','Pismo lustrzane',True,'Leonardo: notatki, litery, podpis i napis od prawej do lewej, jak w kodeksach. Wyłącz, aby czytać je wprost.'),
                                       ('Konstrukcja','Linie konstrukcyjne',True,'Leonardo: osie, linie rzutujące i ślady cyrkla — pomocnicze, nie zmieniają geometrii.'))):
            p=S.przelacznik(n,self.pref.GetBool('Plansza'+kk,d),opis); p.toggled.connect(lambda v,kk=kk:self.pref.SetBool('Plansza'+kk,v))
            self.przelaczniki_planszy[kk]=p; siatka.addWidget(p,i//2,i%2)
        f.addRow(siatka)
        self.jezyk_planszy=S.Segmenty([('pl','Polski'),('en','Angielski (jak oryginał)')],self.pref.GetString('JezykPlanszy',jezyk_sesji()))
        self.jezyk_planszy.zmieniono.connect(lambda v:(self.pref.SetString('JezykPlanszy',v),self.odswiez_opisy(),self.zaplanuj_podglad()))
        self.jezyk_planszy.setToolTip(tr('Język etykiet aparatu patentowego: ŚWIADKOWIE / WITNESSES, Opatentowano / Patented. Tytuł i nazwiska są z pól poniżej.'))
        f.addRow(tr('Opisy'),self.jezyk_planszy)
        self.opisy_planszy=Q.QWidget(); f2=Q.QFormLayout(self.opisy_planszy); f2.setContentsMargins(0,0,0,0)
        self.pola_planszy={}
        for kk,n,opis in (('wynalazca','Wynalazca','Nazwisko w nagłówku (S. KORCZAK.) i podpis wynalazcy. Leonardo: podpis autora. Domyślnie z pola Autor lub przykładowe.'),
                          ('tytul','Tytuł','Tytuł w nagłówku. Domyślnie nazwa z tabliczki.'),
                          ('numer','Nr patentu','Przykładowy numer z epoki, stały dla nazwy modelu.'),
                          ('data','Data patentu','Przykładowa data z epoki (wtorek, gdy w USA wydawano patenty).'),
                          ('model','Model','(No Model.) / (Bez modelu.) w lewym górnym rogu.'),
                          ('arkusze','Arkusze','Np. „4 Sheets—Sheet 3.”; domyślnie z pola Arkusz, gdy arkuszy jest więcej niż jeden.'),
                          ('swiadek1','Świadek 1','Podpis pierwszego świadka.'),('swiadek2','Świadek 2','Podpis drugiego świadka.'),
                          ('pelnomocnik','Pełnomocnik','Kancelaria lub pełnomocnik pod „PRZEZ” / „BY”.'),
                          ('slogan','Napis własny','Opcjonalna stopka; domyślnie brak.'),
                          ('naglowek','Nazwisko w nagłówku','Niezależne od podpisu wynalazcy.'),
                          ('etykieta_nr','Etykieta numeru','Np. Nr lub No.'),
                          ('etykieta_data','Etykieta daty','Np. Opatentowano.'),
                          ('etykieta_swiadkowie','Etykieta świadków','Opis nad podpisami.'),
                          ('etykieta_wynalazca','Etykieta wynalazcy','Opis nad podpisem.'),
                          ('etykieta_przez','Etykieta przez','Opis pełnomocnika.'),
                          ('etykieta_pelnomocnik','Etykieta pełnomocnika','Opis przy podpisie.'),
                          ('notatki','Notatki Leonarda','Zastępuje opis modelu i wymiary na planszy.'),
                          ('legenda','Tekst legendy Leonarda','Zastępuje tekst legendy na planszy, nie zmienia geometrii.'),
                          ('data_leonarda','Data Leonarda','Zastępuje datę w notatkach.'),
                          *((f'fig{i}',tr('Podpis figury {i}').format(i=i),'Własny podpis danej figury po usunięciu powtórzeń.') for i in range(1,13))):
            ed=Q.QLineEdit(self.pref.GetString('PlanszaTekst_'+kk,'')); ed.setClearButtonEnabled(True)
            ed.setToolTip(tr(opis)+' '+tr('Puste pole — wartość domyślna (szara). Wpisz „-”, aby ukryć.'))
            ed.textEdited.connect(lambda v,kk=kk:self.pref.SetString('PlanszaTekst_'+kk,v))
            ed.editingFinished.connect(self.zaplanuj_podglad)
            self.pola_planszy[kk]=ed; f2.addRow(tr(n),ed)
        b=Q.QPushButton(tr('Przywróć domyślne')); b.setToolTip(tr('Czyści wszystkie pola opisów: plansza wraca do wartości domyślnych.'))
        b.clicked.connect(self.domyslne_opisy); f2.addRow('',b)
        self.opisy_planszy.hide()
        b=Q.QToolButton(); b.setText(tr('Wszystkie teksty planszy…')); b.setCheckable(True); b.setArrowType(QtCore.Qt.RightArrow); b.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        b.setToolTip(tr('Najważniejsze dane przed opracowaniem. Po utworzeniu planszy przycisk Edytuj teksty pozwala zmienić także etykiety, figury, notatki i odnośniki.'))
        b.toggled.connect(lambda v:(self.opisy_planszy.setVisible(v),b.setArrowType(QtCore.Qt.DownArrow if v else QtCore.Qt.RightArrow),self.odswiez_opisy()))
        self.przycisk_opisow=b
        self.formularz_danych.addRow(b); self.formularz_danych.addRow(self.opisy_planszy)
        b=Q.QPushButton(tr('Zastosuj opisy do planszy…')); b.setToolTip(tr('Odświeża istniejącą planszę bez ponownego tworzenia arkusza wykonawczego.'))
        b.clicked.connect(self.zastosuj_opisy_planszy); f.addRow(b); self.przycisk_zastosuj_opisy=b; b.hide()
        self.watki_planszy=Q.QComboBox()
        for n in (1,2,4): self.watki_planszy.addItem(tr(str(n)),n)
        self.watki_planszy.setCurrentIndex(max(0,self.watki_planszy.findData(self.pref.GetInt('WatkiPlanszy',2))))
        self.watki_planszy.currentIndexChanged.connect(lambda _:self.pref.SetInt('WatkiPlanszy',self.watki_planszy.currentData()))
        self.watki_planszy.setToolTip(tr('Liczba wątków obliczania widoczności. Geometria CAD i typografia pozostają w głównym wątku. Więcej nie zawsze oznacza szybciej.'))
        f.addRow(tr('Wątki widoczności'),self.watki_planszy)
        self.format_planszy=S.Segmenty([('arkusz','Jak arkusz'),('A4','A4'),('A3','A3'),('A2','A2')],self.pref.GetString('FormatPlanszy','arkusz'))
        self.format_planszy.zmieniono.connect(lambda v:(self.pref.SetString('FormatPlanszy',v),self.zaplanuj_podglad()))
        self.format_planszy.setToolTip(tr('Format planszy prezentacyjnej. Tesla i Edison — pionowo jak arkusz patentowy; Leonardo — poziomo.'))
        f.addRow(tr('Format planszy'),self.format_planszy)
        self.krok_plakatu(f)
        self.auto_podglad_epoki=S.przelacznik('Pokaż planszę po opracowaniu',self.pref.GetBool('AutoPodgladEpoki',True),'Po utworzeniu arkusza otwiera kartę planszy epoki. Zapis pliku tylko na żądanie.')
        self.auto_podglad_epoki.toggled.connect(lambda v:self.pref.SetBool('AutoPodgladEpoki',v)); f.addRow(self.auto_podglad_epoki)

    def krok_podglad(self):
        k=S.Krok('','Podgląd',self.pref.GetBool('RozwinPodglad',True)); self.uklad.addWidget(k); self.krok_pod=k
        k.przelaczono.connect(lambda v:(self.pref.SetBool('RozwinPodglad',v),v and self.zaplanuj_podglad()))
        self.podglad=S.Podglad(250); k.uklad.addWidget(self.podglad)
        self.podglad.setToolTip(tr('Podgląd z zaznaczonej bryły: plansza epoki albo arkusz z rzeczywistymi rzutami (bez wymiarów). Dwuklik — powiększenie.'))
        self.podglad.powieksz.connect(self.powieksz_podglad)
        r=Q.QHBoxLayout(); self.auto_podglad=S.przelacznik('Na bieżąco',self.pref.GetBool('PodgladNaBiezacoBeta3',False),'Odświeża podgląd po każdej zmianie ustawień (z opóźnieniem 0,7 s).')
        self.auto_podglad.toggled.connect(lambda v:(self.pref.SetBool('PodgladNaBiezacoBeta3',v), self.zaplanuj_podglad() if v else self.timer_podgladu.stop()))
        b=Q.QPushButton(tr('Odśwież')); b.clicked.connect(lambda:self.odswiez_podglad(True)); b2=Q.QPushButton(tr('Powiększ')); b2.clicked.connect(self.powieksz_podglad)
        r.addWidget(self.auto_podglad,1); r.addWidget(b); r.addWidget(b2); k.uklad.addLayout(r)
        r=Q.QHBoxLayout()
        b=Q.QPushButton(tr('Arkusz w oknie')); b.setToolTip(tr('Otwiera arkusz (zaznaczony albo ostatnio opracowany) w głównym polu pracy, cały w oknie.'))
        b.clicked.connect(lambda:self.okno_arkusza('dopasuj')); r.addWidget(b,1)
        b=Q.QPushButton(tr('Wielkość 1:1')); b.setToolTip(tr('Rzeczywista wielkość: 10 mm arkusza ≈ 10 mm na ekranie (według fizycznej rozdzielczości monitora).'))
        b.clicked.connect(lambda:self.okno_arkusza('rzeczywista_wielkosc')); r.addWidget(b,1)
        k.uklad.addLayout(r)
        self.info=S.opis(''); k.uklad.addWidget(self.info)
        self.podglad_ukladu=Q.QLabel(); self.podglad_ukladu.hide()  # zgodność ze starszym kodem

    def krok_zaawansowane(self):
        k=S.Krok('','Zaawansowane',self.pref.GetBool('RozwinZaawansowane',False)); self.uklad.addWidget(k); self.krok_z=k
        k.przelaczono.connect(lambda v:self.pref.SetBool('RozwinZaawansowane',v))
        u=k.uklad
        u.addWidget(S.etykieta_sekcji('Opracowanie dokumentacji wykonawczej'))
        u.addWidget(self.tryb_pracy); self.tryb_pracy.show()
        b=Q.QPushButton(tr('Utwórz nowy arkusz z aktualnych ustawień')); b.clicked.connect(self.nowy_arkusz_z_ustawien); u.addWidget(b)
        r=Q.QHBoxLayout()
        b=Q.QPushButton(tr('Analizuj model 3D…')); b.setToolTip(tr('Analiza B-Rep: walce, otwory, stopnie; propozycja rzutów i przekrojów do zatwierdzenia.')); b.clicked.connect(self.analiza_modelu); r.addWidget(b)
        b=Q.QPushButton(tr('Arkusz z wybranych rzutów…')); b.setToolTip(tr('Z istniejącego arkusza wybierz dokładny zestaw rzutów wykonawczych. Poprzedni arkusz i wymiary pozostają bez zmian.')); b.clicked.connect(self.rzuty_wykonawcze); r.addWidget(b)
        u.addLayout(r)
        u.addWidget(S.etykieta_sekcji('Skala i rozmieszczenie'))
        f=Q.QFormLayout(); u.addLayout(f)
        # Format Auto wybiera wyłącznie rozmiar, nie orientację papieru.
        self.pref.SetBool('AutoPapierV7',False)
        self.rezerwa=Q.QSpinBox(); self.rezerwa.setRange(14,40); self.rezerwa.setValue(self.pref.GetInt('RezerwaWymiarow',22)); self.rezerwa.setSuffix(' mm'); self.rezerwa.setToolTip(tr('Wolne pole wokół rzutów na wymiary. Uwzględniane przy doborze podziałki i formatu: większa rezerwa — więcej wymiarów mieści się bez kolizji.')); f.addRow(tr('Rezerwa'),self.rezerwa)
        self.odstep=Q.QSpinBox(); self.odstep.setRange(22,70); self.odstep.setValue(self.pref.GetInt('Odstep',22)); self.odstep.setSuffix(' mm'); self.odstep.setToolTip(tr('Najmniejszy odstęp między rzutami.')); f.addRow(tr('Odstęp'),self.odstep)
        self.na_zywo=S.przelacznik('Skaluj zaznaczony arkusz na żywo',False,'Po krótkiej przerwie w przesuwaniu suwaka podziałki. Każda udana zmiana jest odwracalna (Cofnij).'); f.addRow(self.na_zywo)
        self.na_zywo.toggled.connect(self.polacz_skale)
        self.timer_skali=QtCore.QTimer(self); self.timer_skali.setSingleShot(True); self.timer_skali.setInterval(450); self.timer_skali.timeout.connect(self.skala_na_zywo)
        self.procent.valueChanged.connect(self.zaplanuj_skale)
        siatka=Q.QGridLayout()
        for i,(t,fn,o) in enumerate((('Zastosuj do arkusza',lambda _=False:self.zastosuj(),'Format, podziałka i układ z kroków 3–4 dla zaznaczonego arkusza.'),
                                     ('Rozmieść — zachowaj skalę',lambda _=False:self.zastosuj(True),'Nowe rozmieszczenie bez zmiany skali, formatu i stylu.'),
                                     ('Skaluj złożony arkusz',self.skala_zlozona,'Grupa rzutów i przekroje według suwaka; szczegóły zachowują własne podziałki.'),
                                     ('Rozmieść przekroje i szczegóły',lambda _=False:self.polecenie('RT_RozmiescUzupelnienia'),'Automatyczne miejsca dla dodatkowych widoków.'))):
            b=Q.QPushButton(tr(t)); b.setToolTip(tr(o)); b.clicked.connect(fn); siatka.addWidget(b,i//2,i%2)
        u.addLayout(siatka)
        u.addWidget(S.etykieta_sekcji('Wygląd arkusza wykonawczego'))
        f=Q.QFormLayout(); f.setRowWrapPolicy(Q.QFormLayout.WrapLongRows); u.addLayout(f)
        self.papier=Q.QComboBox()
        for kk,n in [('epoka','Według epoki'),('bialy','Biały'),('krem','Kremowy'),('kalka','Kalka'),('niebieski','Niebieski')]: self.papier.addItem(tr(n),kk)
        f.addRow(tr('Papier'),self.papier)
        self.postarzenie=S.Suwak(QtCore.Qt.Horizontal); self.postarzenie.setRange(0,100)
        self.postarzenie_liczba=Q.QSpinBox(); self.postarzenie_liczba.setRange(0,100); self.postarzenie_liczba.setSuffix(' %')
        w2=Q.QWidget(); u2=Q.QHBoxLayout(w2); u2.setContentsMargins(0,0,0,0); u2.addWidget(self.postarzenie,1); u2.addWidget(self.postarzenie_liczba); f.addRow(tr('Odcień papieru'),w2); w2.setToolTip(tr('0% — biały, 100% — pełny odcień wybranego papieru.'))
        self.postarzenie.valueChanged.connect(self.postarzenie_liczba.setValue); self.postarzenie_liczba.valueChanged.connect(self.postarzenie.setValue)
        self.charakter=S.Suwak(QtCore.Qt.Horizontal); self.charakter.setRange(0,100)
        liczba=Q.QSpinBox(); liczba.setRange(0,100); liczba.setSuffix(' %')
        self.charakter.valueChanged.connect(liczba.setValue); liczba.valueChanged.connect(self.charakter.setValue)
        w4=Q.QWidget(); u4=Q.QHBoxLayout(w4); u4.setContentsMargins(0,0,0,0); u4.addWidget(self.charakter,1); u4.addWidget(liczba); f.addRow(tr('Oprawa epoki'),w4)
        w4.setToolTip(tr('0% — zwykła rama, 100% — pełna oprawa historyczna arkusza. Bez zmian geometrii.'))
        self.atrament=Q.QPushButton(); self.atrament.clicked.connect(self.wybierz_atrament); f.addRow(tr('Atrament'),self.atrament)
        self.pismo=Q.QFontComboBox(); f.addRow(tr('Pismo'),self.pismo)
        self.wysokosc=self.suwak_mm(f,'Pismo wymiarów',18,70,10,1)
        self.kontur=self.suwak_mm(f,'Kontur',10,140,100,2)
        self.grubosc_ukrytych=self.suwak_mm(f,'Linie ukryte',10,140,100,2)
        self.grubosc_wymiarow=self.suwak_mm(f,'Linie wymiarowe',10,140,100,2)
        self._edytory_stylizacji=tuple(f.itemAt(i,Q.QFormLayout.FieldRole).widget()
            for i in range(f.rowCount()) if f.itemAt(i,Q.QFormLayout.FieldRole) is not None
            and f.itemAt(i,Q.QFormLayout.FieldRole).widget() is not None)
        self.stylizuj=S.przelacznik('Stosuj wygląd do nowych rysunków',self.pref.GetBool('Stylizuj',False),'Własne grubości, pismo i papier w nowym arkuszu wykonawczym.'); f.addRow(self.stylizuj)
        siatka=Q.QGridLayout()
        for i,(t,fn) in enumerate((('Przywróć ustawienia epoki',lambda _=False:self.ustaw_wyglad(domyslny(self.styl))),('Czysty papier, czarny tusz',self.czysty_wyglad),
                                    ('Zapisz profil…',self.zapisz_profil),('Wczytaj profil…',self.wczytaj_profil),
                                    ('Odczytaj z arkusza',self.odczytaj_wyglad),('Zastosuj do arkusza',self.wyglad_arkusza))):
            b=Q.QPushButton(tr(t)); b.clicked.connect(fn); siatka.addWidget(b,i//2,i%2)
            if t=='Zastosuj do arkusza': self.przycisk_wyglad_arkusza=b
        u.addLayout(siatka)
        u.addWidget(S.etykieta_sekcji('Plansza i odbitki'))
        siatka=Q.QGridLayout()
        self.rzut_sciany=Q.QPushButton(tr('Rzut zaznaczonej ściany')); self.rzut_sciany.clicked.connect(self.plansza_sciany); self.rzut_sciany.setToolTip(tr('Wskaż płaską ścianę w 3D — jej rzut trafi na planszę epoki.'))
        self.odbitka_epoki=Q.QPushButton(tr('Odbitka epoki')); self.odbitka_epoki.clicked.connect(self.odbitka_historyczna); self.odbitka_epoki.setToolTip(tr('Style archiwalne: tusz na kalce, cyjanotypia lub diazotypia całego arkusza (obraz 300 DPI).'))
        b=Q.QPushButton(tr('Kopia prezentacyjna SVG…')); b.clicked.connect(self.prezentacja); b.setToolTip(tr('Oddzielna kopia arkusza z atramentem epoki. Arkusz i wymiary bez zmian.'))
        for i,w in enumerate((self.rzut_sciany,self.odbitka_epoki,b)): siatka.addWidget(w,i//2,i%2)
        u.addLayout(siatka)
        u.addWidget(S.etykieta_sekcji('Style archiwalne'))
        r=Q.QHBoxLayout(); self.archiwalne=Q.QComboBox()
        for kk,n in ARCHIWALNE: self.archiwalne.addItem(tr(n),kk)
        b=Q.QPushButton(tr('Użyj')); b.clicked.connect(lambda:self.wybierz_styl(self.archiwalne.currentData()))
        self.archiwalne.setToolTip(tr('Starsze profile zachowane dla zgodności z zapisanymi dokumentami; nie są dalej rozwijane.'))
        r.addWidget(self.archiwalne,1); r.addWidget(b); u.addLayout(r)
        u.addWidget(S.etykieta_sekcji('Wszystkie narzędzia'))
        self.szukaj=Q.QLineEdit(); self.szukaj.setPlaceholderText(tr('Szukaj polecenia…')); self.szukaj.setClearButtonEnabled(True); u.addWidget(self.szukaj)
        self.lista_polecen=Q.QListWidget(); self.lista_polecen.setMaximumHeight(170); u.addWidget(self.lista_polecen)
        self.lista_polecen.itemActivated.connect(lambda it:self.polecenie(it.data(QtCore.Qt.UserRole)))
        self.szukaj.textChanged.connect(self.filtruj_polecenia); self.filtruj_polecenia('')

    def menu_naglowka(self):
        m=Q.QMenu(self)
        dostepne=set(Gui.listCommands())
        for nazwa,polecenia in GRUPY:
            dost=[(i,n) for i,n in polecenia if i in dostepne]
            if not dost: continue
            sub=m.addMenu(tr(nazwa))
            for i,n in dost: sub.addAction(tr(n),lambda i=i:self.polecenie(i))
        m.addSeparator()
        from rt_jezyk import JEZYKI, KLUCZ, ustaw
        menu_jezyka=m.addMenu(tr('Język interfejsu / Interface language'))
        grupa_jezyka=QtGui.QActionGroup(menu_jezyka) if hasattr(QtGui,'QActionGroup') else Q.QActionGroup(menu_jezyka)
        for kod, etykieta in [('auto','Zgodnie z systemem / System language'), *JEZYKI.items()]:
            akcja=menu_jezyka.addAction(tr(etykieta)); akcja.setCheckable(True)
            grupa_jezyka.addAction(akcja); akcja.setChecked(kod==self.pref.GetString(KLUCZ,'auto'))
            def zmien_jezyk(_=False,kod=kod):
                try:
                    ustaw(self.pref,kod,App.saveParameter)
                    Q.QMessageBox.information(self,tr('TechDraw Studio'),tr('Zapisano język. Uruchom ponownie FreeCAD, aby odświeżyć cały interfejs.', None if kod=='auto' else kod))
                except Exception as blad:
                    Q.QMessageBox.warning(self,tr('TechDraw Studio'),tr(str(blad)))
            akcja.triggered.connect(zmien_jezyk)
        m.addAction(tr('Pomoc: kroki panelu'),self.pomoc)
        m.addAction(tr('O programie'),self.o_programie)
        self.naglowek.menu.setMenu(m)
        mm=Q.QMenu(self); grupa=QtGui.QActionGroup(self) if hasattr(QtGui,'QActionGroup') else Q.QActionGroup(self)
        biezacy=self.pref.GetString('MotywUI','system')
        for kk,n in S.MOTYWY:
            a=mm.addAction(tr(n)); a.setCheckable(True); a.setChecked(kk==biezacy); grupa.addAction(a)
            a.triggered.connect(lambda _=False,kk=kk:self.zastosuj_motyw(kk))
        mm.addSeparator(); a=mm.addAction(tr('Zwarty układ')); a.setCheckable(True); a.setChecked(self.pref.GetString('GestoscUI','standard')=='compact')
        a.toggled.connect(lambda v:(self.pref.SetString('GestoscUI','compact' if v else 'standard'),self.zastosuj_motyw(self.pref.GetString('MotywUI','system'))))
        self.naglowek.motyw.setMenu(mm)

    # ------------------------------------------------------------ zachowanie interfejsu
    def zastosuj_motyw(self,motyw):
        self.pref.SetString('MotywUI',motyw)
        self.korzen.setStyleSheet(S.arkusz_stylow(motyw,self.pref.GetString('GestoscUI','standard'),'tech'))
        self.naglowek.odswiez(motyw)

    def przelacz_podpowiedzi(self,v):
        self.podpowiedzi.wlaczone=v; self.pref.SetBool('Podpowiedzi',v)
        if not v: Q.QToolTip.hideText()
        self.status.ustaw('Dymki z opisem skutków ustawień: '+('włączone.' if v else 'wyłączone (przycisk ? w nagłówku).'))

    def dane_nowego_modelu(self,obs,dane):
        dane=dict(dane)
        dane['Nazwa']=nazwa_nowego_modelu(obs,dane.get('Nazwa'),self._pochodzenie_nazwy)
        return dane

    def odswiez_numer(self, *, wymus=False):
        from rt_numeracja import nastepny
        if not wymus and 'Numer' in self._zmiany_danych: return
        poprzedni=self._wczytywanie_danych
        self._wczytywanie_danych=True
        try: self.dane['Numer'].setText(nastepny(self.pref))
        finally: self._wczytywanie_danych=poprzedni
        self._zmiany_danych.discard('Numer')

    def dane_do_arkusza(self,obs=None):
        self.odswiez_numer()
        pola=pola_stylu(profil_wykonawczy(self.styl))
        dane={k:e.text().strip() for k,e in self.dane.items() if k in pola and (e.text().strip() or k!='Nazwa')}
        return self.dane_nowego_modelu(obs,dane) if obs else dane


    def o_programie(self):
        from rt_informacje import pokaz
        pokaz(self)

    def pomoc(self):
        Q.QMessageBox.information(self,tr('TechDraw Studio — kroki'),tr('1. Zaznacz bryłę w drzewie lub w 3D.\n2. Wybierz styl (miniatury pokazują rzeczywiste plansze).\n3. Ustaw rzuty i przekrój.\n4. Format, podziałka, tabliczka.\n5. Dla stylów epok — papier i dodatki planszy.\n\n„Opracuj rysunek” tworzy natywny arkusz TechDraw. Plansze Leonarda, Tesli i Edisona powstają obok, bez zmian w dokumentacji wykonawczej.\nZaznacz istniejący arkusz, aby zmienić skalę, tabliczkę albo pokazać planszę epoki.'))

    def miniatura_kafla(self,klucz):
        from pathlib import Path
        p=Path(__file__).with_name('zasoby_epoki')/'miniatury'/(klucz+'.png')
        if p.is_file() and klucz not in ('iso','warsztat'): return QtGui.QPixmap(str(p))
        try:
            img=S.svg_na_obraz(miniatura_stylu(domyslny(klucz)),240)
            return QtGui.QPixmap.fromImage(img)
        except Exception: return None

    def zaznacz_styl(self,k):
        self.siatka_stylow.ustaw(k)
        nazwa=PROFILE[k].nazwa if k in PROFILE else k
        self.krok2.streszczenie.setText(tr(nazwa))
        if hasattr(self,'krok5'): self.krok5.setVisible(k in STYLE_PLANSZ)
        if hasattr(self,'przelaczniki_planszy'):
            # Ukrywamy, nie wyszarzamy: przełącznik pisma lustrzanego ma być od razu widoczny przy Leonardzie.
            for kk in ('Lustro','Konstrukcja'): self.przelaczniki_planszy[kk].setVisible(k=='leonardo')
            self.przelaczniki_planszy['Konstrukcja'].setVisible(k in ('leonardo','plakat'))
            self.przelaczniki_planszy['Podpisy'].setVisible(k!='plakat')
            self.przelaczniki_planszy['Naglowek'].setVisible(k in ('tesla','edison'))
            for w in self.opcje_plakatu: w.setVisible(k=='plakat')
            self.jezyk_planszy.setEnabled(k in ('tesla','edison'))
            self.odswiez_opisy()
        opis=OPISY.get(k,(PROFILE[k].epoka if k in PROFILE else '','Styl archiwalny zachowany dla zgodności.'))[1]
        opis=tr(opis)
        if k in STYLE_PLANSZ: opis+=' '+tr('Plansza jest wynikiem głównym; arkusz wykonawczy dostępny osobno.')
        self.opis_stylu.setText(opis)
        historyczny=k in STYLE_PLANSZ
        if historyczny:
            self.tryb_pracy.ustaw('auto')
            self.krok3.otworz(False); self.krok4.otworz(False)
        self.tryb_pracy.setVisible(not historyczny)
        self.szczegolowe_arkusze.setVisible(not historyczny)
        self.pomocniczy_arkusz.setVisible(historyczny)
        self.wersja_pn.setVisible(k=='iso')
        self.kontrola_pn.setVisible(k=='iso')
        self.papiery.setVisible(k in ('iso','warsztat'))
        for pole in (self.jezyk_tabliczki,self.ramka,self.miniatura_ramki,self.zmien_ramke_arkusza,self.metoda,self.siatka,self.przycisk_papieru,self.siatka_druk,self.kolor_odbitki,self.przycisk_odbitki):
            pole.setVisible(k in ("iso","warsztat"))
            et=self.formularz_arkusza.labelForField(pole)
            if et is not None: et.setVisible(k in ("iso","warsztat"))
        for kk in POLA_DODATKOWE:
            w=self.wiersze_danych[kk]; w.setVisible(k=='gost'); et=self.formularz_dodatkowy.labelForField(w)
            if et is not None: et.setVisible(k=='gost')
        self.przycisk_tabliczki.setVisible(not historyczny)
        self.przycisk_wiecej_pol.setText(tr('Dane dodatkowe arkusza' if historyczny else 'Więcej pól tabliczki'))
        self.przycisk_opisow.setVisible(historyczny)
        self.opisy_planszy.setVisible(historyczny and self.przycisk_opisow.isChecked())
        for k_pole,nazwa in (('Autor','Autor' if historyczny else POLA['Autor']),('Material','Materiał (arkusz)' if k in ('tesla','edison') else POLA['Material']),('Numer','Numer / nr patentu' if k in ('tesla','edison') else POLA['Numer'])):
            l=self.formularz_podstawowy.labelForField(self.wiersze_danych[k_pole]) or self.formularz_danych.labelForField(self.wiersze_danych[k_pole])
            if l is not None: l.setText(tr(nazwa))
        self.auto_podglad_epoki.setVisible(not historyczny)
        self.przycisk_zastosuj_opisy.hide()
        self.krok_danych.przycisk.setText(tr('Dane planszy' if historyczny else 'Dane tabliczki'))
        self.plansza_epoki.setVisible(k in PLANSZE_HISTORYCZNE and not historyczny)
        if hasattr(self,'grupa_arkusza'): self.odswiez_podstawowe()
        self.opis_przycisku()

    def opis_przycisku(self,*_):
        """Na przycisku widać, co zrobi kliknięcie — tryb ręczny nie daje wymiarów ani przekrojów."""
        if self.styl in STYLE_PLANSZ:
            self.glowny.setText(tr({'leonardo':'Generuj planszę Leonarda','tesla':'Generuj planszę Tesli','edison':'Generuj planszę Edisona','plakat':'Generuj plakat'}[self.styl]))
            self.glowny.setToolTip(tr('Tworzy jedną planszę bezpośrednio z modelu. Nie uruchamia automatycznego wymiarowania. Arkusz wykonawczy można utworzyć osobnym przyciskiem.'))
            return
        tryb=self.tryb_pracy.wartosc() or 'auto'
        self.glowny.setText(tr({'auto':'Opracuj rysunek','polauto':'Opracuj rysunek (z potwierdzeniem)','reczny':'Utwórz arkusz (bez wymiarów)'}[tryb]))
        self.glowny.setToolTip(tr({'auto':'Rzuty, przekroje i wymiary automatycznie, potem raport braków. Arkusz otworzy się w oknie roboczym.',
                                'polauto':'Jak automatycznie, ale zatwierdzasz proponowane wymiary.',
                                'reczny':'Tylko arkusz z rzutami i gabarytami. Wymiary i przekroje — tryb Automatycznie.'}[tryb]))

    def tryb_pracy_opis(self):
        return {'auto':'automatycznie','polauto':'z potwierdzeniem','reczny':'ręcznie'}.get(self.tryb_pracy.wartosc(),'')

    def zaznaczenie_zmienione(self):
        if self.zajety: return
        try:
            zaz=Gui.Selection.getSelection()
            strony=[o for o in zaz if o.TypeId=='TechDraw::DrawPage']
            if not strony and App.ActiveDocument is not None:
                nazwa=self.wskazany_arkusz(zaz,App.ActiveDocument)
                if nazwa: strony=[App.ActiveDocument.getObject(nazwa)]
            if strony:
                self.opis_modelu.setText(tr('Arkusz: ')+strony[0].Label+tr(' — użyj głównego przycisku, aby wygenerować planszę.' if self.styl in STYLE_PLANSZ else ' — opracuj w wybranym stylu albo edytuj istniejącą tabliczkę.'))
                self.krok1.streszczenie.setText(strony[0].Label)
            else:
                if self.styl in STYLE_PLANSZ and not zaz:
                    page=self.ostatni_w_biezacym_dokumencie()
                    if page is not None:
                        self.opis_modelu.setText(tr('Ostatni model planszy: ')+page.Label+tr('. Zmiana tekstów nie wymaga zaznaczania bryły.'))
                        self.krok1.streszczenie.setText(page.Label); return
                obs=(self.modele_planszy() if zaz else []) if self.styl in STYLE_PLANSZ else (self.zrodla_wykonawcze() if App.ActiveDocument is not None else [])
                if obs:
                    self.teksty_dla_modelu(obs)
                    t=', '.join(o.Label for o in obs[:3])+(' …' if len(obs)>3 else '')
                    self.opis_modelu.setText(tr((tr('Model: {nazwa} ({ile} części). Gotowy do generowania planszy.').format(nazwa=t,ile=len(obs))) if self.styl in STYLE_PLANSZ else (tr('Zespół: ' if len(obs)>1 else 'Bryła: ')+t+tr('. „Opracuj rysunek” utworzy arkusz ')+tr(self.tryb_pracy_opis())+'.')))
                    self.krok1.streszczenie.setText(nazwa_modelu(obs))
                    self.dane['Nazwa'].setPlaceholderText(nazwa_modelu(obs))
                    # Odczytany tytuł arkusza nie jest ręczną nazwą nowego modelu.
                    if self._pochodzenie_nazwy is not None and (self._pochodzenie_nazwy[0]!='reczna' or self._pochodzenie_nazwy[1] not in (None,obs[0].Document.Name)):
                        self._wczytywanie_danych=True
                        try: self.dane['Nazwa'].clear(); self._zmiany_danych.discard('Nazwa'); self._pochodzenie_nazwy=None
                        finally: self._wczytywanie_danych=False
                else:
                    self.opis_modelu.setText(tr('Bez zaznaczenia: widoczny model lub zespół zostanie wybrany automatycznie.' if self.styl in STYLE_PLANSZ else 'Wybierz model lub zespół w drzewie, albo użyj ostatniego źródła.'))
                    self.krok1.streszczenie.setText(tr('brak zaznaczenia'))
            self.zaplanuj_podglad()
        except Exception as e:
            self.opis_modelu.setText(tr('Zaznaczenie: ')+str(e))

    POLA_MODELU=('tytul','notatki','legenda','data_leonarda',*(f'fig{i}' for i in range(1,13)))

    def teksty_dla_modelu(self,obs):
        """Tytuł, podpisy figur i notatki planszy należą do jednego modelu.
        Po wybraniu innego modelu wracają do wartości domyślnych (nazwa modelu),
        aby np. „Ramię koparki” nie trafiło na planszę pokrętła."""
        if not hasattr(self,'pola_planszy'): return
        klucz=obs[0].Document.Name+'|'+'|'.join(sorted(o.Name for o in obs))
        if self.pref.GetString('PlanszaModelTekstow','')==klucz: return
        self.pref.SetString('PlanszaModelTekstow',klucz)
        for kk in self.POLA_MODELU:
            if kk in self.pola_planszy and self.pola_planszy[kk].text():
                self.pola_planszy[kk].clear(); self.pref.SetString('PlanszaTekst_'+kk,'')
        self._litery_plansz.clear()

    def zaplanuj_podglad(self,*_):
        if getattr(self,'krok_pod',None) is None or not self.krok_pod.przycisk.isChecked(): return
        if not self.auto_podglad.isChecked() or self.zajety: return
        self.timer_podgladu.start()

    def krok_plakatu(self,f):
        """Opcje widoczne tylko dla stylu „Plakat techniczny”."""
        self.paleta_plakatu=S.Segmenty([('sepia','Sepia'),('blueprint','Atrament niebieski'),('grafit','Grafit')],self.pref.GetString('PaletaPlakatu','sepia'))
        self.paleta_plakatu.setToolTip(tr('Paleta papieru, a w trybie Pióro także tuszu. Przy kolorowym modelu rzuty i napisy pozostają monochromatyczne.'))
        self.paleta_plakatu.zmieniono.connect(lambda v:(self.pref.SetString('PaletaPlakatu',v),self.zaplanuj_podglad()))
        self.uklad_plakatu=S.Segmenty([('P','Pionowy'),('L','Poziomy')],self.pref.GetString('UkladPlakatu','L'))
        self.uklad_plakatu.setToolTip(tr('Orientacja papieru. Rozmieszczenie figur wybierasz osobno w polu Kompozycja.'))
        self.uklad_plakatu.zmieniono.connect(lambda v:(self.pref.SetString('UkladPlakatu',v),self.zaplanuj_podglad()))
        self.wymiary_plakatu=S.przelacznik('Wymiary gabarytowe przy rzutach',self.pref.GetBool('WymiaryPlakatu',True),
                                           'Długość, szerokość i wysokość z rzeczywistych granic rzutów, w mm modelu.')
        self.wymiary_plakatu.toggled.connect(lambda v:(self.pref.SetBool('WymiaryPlakatu',v),self.zaplanuj_podglad()))
        self.kolor_plakatu=Q.QComboBox()
        for klucz,nazwa in (('pioro','Pióro — klasyczny'),('jednolity','Kolorowy model — jeden kolor'),('czesci','Kolorowy model — osobne części'),('akwarela','Ilustracja akwarelowa'),('przekroj','Kolorowy przekrój przestrzenny'),('rozstrzelony','Widok rozstrzelony — części'),('minimal','Plakat minimalistyczny')): self.kolor_plakatu.addItem(tr(nazwa),klucz)
        self.kolor_plakatu.setCurrentIndex(max(0,self.kolor_plakatu.findData(self.pref.GetString('KolorPlakatu','jednolity'))))
        self.kolor_plakatu.setToolTip(tr('Koloruje rzeczywiste powierzchnie modelu. Przekrój: położenie ustaw w Rzutach i przekrojach (domyślnie połowa). Rozstrzelony: rozsuwa kopie brył, nie symuluje montażu. Minimalistyczny: duży model i krótki opis. Nie zmienia modelu 3D.'))
        self.kolor_plakatu.currentIndexChanged.connect(lambda _:(self.pref.SetString('KolorPlakatu',self.kolor_plakatu.currentData()),self.zaplanuj_podglad()))
        self.kompozycja_plakatu=Q.QComboBox()
        for klucz,nazwa in (('auto','Automatyczna'),('klasyczna','Klasyczna — model i rzuty'),('centralna','Centralna — rzuty po bokach')): self.kompozycja_plakatu.addItem(tr(nazwa),klucz)
        self.kompozycja_plakatu.setCurrentIndex(max(0,self.kompozycja_plakatu.findData(self.pref.GetString('KompozycjaPlakatu','auto'))))
        self.kompozycja_plakatu.setToolTip(tr('Automat: przy kolorowym plakacie poziomym model pośrodku, rzuty po bokach. Jeśli brak miejsca, układ klasyczny.'))
        self.kompozycja_plakatu.currentIndexChanged.connect(lambda _:(self.pref.SetString('KompozycjaPlakatu',self.kompozycja_plakatu.currentData()),self.zaplanuj_podglad()))
        from rt_styl_plakatu import ustawienia
        self.stylizacja=ustawienia(self.pref.GetString('StylizacjaPlakatu1','{}'))
        self.opcje_plakatu=[]
        for nazwa,w in (('Wygląd modelu',self.kolor_plakatu),('Kompozycja',self.kompozycja_plakatu),('Paleta plakatu',self.paleta_plakatu),('Układ plakatu',self.uklad_plakatu)):
            f.addRow(tr(nazwa),w); self.opcje_plakatu += [w, f.labelForField(w)]
        def otworz_edytor(*_):
            from rt_edytor_plakatu import edytuj
            edytuj(self)
        edytor=Q.QPushButton(tr('Kolory, papier, oprawa i tekst…'))
        edytor.clicked.connect(otworz_edytor)
        f.addRow(edytor)
        self.opcje_plakatu.append(edytor)
        f.addRow(self.wymiary_plakatu); self.opcje_plakatu.append(self.wymiary_plakatu)

    def domyslne_opisy(self,*_):
        for kk,ed in self.pola_planszy.items(): ed.clear(); self.pref.SetString('PlanszaTekst_'+kk,'')
        self.zaplanuj_podglad()

    def odswiez_opisy(self,*_):
        """Szary tekst w pustym polu pokazuje to, co trafi na planszę; pola spoza stylu ukryte."""
        if not hasattr(self,'pola_planszy') or self.styl not in STYLE_PLANSZ: return
        from rt_plansza_epoki import teksty_epoki
        dane={kk:e.text().strip() for kk,e in self.dane.items() if e.text().strip()}
        if App.ActiveDocument is not None and (not dane.get('Nazwa') or self._pochodzenie_nazwy is not None and self._pochodzenie_nazwy[0]=='automatyczna'):
            dane['Nazwa']=nazwa_dokumentu(App.ActiveDocument)
        dom=teksty_epoki(self.styl,dane,{'wynalazca': self.pola_planszy['wynalazca'].text()},self.jezyk_planszy.wartosc() or 'pl')
        uklad=self.opisy_planszy.layout()
        for kk,ed in self.pola_planszy.items():
            leonardo=('wynalazca','slogan','notatki','legenda','data_leonarda')
            ed.setPlaceholderText(dom[kk] or ('Automatycznie z modelu' if kk in leonardo[2:] else '—'))
            plakat=('wynalazca','tytul','slogan','notatki')
            widoczne=(kk in leonardo if self.styl=='leonardo' else kk in plakat if self.styl=='plakat' else kk not in ('notatki','legenda','data_leonarda'))
            ed.setVisible(widoczne)
            etykieta=uklad.labelForField(ed)
            if etykieta is not None: etykieta.setVisible(widoczne)

    def opcje_planszy(self,strona=None):
        from rt_plansza_epoki import Opcje
        p=self.przelaczniki_planszy; fmt=self.format_planszy.wartosc() or 'arkusz'
        if fmt=='arkusz' and self.styl=='plakat': fmt='A3'  # plakat nie dziedziczy formatu arkusza wykonawczego
        if fmt=='arkusz':
            fmt='A4'
            if strona is not None:
                try:
                    from rt_szablony import rozpoznaj_szablon
                    fmt=rozpoznaj_szablon(strona.Template.Template)[0]
                except Exception: pass
            elif self.format.currentText() in ('A4','A3'): fmt=self.format.currentText()
        pion=self.uklad_plakatu.wartosc()!='L' if self.styl=='plakat' else self.styl!='leonardo'
        return Opcje(format=fmt,pion=pion,faktura=self.faktura.value(),ukryte=self.ukryte.isChecked(),
                     stylizacja=dict(self.stylizacja) if self.styl=="plakat" else {},
                     paleta=self.paleta_plakatu.wartosc() or 'sepia',wymiary=self.wymiary_plakatu.isChecked(),
                     kolor_modelu=self.kolor_plakatu.currentData() or 'pioro',kompozycja_plakatu=self.kompozycja_plakatu.currentData() or 'auto',
                     odnosniki=p['Odnosniki'].isChecked(),swiatlocien=p['Swiatlocien'].isChecked(),lustro=p['Lustro'].isChecked(),
                     konstrukcja=p['Konstrukcja'].isChecked(),naglowek=p['Naglowek'].isChecked(),podpisy=p['Podpisy'].isChecked(),
                     jezyk=self.jezyk_planszy.wartosc() or 'pl',watki=self.watki_planszy.currentData(),teksty={kk:e.text() for kk,e in self.pola_planszy.items()},
                     litery=self._litery_plansz.get((strona.Document.Name,strona.Name,self.styl),'') if strona is not None else '',
                     pismo=(self.pismo_planszy.wartosc() if hasattr(self,'pismo_planszy') else None) or 'pioro')

    def odswiez_podglad(self,wymus=False):
        if self.zajety or (not wymus and (not self.isVisible() or not self.auto_podglad.isChecked())): return
        self.wykonaj('Podgląd', self._odswiez_podglad)

    def _odswiez_podglad(self):
        try:
            zaz=Gui.Selection.getSelection()
            if not zaz or any(o.TypeId=='TechDraw::DrawPage' for o in zaz):
                self._podglad_obraz=None; self.podglad.ustaw_tekst('Zaznacz bryłę, aby zobaczyć podgląd.'); return 'Nie utworzono podglądu: zaznacz bryłę.'
            obs=self.modele_planszy() if self.styl in STYLE_PLANSZ else self.R.modele()
            if not obs: self._podglad_obraz=None; self.podglad.ustaw_tekst('Zaznaczenie nie zawiera bryły.'); return 'Nie utworzono podglądu: brak bryły.'
            n,x=self.R.orientacja(self.orient.currentData())
            n=tuple(n); x=tuple(x)
            QtGui.QGuiApplication.setOverrideCursor(QtCore.Qt.BusyCursor)
            try:
                if self.styl in STYLE_PLANSZ:
                    from rt_plansza_cad import podglad_epoki
                    dane={k:e.text().strip() for k,e in self.dane.items() if e.text().strip()}
                    dane=self.dane_nowego_modelu(obs,dane); dane.setdefault('Arkusz','1/1')
                    ust=dict(gora=self.gora.isChecked(),lewy=self.lewy.isChecked(),przeciwlegly=self.przeciwlegly.isChecked(),
                             izometria=self.izometria.isChecked(),przekroj=self.przekroj.currentText(),ciecie=self.ciecie.value(),ukryte=self.ukryte.isChecked())
                    from dataclasses import replace
                    wynik=podglad_epoki(obs,n,x,self.styl,ust,dane,replace(self.opcje_planszy(),podglad=True),self.postep)
                    self._podglad_obraz=S.svg_na_obraz(wynik.svg,1400)
                    self.info.setText(f'Plansza: {wynik.figury} figur, odnośniki: '+(', '.join(f'{a} — {b}' for a,b in wynik.legenda) or 'brak')+'.')
                else:
                    from rt_plansza_cad import podglad_arkusza
                    p=self.parametry(); self.obwiednia,_=self.R.rozmiary(obs,App.Vector(*n),App.Vector(*x)); plan=planuj(self.obwiednia,p)
                    svg=podglad_arkusza(obs,n,x,p,plan,self.wyglad_wykonawczy(),dict(ukryte=self.ukryte.isChecked(),ciecie=self.ciecie.value()))
                    self._podglad_obraz=S.svg_na_obraz(svg,1400)
                    self.info.setText(plan['format']+(' pionowo' if p['pion'] else ' poziomo')+', podziałka '+opis_skali(plan['skala'])+'. Rzeczywiste rzuty, bez wymiarów — wymiary powstaną przy opracowaniu.')
            finally:
                QtGui.QGuiApplication.restoreOverrideCursor()
            self.podglad.ustaw_obraz(self._podglad_obraz)
        except Exception as e:
            self._podglad_obraz=None
            self.podglad.ustaw_tekst('Podgląd niedostępny: '+str(e))
            App.Console.PrintLog(raport_bledu('Podgląd',e,App.Version()))
            raise

    def powieksz_podglad(self,*_):
        if self._podglad_obraz is None: self.odswiez_podglad(True)
        if self._podglad_obraz is not None: S.OknoPodgladu(self,self._podglad_obraz,tr('Podgląd — ')+tr(PROFILE[self.styl].nazwa if self.styl in PROFILE else self.styl)).exec_()

    def filtruj_polecenia(self,tekst):
        from rt_precision_ui import klucz
        self.lista_polecen.clear(); dostepne=set(Gui.listCommands()); t=klucz(tekst or '')
        for nazwa,polecenia in GRUPY:
            for i,n in polecenia:
                if i in dostepne and (not t or t in klucz(n) or t in klucz(nazwa) or t in klucz(tr(n)) or t in klucz(tr(nazwa))):
                    it=Q.QListWidgetItem(tr(n)+'  ·  '+tr(nazwa)); it.setData(QtCore.Qt.UserRole,i); self.lista_polecen.addItem(it)

    def edytuj_tabliczke(self,*_):
        def akcja():
            from rt_tabliczka import edytuj
            page=self.arkusz_do_okna()
            if not edytuj(page,self): return 'Bez zmian w tabliczce.'
            from rt_plansza_cad import dane_arkusza
            self._wczytywanie_danych=True
            try:
                for k,v in dane_arkusza(page).items():
                    if k in self.dane and k!='Numer': self.dane[k].setText('' if v=='—' else v)
                self._zmiany_danych.clear(); self._pochodzenie_nazwy=('odczytana',page.Document.Name)
            finally: self._wczytywanie_danych=False
            self.odswiez_numer(wymus=True)
            for k in self.dane: self.zapamietaj_pole(k)
            return 'Tabliczka zaktualizowana bez tworzenia nowego arkusza.'
        self.wykonaj('Tabliczka',akcja)

    def dodaj_rzuty(self,*_):
        def akcja():
            from rt_wybor_rzutow import dialog
            from rt_rzuty_wykonawcze import dodaj_do_arkusza
            strona=self.arkusz_do_planszy()
            if strona is None: return 'Anulowano.'
            ok,wybor=dialog(self,strona,wykonawczy=True,uzupelnienie=True)
            if not ok or wybor is None: return 'Anulowano.'
            nowe=dodaj_do_arkusza(strona,wybor[0],ukryte=self.ukryte.isChecked())
            return f'Dodano {len(nowe)} rzutów. Wymiary uzupełnij poleceniem Plan wymiarów.' if nowe else 'Wszystkie wybrane rzuty już są na arkuszu.'
        self.wykonaj('Dodaj rzuty',akcja)

    def zapisz_arkusz(self, *_, tylko_png=False):
        try:
            from pathlib import Path
            from rt_eksport_arkusza_cad import FORMATY, eksportuj
            page = self.arkusz_do_okna()
            filtry = {tr(opis) + f' (*.{format})': format for format, opis in FORMATY.items()}
            if tylko_png:
                filtry = {opis: fmt for opis, fmt in filtry.items() if fmt == 'png'}
            nazwa, filtr = Q.QFileDialog.getSaveFileName(
                self, tr('Zapisz PNG') if tylko_png else tr('Zapisz arkusz jako'),
                page.Name + '.png' if tylko_png else page.Name, ';;'.join(filtry))
            if not nazwa:
                return
            cel = Path(nazwa)
            format = filtry.get(filtr, 'png')
            if tylko_png and cel.suffix.lower() != '.png':
                cel = cel.with_name(cel.name + '.png')
            elif not cel.suffix:
                cel = cel.with_suffix('.' + format)
            eksportuj(page, cel)
            self.status.ustaw(f'Zapisano arkusz: {cel.name}', 'ok')
        except Exception as e:
            self.status.ustaw('Eksport arkusza: '+str(e), 'blad')

    def arkusz_do_okna(self):
        zaz=[o for o in Gui.Selection.getSelection() if o.TypeId=='TechDraw::DrawPage']
        if len(zaz)==1: return zaz[0]
        ostatni=self.ostatni_w_biezacym_dokumencie()
        if ostatni is not None: return ostatni
        doc=App.ActiveDocument; strony=[p for p in (doc.Objects if doc else ()) if p.TypeId=='TechDraw::DrawPage']
        if not strony: raise ValueError('Najpierw opracuj rysunek albo zaznacz arkusz.')
        return strony[-1]

    def okno_arkusza(self,rodzaj):
        import rt_okno_arkusza
        try: self.status.ustaw(getattr(rt_okno_arkusza,rodzaj)(self.arkusz_do_okna()),'ok')
        except Exception as e: self.status.ustaw('Widok arkusza: '+str(e),'blad')

    def pokaz_wynik(self,strony):
        """Arkusz wykonawczy od razu w polu pracy; plansze epok aktywują własną kartę."""
        if not strony: return
        self.ostatni_arkusz=strony[0]
        if self.styl in PLANSZE_HISTORYCZNE or self.styl in STYLE_PLANSZ: return
        import rt_okno_arkusza
        rt_okno_arkusza.po_opracowaniu(strony[0])

    def dodaj_przeciwlegly(self,strony,plan=None):
        """Rzut czoła przeciwległego na nowym arkuszu (gdy zaznaczono w kroku 3)."""
        if not self.przeciwlegly.isChecked() or not strony: return ''
        try:
            from rt_rzuty_wykonawcze import dodaj_do_arkusza
            from rt_rzuty_epoki import przygotuj_projekcje
            _,zwykle=przygotuj_projekcje(strony[0])
            from rt_naciecia import przeciwlegly
            k=przeciwlegly(zwykle[0].Direction,plan)
            nowe=dodaj_do_arkusza(strony[0],(k,),ukryte=self.ukryte.isChecked())
            return ' Dodano rzut od przeciwnej strony.' if nowe else ''
        except Exception as e:
            return ' Rzut od przeciwnej strony pominięty: '+str(e)

    def odswiez(self):
        """Opis stylu i stan przycisków. Podgląd rysuje osobny licznik (odswiez_podglad)."""
        if self.zajety: return
        try:
            w=self.wyglad()
            for edytor in (*self._edytory_stylizacji,self.stylizuj,self.przycisk_wyglad_arkusza):
                edytor.setEnabled(w.styl not in (*STYLE_PLANSZ,'1989'))
            from rt_odbitka_epoki import PROFILY
            self.plansza_epoki.setEnabled(w.styl in PLANSZE_HISTORYCZNE or w.styl in STYLE_PLANSZ)
            self.rzut_sciany.setEnabled(w.styl in PLANSZE_HISTORYCZNE or w.styl in STYLE_PLANSZ)
            self.rzuty_miniatury.setEnabled(w.styl in PLANSZE_HISTORYCZNE or w.styl in STYLE_PLANSZ)
            self.odbitka_epoki.setEnabled(w.styl in PROFILY)
            k=kontrast(w)
            if k<4.5 and w.styl not in STYLE_PLANSZ:
                self.status.ustaw(f'Uwaga: niski kontrast atramentu i papieru ({k:.1f}:1).','ostrzezenie')
        except Exception as e:
            self.opis_stylu.setText('Błąd stylu: '+str(e))
        try:
            p=self.parametry(); plan=planuj(self.obwiednia,p)
            page=self.ostatni_w_biezacym_dokumencie()
            if page is not None and self.styl not in STYLE_PLANSZ:
                from rt_szablony import rozpoznaj_szablon
                fmt,_,ori,_=rozpoznaj_szablon(page.Template.Template)
                self.krok4.streszczenie.setText('Arkusz: '+fmt+', '+opis_skali(float(page.Scale)))
            else: self.krok4.streszczenie.setText('Plan: '+plan['format']+', '+opis_skali(plan['skala']))
        except Exception as e:
            self.krok4.streszczenie.setText(tr('—'))
        przekroj=self.przekroj.currentText()
        czesci=['główny']+[n for n,c in (('góra',self.gora),('lewy',self.lewy),('przeciwległy',self.przeciwlegly),('izometria',self.izometria)) if c.isChecked()]
        if przekroj!='Brak': czesci.append('przekrój')
        self.krok3.streszczenie.setText(', '.join(map(tr, czesci)))

    def showEvent(self, zdarzenie):
        super().showEvent(zdarzenie)
        # Zamknięty dok pozostaje w pamięci. Przywracamy obserwatora raz,
        # również gdy użytkownik otworzył dok z menu Widok programu FreeCAD.
        if self._obserwator is None:
            try:
                obserwator = ObserwatorZaznaczenia(self)
                Gui.Selection.addObserver(obserwator)
                self._obserwator = obserwator
            except Exception as blad:
                App.Console.PrintWarning('Panel bez obserwatora zaznaczenia. '+str(blad)+'\n')
        self.zaznaczenie_zmienione()

    def closeEvent(self,zdarzenie):
        self.odlacz(); super().closeEvent(zdarzenie)

    def odlacz(self):
        try:
            if self._obserwator is not None: Gui.Selection.removeObserver(self._obserwator)
        except Exception: pass
        self._obserwator=None

    def reset_obwiedni(self,*_):
        self.obwiednia=(60,30,20); self.opis_obwiedni='Przykład 60 × 30 × 20 mm'
        self.odloz()

    def pobierz_obwiednie(self,*_):
        def akcja():
            obs=self.R.modele()
            if not obs: raise ValueError('Zaznacz bryłę lub obiekty modelu.')
            n,x=self.R.orientacja(self.orient.currentData()); self.obwiednia,_=self.R.rozmiary(obs,n,x)
            self.opis_obwiedni='Zmierzona obwiednia: '+ ' × '.join(f'{v:.2f}' for v in self.obwiednia)+' mm (odśwież po zmianie modelu)'
            self.odswiez()
        self.wykonaj('Pobranie gabarytów',akcja)

    def suwak_mm(self,f,nazwa,minimum,maksimum,dzielnik,cyfry):
        suwak=S.Suwak(QtCore.Qt.Horizontal); suwak.setRange(minimum,maksimum)
        pole=Q.QDoubleSpinBox(); pole.setDecimals(cyfry); pole.setRange(minimum/dzielnik,maksimum/dzielnik); pole.setSingleStep(1/dzielnik); pole.setSuffix(' mm')
        suwak.valueChanged.connect(lambda v:pole.setValue(v/dzielnik)); pole.valueChanged.connect(lambda v:suwak.setValue(round(v*dzielnik)))
        w=Q.QWidget(); u=Q.QHBoxLayout(w); u.setContentsMargins(0,0,0,0); u.addWidget(suwak,1); u.addWidget(pole); f.addRow(tr(nazwa),w)
        return pole

    def papier_roboczy(self,typ):
        import json
        from rt_podklad import BARWY,ZESTAWY,ustawienia_papieru
        if typ!='brak':
            zestaw='Zeszyt niebieski' if typ=='5' else 'Milimetrowy pomarańczowy'
            dane=ustawienia_papieru(dict(zip(BARWY,ZESTAWY[zestaw]),typ=typ))
            self.barwy_siatki=json.dumps(dane,separators=(',',':'))
            self.pref.SetString('BarwySiatki1',self.barwy_siatki)
        self.siatka.setCurrentIndex(self.siatka.findData(typ))
        self.siatka_druk.setChecked(typ!='brak')
        self.zmieniono_podklad()

    def sprawdz_pn(self,*_):
        from rt_tabliczka import edytuj
        from rt_pn import czy_pn,raport
        try:
            page=self.arkusz_do_okna()
            if not czy_pn(page):
                raise ValueError('Wskaż stronę utworzoną przyciskiem „Utwórz osobny rysunek PN-EN”.')
            edytuj(page,self)
            Q.QMessageBox.information(self,tr('Kontrola arkusza'),tr(raport(page)))
        except Exception as blad:
            Q.QMessageBox.warning(self,tr('Kontrola arkusza'),tr(str(blad)))

    def zmien_jezyk_tabliczki(self,*_):
        self.pref.SetString('JezykTabliczkiV1',self.jezyk_tabliczki.currentData() or 'pl')
        if hasattr(self,'timer'):
            self.pokaz_ramke(); self.odloz(); self.zaplanuj_podglad()

    def zmieniono_podklad(self,*_):
        if not hasattr(self,'timer'): return
        self.pref.SetString('MetodaRzutowania',self.metoda.currentData() or 'E')
        self.pref.SetString('SiatkaArkusza',self.siatka.currentData() or 'brak')
        self.pref.SetBool('SiatkaDruk',self.siatka_druk.isChecked())
        self.pokaz_ramke(); self.zaplanuj_podglad()

    def zastosuj_ramke(self,*_):
        def akcja():
            from rt_wyglad_cad import zastosuj_ramke
            page=self.arkusz_do_okna()
            zastosuj_ramke(page,self.ramka.currentData() or 'auto',barwy_siatki=self.barwy_siatki,siatka=self.siatka.currentData() or 'brak',siatka_druk=self.siatka_druk.isChecked())
            return 'Zmieniono ramkę i siatkę bez zmiany rzutów i wymiarów.'
        self.wykonaj('Ramka arkusza',akcja)

    def odswiez_ramke(self,*_):
        if not hasattr(self,'timer'): return
        self.pref.SetString('Ramka_'+self.styl,self.ramka.currentData() or 'auto')
        self.pokaz_ramke(); self.zaplanuj_podglad()

    def pokaz_ramke(self):
        if self.styl not in ('iso','warsztat'): return
        from rt_wyglad import szablon_wlasny
        from dataclasses import replace
        w=replace(domyslny(self.styl),ramka=self.ramka.currentData() or 'auto',metoda=self.metoda.currentData() or 'E',barwy_siatki=self.barwy_siatki,siatka=self.siatka.currentData() or 'brak',jezyk_tabliczki=self.jezyk_tabliczki.currentData() or 'pl')
        tekst=szablon_wlasny('A4',False,'standard',w,podglad=True)
        self.obraz_svg(tekst,self.miniatura_ramki,250,176)

    def ustaw_wyglad(self,w):
        self.papier.setCurrentIndex(self.papier.findData(w.papier)); self.postarzenie.setValue(w.postarzenie); self.faktura.setValue(w.faktura); self.charakter.setValue(w.charakter)
        rodzina={'serif':'Times New Roman','sans-serif':'Arial'}.get(w.pismo,w.pismo)
        self.pismo.setCurrentFont(QtGui.QFont(rodzina)); self.kolor_atramentu=w.atrament; self.atrament.setText(w.atrament)
        self.wysokosc.setValue(w.wysokosc); self.kontur.setValue(w.kontur); self.grubosc_ukrytych.setValue(w.ukryte); self.grubosc_wymiarow.setValue(w.wymiar)
        blokada=self.ramka.blockSignals(True)
        try: self.ramka.setCurrentIndex(max(0,self.ramka.findData(w.ramka)))
        finally: self.ramka.blockSignals(blokada)
        if w.styl in ('iso','warsztat'):
            self.barwy_siatki=w.barwy_siatki
            for pole,wartosc in ((self.metoda,w.metoda),(self.siatka,w.siatka)):
                blokada=pole.blockSignals(True)
                try: pole.setCurrentIndex(max(0,pole.findData(wartosc)))
                finally: pole.blockSignals(blokada)
            blokada=self.siatka_druk.blockSignals(True)
            try: self.siatka_druk.setChecked(w.siatka_druk)
            finally: self.siatka_druk.blockSignals(blokada)
        self.pokaz_ramke()
        if hasattr(self,'timer'): self.odloz()

    def wyglad(self):
        return Wyglad(self.styl,self.postarzenie.value(),self.kolor_atramentu,self.pismo.currentFont().family(),self.wysokosc.value(),self.kontur.value(),self.grubosc_ukrytych.value(),self.grubosc_wymiarow.value(),self.papier.currentData(),self.faktura.value(),self.charakter.value(),self.ramka.currentData() or "auto", self.metoda.currentData() or 'E' if self.styl in ('iso','warsztat') else 'E', self.siatka.currentData() or 'brak' if self.styl in ('iso','warsztat') else 'brak', self.siatka_druk.isChecked() and self.styl in ('iso','warsztat'),self.barwy_siatki if self.styl in ('iso','warsztat') else '',jezyk_tabliczki=self.jezyk_tabliczki.currentData() or 'pl' if self.styl in ('iso','warsztat') else 'pl')

    def czysty_wyglad(self,*_):
        from dataclasses import replace
        self.ustaw_wyglad(replace(self.wyglad(),papier='bialy',postarzenie=0,faktura=0,charakter=0,atrament='#000000'))

    def zapisz_profil(self,*_):
        from pathlib import Path
        def akcja():
            plik,_=Q.QFileDialog.getSaveFileName(self,tr('Zapisz profil'),'profil_rysunku.json','Profil JSON (*.json)')
            if plik:
                p=Path(plik)
                if p.suffix.lower()!='.json': raise ValueError('Wybierz nazwę z rozszerzeniem .json.')
                p.write_text(self.wyglad().zapis(),encoding='utf-8')
        self.wykonaj('Zapis profilu',akcja)

    def wczytaj_profil(self,*_):
        from pathlib import Path
        def akcja():
            plik,_=Q.QFileDialog.getOpenFileName(self,tr('Wczytaj profil'),'','Profil JSON (*.json)')
            if not plik: return
            p=Path(plik)
            if p.stat().st_size>16384: raise ValueError('Za duży plik profilu.')
            w=Wyglad.odczytaj(p.read_text(encoding='utf-8'))
            self.styl=w.styl
            self.zaznacz_styl(w.styl)
            if w.styl in ('iso','warsztat'): self.jezyk_tabliczki.setCurrentIndex(self.jezyk_tabliczki.findData(w.jezyk_tabliczki))
            self.ustaw_wyglad(w)
        self.wykonaj('Odczyt profilu',akcja)

    def wybierz_atrament(self,*_):
        kolor=Q.QColorDialog.getColor(QtGui.QColor(self.kolor_atramentu),self,'Kolor atramentu')
        if kolor.isValid(): self.kolor_atramentu=kolor.name(); self.atrament.setText(kolor.name()); self.odloz()

    def wybierz_styl(self,k):
        if self.zajety: return
        self.styl=k
        from dataclasses import replace
        from rt_ramki import RAMKI
        ramka=self.pref.GetString("Ramka_"+k,"auto")
        w=replace(domyslny(k),ramka=ramka if ramka in RAMKI else 'auto')
        if k in ('iso','warsztat'): w=replace(w,metoda=self.metoda.currentData() or 'E',barwy_siatki=self.barwy_siatki,siatka=self.siatka.currentData() or 'brak',siatka_druk=self.siatka_druk.isChecked())
        self.ustaw_wyglad(w); self.zaznacz_styl(k); self.odloz(); self.zaplanuj_podglad()
        if self.zajety: return
        self.pref.SetString('Styl',k)
        self.status.ustaw(tr('Wybrano styl: ')+tr(PROFILE[k].nazwa)+tr('. Kliknij główny przycisk, aby opracować nowy wynik.'))
        self.zaznaczenie_zmienione()
        from rt_odbitka_epoki import PROFILY
        if k not in PLANSZE_HISTORYCZNE and k not in PROFILY:
            self._karta_epoki=None
            # Zachowaj ostatnią planszę aż do udanego opracowania nowego arkusza.
            return
        if k in STYLE_PLANSZ: return  # jeden przycisk generuje gotową planszę
        if not self.auto_podglad_epoki.isChecked() or not self.auto_podglad.isChecked(): return
        doc=App.ActiveDocument
        if doc is None: return
        zaz=Gui.Selection.getSelection()
        # Zaznaczenie bryły oznacza nowy rysunek, nie stary arkusz.
        strony=[p for p in zaz if p.TypeId=='TechDraw::DrawPage' and p.Document.Name==doc.Name]
        if not strony:
            wszystkie=[p for p in doc.Objects if p.TypeId=='TechDraw::DrawPage']
            if not zaz: strony=wszystkie
            else:
                from rt_wskaznik import widoki_strony
                from rt_surface import zrodlo_reliefu
                nazwy={zrodlo_reliefu(o).Name for o in zaz if o.Document.Name==doc.Name}
                strony=[p for p in wszystkie if any(o.Name in nazwy for v in widoki_strony(p) for o in getattr(v,'Source',()))]
        if len(strony)==1:
            self.wykonaj('Plansza epoki',lambda:self.podglad_po_opracowaniu(strony[0]))

    def wybrany_arkusz(self):
        zaz=Gui.Selection.getSelection()
        if len(zaz)!=1 or zaz[0].TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz jeden arkusz w drzewie.')
        if App.ActiveDocument is None or zaz[0].Document.Name!=App.ActiveDocument.Name: raise ValueError('Arkusz nie należy do aktywnego dokumentu.')
        return zaz[0]

    def odczytaj_wyglad(self,*_):
        def akcja():
            from rt_szablony import rozpoznaj_szablon
            page=self.wybrany_arkusz(); profil=rozpoznaj_szablon(page.Template.Template)[1]
            w=Wyglad.odczytaj(page.RTWyglad) if getattr(page,'RTWyglad','') else domyslny(profil)
            if w.styl!=profil: w=domyslny(profil)
            self.styl=profil
            self.zaznacz_styl(profil)
            self.ustaw_wyglad(w)
        self.wykonaj('Odczyt wyglądu',akcja)

    def wyglad_arkusza(self,*_):
        def akcja():
            w=self.wyglad(); liczba,pominiete=zastosuj_wyglad(self.wybrany_arkusz(),w)
            self.pref.SetString('WygladJSON',w.zapis()); self.pref.SetString('Styl',self.styl)
            return f'Zmieniono {liczba} właściwości wyglądu. Pominięte: '+(', '.join(pominiete) if pominiete else 'brak')
        self.wykonaj('Wygląd arkusza',akcja)

    def polacz_skale(self,wlacz):
        self.timer_skali.stop(); self.cel_skali=None
        if not wlacz: return
        try:
            from rt_arkusz import dane_arkusza
            page=self.wybrany_arkusz(); g,s,rozmiary,lewy,gora,przekroj,nazwa=dane_arkusza(page)
            wartosc=round(float(g.Scale)*100)
            if not 10<=wartosc<=500: raise ValueError('Bieżąca skala jest poza zakresem suwaka 10–500%.')
            self.wczytywanie=True
            try:
                self.procent.setValue(wartosc); self.tryb_skali.setCurrentIndex(2)
                self.format.setCurrentText(nazwa[0]); self.pion.setChecked(nazwa[2]=='P'); self.lewy.setChecked(lewy); self.gora.setChecked(gora); self.przekroj.setCurrentIndex(0 if not przekroj else self.przekroj.findText(przekroj))
                self.styl=nazwa[1]; self.tabliczka.setCurrentIndex(self.tabliczka.findData(nazwa[3])); self.obwiednia=rozmiary; self.opis_obwiedni='Arkusz: '+page.Label
                self.zaznacz_styl(self.styl)
                self.ustaw_wyglad(Wyglad.odczytaj(page.RTWyglad) if getattr(page,'RTWyglad','') else domyslny(self.styl))
            finally: self.wczytywanie=False
            self.cel_skali=(page.Document.Name,page.Name); self.status.setText('Skala na żywo: '+page.Label); self.odloz()
        except Exception as e:
            self.na_zywo.setChecked(False); self.status.setText('Skala na żywo: '+str(e))

    def zaplanuj_skale(self,*_):
        if self.cel_skali and not self.wczytywanie and not self.zajety: self.timer_skali.start()

    def skala_na_zywo(self):
        if not self.cel_skali or self.zajety or not self.isVisible(): return
        def akcja():
            from rt_arkusz import dane_arkusza,zastosuj
            page=self.wybrany_arkusz()
            if (page.Document.Name,page.Name)!=self.cel_skali: raise ValueError('Zmieniono zaznaczenie — wyłącz i ponownie włącz skalę na żywo.')
            dane=dane_arkusza(page); g,s,rozmiary,lewy,gora,przekroj,nazwa=dane
            skala=self.procent.value()/100
            if abs(float(g.Scale)-skala)<1e-8: return 'Skala bez zmian.'
            p=self.parametry(); p.update(skala=skala,format_arkusza=nazwa[0],styl=nazwa[1],pion=nazwa[2]=='P',tabliczka=nazwa[3],wypelnij=False,lewy=lewy,gora=gora,przekroj=przekroj)
            plan=planuj(rozmiary,p); zastosuj(page,dane,plan,przenies_reczne=False)
            return 'Rzeczywista skala '+opis_skali(skala)+'; można cofnąć.'
        self.wykonaj('Skala na żywo',akcja)

    def hideEvent(self,zdarzenie):
        if hasattr(self,'na_zywo'): self.na_zywo.setChecked(False)
        super().hideEvent(zdarzenie)

    def skala_reczna(self,*_):
        if not self.wczytywanie: self.tryb_skali.setCurrentIndex(2)

    def odloz(self,*_):
        if not self.timer.isActive(): self.timer.start()

    def ustawienia_kreatora(self):
        from rt_kreator import Ustawienia, ORIENTACJE, PRZEKROJE
        return Ustawienia(orientacja=list(ORIENTACJE)[self.orient.currentIndex()],
                          format=self.format.currentText(),pion=self.pion.isChecked(),styl=profil_wykonawczy(self.styl),
                          tabliczka=self.tabliczka.currentData(),tryb_skali=('zalecana','wypelnienie','reczna')[self.tryb_skali.currentIndex()],
                          skala_procent=self.procent.value(),rezerwa_mm=self.rezerwa.value(),odstep_mm=self.odstep.value(),
                          lewy=self.lewy.isChecked(),gora=self.gora.isChecked(),przekroj=list(PRZEKROJE)[self.przekroj.currentIndex()],
                          ciecie_procent=self.ciecie.value(),ukryte=self.ukryte.isChecked(),gabaryty=self.gabaryty.isChecked(),auto_papier=False)

    def wyglad_wykonawczy(self):
        if self.stylizuj.isChecked() and profil_wykonawczy(self.styl)==self.styl: return self.wyglad()
        # Profile historyczne arkusza mają własną hierarchię kresek i pismo — zawsze.
        if self.styl in ('iso','warsztat'):
            from dataclasses import replace
            return replace(domyslny(self.styl),ramka=self.ramka.currentData() or 'auto',metoda=self.metoda.currentData() or 'E',barwy_siatki=self.barwy_siatki,siatka=self.siatka.currentData() or 'brak',siatka_druk=self.siatka_druk.isChecked(),jezyk_tabliczki=self.jezyk_tabliczki.currentData() or 'pl')
        if self.styl in ('gost','lwow1931'): return domyslny(self.styl)
        return None

    def parametry(self):
        return self.ustawienia_kreatora().parametry()

    def obraz_svg(self,tekst,etykieta,szer,wys):
        r=QtSvg.QSvgRenderer(QtCore.QByteArray(tekst.encode('utf-8')))
        if not r.isValid(): raise ValueError('Nieprawidłowy SVG podglądu.')
        pix=QtGui.QPixmap(szer,wys); pix.fill(QtCore.Qt.white)
        painter=QtGui.QPainter(pix)
        try:
            roz=r.defaultSize(); wsp=min(szer/max(1,roz.width()),wys/max(1,roz.height())); a,b=roz.width()*wsp,roz.height()*wsp
            r.render(painter,QtCore.QRectF((szer-a)/2,(wys-b)/2,a,b))
        finally: painter.end()
        etykieta.setPixmap(pix)

    def typografia_historyczna(self):
        if not hasattr(self,'_typografia_historyczna'):
            from rt_typografia_planszy import TypografiaPlanszy
            from rt_pioro_epoki import TypografiaDoswiadczalna
            self._typografia_historyczna=TypografiaDoswiadczalna(TypografiaPlanszy(), druk_autorski=False)
        return self._typografia_historyczna

    def zapamietaj(self,p):
        for k,v in [('Tabliczka',p['tabliczka']),('Styl',self.styl),('Format',p['format_arkusza']),('SkalaV7',opis_skali(p['skala']) if p['skala'] else ('Auto – wypełnij arkusz' if p['wypelnij'] else 'Auto'))]: self.pref.SetString(k,v)
        for k,v in [('Pion',p['pion']),('Lewy',p['lewy']),('Gora',p['gora']),('Ukryte',p['ukryte']),('AutoWymiary',p['auto_wymiary'])]: self.pref.SetBool(k,v)
        for k,v in [('Orientacja',self.orient.currentIndex()),('Przekroj',self.przekroj.currentIndex()),('RezerwaWymiarow',p['rezerwa']),('Odstep',p['odstep_min'])]: self.pref.SetInt(k,v)

    def postep(self, opis, n=0, razem=0):
        # Procent dotyczy bieżącej mierzalnej fazy, nie fikcyjnego czasu całej operacji.
        if not self.zajety: return
        self._etap=opis
        self.opis_postepu.setText(f'{tr("PRACUJE")} • {tr(opis)} • {monotonic()-self._poczatek:.1f} s')
        # W natywnych motywach Qt tekst wewnątrz paska bywa niewidoczny.
        # Liczymy ukończone elementy bieżącej fazy, bez szacowania czasu.
        if razem:
            n = max(0, min(n, razem))
            stan = f'{n}/{razem}  ·  {100*n//razem}%'
        else:
            stan = tr('Obliczanie…')
        self.pasek_postepu.setRange(0, razem)
        if razem:
            self.pasek_postepu.setValue(n)
        self.procent_postepu.setText(stan)
        self.pasek_postepu.setAccessibleName(tr(opis) + ' ' + stan)
        self.wiersz_postepu.repaint()
        self.opis_postepu.repaint()
        okno=getattr(self,'_anulowanie_planszy',None)
        if okno is not None:
            okno.setLabelText(tr(opis)+'  '+stan+'\n'+tr('Można przerwać między etapami obliczeń.'))
            okno.setRange(0, razem)
            if razem and not okno.wasCanceled():
                okno.setValue(n)
            QtCore.QCoreApplication.processEvents()
            if okno.wasCanceled(): raise InterruptedError('Przerwano na granicy etapu.')
        else:
            QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)

    def wykonaj(self,operacja,fn):
        if self.zajety: return
        from rt_numeracja import nastepny
        numer_przed=nastepny(self.pref)
        self.zajety=True; self._poczatek=monotonic(); self._stan_operacji='trwa'
        self.opis_postepu.show(); self.wiersz_postepu.show()
        self.timer_podgladu.stop(); self.timer_skali.stop()
        self.obszar_ustawien.setEnabled(False); self.pasek.setEnabled(False); self.naglowek.setEnabled(False)
        poprzednia_karta=getattr(self,'_karta_epoki',None)
        self._karta_epoki=None; nakladka=None
        self._diag=[]; self._etap='przygotowanie'; self.szczegoly_diag.hide()
        self._anulowanie_planszy=None
        try:
            if self.styl in STYLE_PLANSZ:
                d=Q.QProgressDialog(tr('Przygotowanie planszy…'),tr('Przerwij'),0,0,self)
                d.setWindowTitle(tr('Generowanie planszy')); d.setWindowModality(QtCore.Qt.ApplicationModal)
                d.setAutoClose(False); d.setAutoReset(False); d.setMinimumDuration(0)
                self._anulowanie_planszy=d; d.show()
            self.postep(tr(operacja)+tr(' — przygotowanie'))
            from rt_odbitka_epoki import PROFILY
            if operacja in ('Analiza modelu','Utworzenie arkusza','Plansza epoki','Plansza historyczna','Odbitka epoki') and (self.styl in PROFILY or self.styl in PLANSZE_HISTORYCZNE):
                from rt_widok_historyczny import Rysowanie
                try: nakladka=Rysowanie(self.styl,None if self.styl in ('edison','1989') else self.typografia_historyczna())
                except Exception as e: App.Console.PrintWarning('Ekran opracowania: '+str(e)+'\n')
            wynik=fn()
            opis=wynik if isinstance(wynik,str) else 'Zakończono. Sprawdź rysunek.'
            if 'anulowano' in opis.lower() or 'przerwano' in opis.lower(): self._stan_operacji='przerwano'
            elif 'błąd podglądu' in opis.lower() or 'nieukończone' in opis.lower() or 'nie utworzono' in opis.lower(): self._stan_operacji='uwagi'
            elif self._stan_operacji=='trwa': self._stan_operacji='gotowe'
            self.status.ustaw(opis if self.styl in STYLE_PLANSZ and opis.startswith('Plansza gotowa') else tr(operacja)+' — '+opis,'ok' if self._stan_operacji=='gotowe' else 'ostrzezenie')
        except InterruptedError:
            self._stan_operacji='przerwano'; self._karta_epoki=poprzednia_karta
            self.status.ustaw('Przerwano. Poprzedni wynik zachowano.','ostrzezenie')
        except Exception as e:
            self._stan_operacji='blad'; przyczyna=self.zapisz_diagnoze(operacja,e)
            self.status.ustaw(przyczyna+'\nSzczegóły zawierają etap, stos wywołań i dane środowiska.'+(' Poprzednia plansza pozostaje.' if poprzednia_karta is not None else ''), 'blad')
        finally:
            if nastepny(self.pref)!=numer_przed:
                self.odswiez_numer(wymus=True)
            d=self._anulowanie_planszy; self._anulowanie_planszy=None
            if d is not None: d.close(); d.deleteLater()
            if nakladka is not None: nakladka.hide(); nakladka.deleteLater()
            self.pasek_postepu.setRange(0,1); self.pasek_postepu.setValue(int(self._stan_operacji in ('gotowe','uwagi')))
            opis_stanu={'gotowe':'Zakończono','blad':tr('Nie wykonano: ')+tr(self._etap),'przerwano':'Przerwano','uwagi':'Zakończono z uwagami'}.get(self._stan_operacji,'Nie ukończono')
            self.pasek_postepu.setFormat(tr(opis_stanu))
            self.opis_postepu.setText(f'{tr(opis_stanu)} • {monotonic()-self._poczatek:.1f} s')
            self.wiersz_postepu.hide()
            if self._stan_operacji=='blad' and self.styl in STYLE_PLANSZ and self._karta_epoki is None:
                self._karta_epoki=poprzednia_karta
            self.szczegoly_diag.setVisible(bool(self._diag))
            self.zajety=False; self.obszar_ustawien.setEnabled(True); self.pasek.setEnabled(True); self.naglowek.setEnabled(True)
            if self._karta_epoki is not None:
                from rt_widok_historyczny import aktywuj
                karta=self._karta_epoki
                # FreeCAD i Qt mogą przywracać fokus po zakończeniu polecenia.
                # Aktywacja po powrocie do pętli zdarzeń, nie w środku sygnału.
                def aktywowana(karta):
                    if self._karta_epoki is karta and not self.zajety:
                        try: aktywuj(karta)
                        except RuntimeError: pass  # Karta mogła zostać zamknięta.
                QtCore.QTimer.singleShot(120,lambda:aktywowana(karta))

    def zapisz_diagnoze(self,operacja,e):
        przyczyna=opis_przyczyny(operacja,self._etap,e)
        doc=App.ActiveDocument
        try: zaz=', '.join(o.Name for o in Gui.Selection.getSelection())
        except Exception: zaz='niedostępne'
        raport=przyczyna+'\nDokument: '+(doc.Name if doc else 'brak')+'; styl: '+self.styl+'; zaznaczenie: '+(zaz or 'brak')+'\n'+raport_bledu(operacja,e,App.Version())
        self._diag.append(raport); App.Console.PrintError(raport+'\n')
        return przyczyna

    def pokaz_diagnoze(self,*_):
        if not self._diag: return
        d=Q.QDialog(self); d.setWindowTitle(tr('Szczegóły ostatniej operacji')); d.resize(780,520)
        u=Q.QVBoxLayout(d); tekst='\n\n'.join(self._diag)
        ed=Q.QPlainTextEdit(tekst); ed.setReadOnly(True); u.addWidget(ed)
        b=Q.QPushButton(tr('Kopiuj całą diagnozę')); b.clicked.connect(lambda:Q.QApplication.clipboard().setText(tekst)); u.addWidget(b)
        b=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); b.rejected.connect(d.reject); u.addWidget(b); d.exec_()

    def ostatni_w_biezacym_dokumencie(self):
        doc=App.ActiveDocument
        try:
            p=self.ostatni_arkusz
            if doc and p is not None and p.Document.Name==doc.Name:
                return doc.getObject(p.Name)
        except (ReferenceError,RuntimeError,AttributeError): pass
        return None

    def modele_planszy(self):
        from rt_bryla import wybierz_model
        return wybierz_model(App.ActiveDocument,Gui.Selection.getSelection(),zespol=True)

    def wskazany_arkusz(self,zaz,doc):
        strony=set()
        for ob in zaz:
            if ob.Document.Name!=doc.Name: continue
            if ob.TypeId=='TechDraw::DrawPage': strony.add(ob.Name)
            elif ob.TypeId.startswith('TechDraw::'):
                from rt_zgodnosc import arkusz_widoku
                page=arkusz_widoku(ob)
                if page is not None: strony.add(page.Name)
        if len(strony)>1: raise ValueError('Zaznaczono kilka arkuszy. Wybierz jeden arkusz źródłowy planszy.')
        return next(iter(strony),None)

    def zrodla_arkusza(self,page):
        from rt_wskaznik import widoki_strony
        return frozenset(o.Name for v in widoki_strony(page) for o in (getattr(v,'Source',()) or ()) if o.Document.Name==page.Document.Name)

    def podpis_ustawien(self):
        # Zmiana danych lub papieru nie wymaga tworzenia kolejnego arkusza.
        return (self.orient.currentData(),self.gora.isChecked(),self.lewy.isChecked(),self.przeciwlegly.isChecked(),self.izometria.isChecked(),self.przekroj.currentText(),self.ciecie.value(),self.ukryte.isChecked())

    def zapamietaj_pole(self,klucz):
        from rt_dane_tabliczki import KLUCZE_PREFERENCJI
        if klucz in KLUCZE_PREFERENCJI and not self._wczytywanie_danych:
            self.pref.SetString(KLUCZE_PREFERENCJI[klucz],self.dane[klucz].text().strip())

    def zmieniono_dane(self,klucz):
        if self._wczytywanie_danych: return
        self._zmiany_danych.add(klucz)
        if klucz=='Nazwa':
            self._pochodzenie_nazwy=('reczna',getattr(App.ActiveDocument,'Name',None))
        # Ostatnia jawna edycja wygrywa; przykładowe dane pozostają domyślne,
        # dopóki użytkownik ich nie zastąpi. Nie kasuj własnych notatek.
        if self.styl not in STYLE_PLANSZ: return
        mapowanie={'Autor':'wynalazca'}
        if self.styl in ('tesla','edison'): mapowanie.update(Numer='numer',Data='data')
        elif klucz=='Data':
            from rt_plansza_epoki import data_slownie
            self.pola_planszy['data_leonarda'].setText(data_slownie(self.dane[klucz].text()) if self.dane[klucz].text().strip() else '-')
        if klucz in mapowanie:
            self.pola_planszy[mapowanie[klucz]].setText(self.dane[klucz].text().strip() or '-')
            if klucz=='Autor' and self.styl in ('tesla','edison'): self.pola_planszy['naglowek'].clear()

    def dane_planszy(self,page):
        from rt_plansza_cad import dane_arkusza
        dane=dane_po_zmianie(dane_arkusza(page),{k:e.text() for k,e in self.dane.items()},self._zmiany_danych)
        if 'Nazwa' in self._zmiany_danych and not dane.get('Nazwa','').strip():
            dane['Nazwa']=nazwa_dokumentu(page.Document)
        return dane

    def zapisz_zmiany_tabliczki(self,page,dane):
        from rt_tabliczka import zapisz_dane, EDYTOWALNE
        try:
            if self._zmiany_danych:
                pola=dict(page.Template.EditableTexts)
                zmiany={k:dane[k] for k in self._zmiany_danych if k in pola and k in EDYTOWALNE}
                if zmiany: zapisz_dane(page,zmiany)
            self._wczytywanie_danych=True
            for k,e in self.dane.items():
                if k in dane and k!='Numer': e.setText('' if dane[k]=='—' else dane[k])
            self._zmiany_danych.clear(); self._pochodzenie_nazwy=('odczytana',page.Document.Name)
        except Exception as e:
            # Plansza wykorzystuje aktualne teksty niezależnie od zapisu tabliczki.
            self.zapisz_diagnoze('Zapis tabliczki pomocniczej (plansza gotowa)',e)
        finally: self._wczytywanie_danych=False
        self.odswiez_numer(wymus=True)

    def zachowaj_teksty(self,teksty):
        for k,v in teksty.items():
            if k in self.pola_planszy:
                self.pola_planszy[k].setText(v); self.pref.SetString('PlanszaTekst_'+k,v)

    def nowy_arkusz_z_ustawien(self,*_):
        if self.styl in STYLE_PLANSZ:
            return self.wykonaj('Nowy arkusz pomocniczy',lambda:self.generuj_plansze(nowy_arkusz=True))
        return self.analiza_modelu(tryb='auto')

    def generuj_plansze(self,*,nowy_arkusz=False):
        self._raport_epoki=None
        doc=App.ActiveDocument
        if doc is None: raise ValueError('Otwórz dokument z modelem 3D.')
        self.postep('Wybór modelu lub istniejącego arkusza')
        strony=[p for p in doc.Objects if p.TypeId=='TechDraw::DrawPage']
        zaz=Gui.Selection.getSelection()
        jawny=self.wskazany_arkusz(zaz,doc)
        ostatni=self.ostatni_w_biezacym_dokumencie()
        obs=[]
        # Wybrany arkusz lub ostatni kontekst ma pierwszeństwo po wyczyszczeniu zaznaczenia.
        zaz_model=[o for o in zaz if not o.TypeId.startswith('TechDraw::')]
        if jawny is None and (zaz_model or ostatni is None):
            if not zaz_model and self._cel_modelu and self._cel_modelu[0]==doc.Name:
                obs=[doc.getObject(n) for n in self._cel_modelu[1]]
                if any(o is None for o in obs): obs=[]
            if not obs:
                from rt_bryla import wybierz_model
                try: obs=wybierz_model(doc,zaz_model,zespol=True)
                except ValueError:
                    if not zaz_model and len(strony)==1 and self.zrodla_arkusza(strony[0]):
                        jawny=strony[0].Name
                    else: raise
        nazwy=frozenset(o.Name for o in obs)
        nazwa=wybierz_arkusz([p.Name for p in strony],jawny,ostatni.Name if ostatni is not None else None,nazwy,lambda n:self.zrodla_arkusza(doc.getObject(n)))
        page=doc.getObject(nazwa) if nazwa else None
        if page is not None:
            if not obs:
                zrodla=self.zrodla_arkusza(page)
                obs=[o for o in doc.Objects if o.Name in zrodla]
            nazwy=frozenset(o.Name for o in obs)
            # Ponowne generowanie po zmianie rzutów może wymagać nowego arkusza;
            # nigdy nie kasujemy ręcznie opracowanego poprzedniego.
            zmiana_rzutow=(ostatni is not None and ostatni.Name==page.Name and self._ustawienia_ostatnie is not None and self._ustawienia_ostatnie!=self.podpis_ustawien() and jawny is None)
            if not nowy_arkusz:
                # Wyraźny wybór arkusza zachowuje jego ręcznie dobrane rzuty.
                if jawny and not zmiana_rzutow and not (self.styl=='plakat' and self.kolor_plakatu.currentData() in ('przekroj','rozstrzelony')):
                    try: return self.plansza_historyczna(page=page,aktualizuj_dane=True)
                    except InterruptedError: raise
                    except Exception as e: self.zapisz_diagnoze('Rzuty arkusza — przejście do modelu',e)
                # Zawsze korzystaj z bieżących ustawień rzutów i niezależnej geometrii.
                # Istniejący arkusz jest źródłem danych i opcjonalnym podglądem, nie warunkiem renderu.
                return self.plansza_z_modelu(obs,page)
        if not obs or any(o is None for o in obs): raise ValueError('Brak dostępnej geometrii źródłowej. Zaznacz model lub zespół w drzewie.')
        if nowy_arkusz:
            # Jawne polecenie użytkownika: jeden natywny arkusz, bez pełnego automatu.
            from rt_automatyka_beta8 import blad_ukladu
            parametry=self.parametry(); dane=self.dane_do_arkusza(obs)
            self.postep('Tworzenie jednego arkusza wykonawczego')
            try:
                page=self.R.utworz(obs,dane=dane,**parametry)
            except ValueError as e:
                if 'nie mieści' not in str(e) and 'nie mieszczą' not in str(e) and not blad_ukladu(e): raise
                parametry.update(skala=None,wypelnij=False)
                page=self.R.utworz(obs,dane=dane,**parametry)
            self.odswiez_numer(wymus=True)
            self.ostatni_arkusz=page
            from rt_okno_arkusza import po_opracowaniu
            po_opracowaniu(page)
            return 'Utworzono jeden arkusz wykonawczy. Pełne wymiarowanie dostępne w stylu ISO.'
        return self.plansza_z_modelu(obs)

    def plansza_z_modelu(self,obs,page=None,*,opcje=None,styl=None):
        from rt_plansza_cad import podglad_epoki
        from rt_widok_historyczny import pokaz, pokaz_model
        from dataclasses import replace
        doc=App.ActiveDocument
        if doc is None or not obs or any(o is None or o.Document.Name!=doc.Name for o in obs):
            raise ValueError('Źródło planszy zostało usunięte albo zmieniono dokument.')
        styl=styl or self.styl
        if opcje is None: self.teksty_dla_modelu(obs)
        self.postep('Rzuty bezpośrednio z geometrii modelu')
        try: n,x=self.R.orientacja(self.orient.currentData())
        except ValueError:
            if page is None or self.orient.currentData()!='Aktualny widok': raise
            from rt_wskaznik import widoki_strony
            front=next(v for v in widoki_strony(page) if getattr(v,'Source',None))
            n,x=front.Direction,front.XDirection
        dane=self.dane_planszy(page) if page is not None else {k:e.text().strip() for k,e in self.dane.items() if e.text().strip()}
        if page is None: dane=self.dane_nowego_modelu(obs,dane)
        dane.setdefault('Nazwa',nazwa_modelu(obs)); dane.setdefault('Arkusz','1/1')
        ust=dict(gora=self.gora.isChecked(),lewy=self.lewy.isChecked(),przeciwlegly=self.przeciwlegly.isChecked(),izometria=self.izometria.isChecked(),przekroj=self.przekroj.currentText(),ciecie=self.ciecie.value(),ukryte=self.ukryte.isChecked())
        klucz=(doc.Name,tuple(o.Name for o in obs))
        ident=(doc.Name,page.Name,styl) if page is not None else (doc.Name,tuple(sorted(klucz[1])),styl)
        if opcje is None:
            opcje=replace(self.opcje_planszy(page),litery=self._litery_plansz.get(ident,''))
        opcje=replace(opcje,podglad=False)
        wynik=podglad_epoki(obs,tuple(n),tuple(x),styl,ust,dane,opcje,self.postep,toleruj_braki=True)
        self.postep('Wyświetlanie gotowej planszy')
        if page is not None:
            self.zapisz_zmiany_tabliczki(page,dane); self.ostatni_arkusz=page
            self._karta_epoki=pokaz(page,styl,svg=wynik.svg,wynik=wynik)
        else:
            from hashlib import sha256
            self._wczytywanie_danych=True
            try:
                for k,v in dane.items():
                    if k in self.dane and k!='Numer': self.dane[k].setText(v)
                self._zmiany_danych.clear()
                # Automatyczna nazwa nadal jest odczytywana z dokumentu po jego zmianie.
                if self._pochodzenie_nazwy in (('reczna',doc.Name),('reczna',None)):
                    self._pochodzenie_nazwy=('reczna',doc.Name)
                else:
                    self._pochodzenie_nazwy=('automatyczna',doc.Name)
                    self.dane['Nazwa'].clear()
                    self.dane['Nazwa'].setPlaceholderText(nazwa_modelu(obs))
            finally: self._wczytywanie_danych=False
            nazwa_karty='Model_'+sha256('|'.join(sorted(klucz[1])).encode()).hexdigest()[:12]
            self._karta_epoki=pokaz_model(doc.Name,nazwa_karty,dane['Nazwa'],styl,wynik)
            self.ostatni_arkusz=None
        self._cel_modelu=klucz; self._ustawienia_ostatnie=self.podpis_ustawien()
        self._cel_tekstow=(page.Document.Name,page.Name) if page is not None else None; self._cel_stylu=styl
        def edycja(*_):
            if self.zajety: return
            from rt_edycja_tekstow import edytuj
            nowe=edytuj(self,styl,wynik,opcje)
            if nowe is None: return
            teksty,litery=nowe
            def akcja():
                d=App.ActiveDocument
                if d is None or d.Name!=klucz[0]: raise ValueError('Wróć do dokumentu źródłowego planszy.')
                komunikat=self.plansza_z_modelu([d.getObject(n) for n in klucz[1]],page,opcje=replace(opcje,teksty=teksty,litery=litery),styl=styl)
                self.zachowaj_teksty(teksty); self._litery_plansz[ident]=litery
                return komunikat
            self.wykonaj('Aktualizacja tekstów planszy',akcja)
        b=Q.QPushButton(tr('Edytuj teksty…')); b.clicked.connect(edycja); self._karta_epoki.widget().layout().itemAt(0).layout().insertWidget(0,b)
        if wynik.uwagi:
            self._diag.extend(wynik.uwagi)
            self._stan_operacji='uwagi'
        return f'Plansza gotowa: {wynik.figury} figur. '+('Arkusz pomocniczy dostępny osobno.' if page is not None else 'Bez arkusza wykonawczego.'+(' Przyczyna w szczegółach operacji.' if self._diag else ''))

    def opracuj_rysunek(self,*_):
        if self.styl in STYLE_PLANSZ:
            return self.wykonaj(self.glowny.text(),self.generuj_plansze)
        tryb=self.tryb_pracy.wartosc() or 'auto'
        if tryb=='reczny': self.utworz()
        else: self.analiza_modelu(tryb=tryb)

    def zrodla_wykonawcze(self):
        doc=App.ActiveDocument
        if doc is None: raise ValueError('Otwórz dokument z modelem.')
        zaz=Gui.Selection.getSelection(); jawny=self.wskazany_arkusz(zaz,doc)
        if jawny or not zaz:
            page=doc.getObject(jawny) if jawny else self.ostatni_w_biezacym_dokumencie()
            if page is not None:
                nazwy=self.zrodla_arkusza(page)
                obs=[o for o in doc.Objects if o.Name in nazwy]
                if obs: return obs
            if not jawny and self._cel_modelu and self._cel_modelu[0]==doc.Name:
                obs=[doc.getObject(n) for n in self._cel_modelu[1]]
                if obs and all(o is not None for o in obs): return obs
        from rt_bryla import wybierz_model
        return wybierz_model(doc,zaz,zespol=True)


    def analiza_modelu(self,*_,tryb='analiza',zrodla=None,wewnetrznie=False,pn=False):
        def akcja():
            from rt_kreator import Decyzje, decyzje_auto, zastosuj_decyzje
            from rt_kreator_cad import analizuj_model, utworz_arkusze, sprawdz_zrodla
            from rt_dobor_widokow import opis, uzupelnienia
            if zrodla is not None: obs=zrodla
            elif self.styl in STYLE_PLANSZ: obs=self.modele_planszy()
            else: obs=self.zrodla_wykonawcze()
            ustawienia=self.ustawienia_kreatora()
            if pn:
                import rt_pn
                ustawienia=rt_pn.ustawienia(ustawienia)
            liczba_etapow = 5 if tryb=='auto' else 0
            self.postep('Analiza bryły i dobór rzutów', 0, liczba_etapow)
            trzy_rzuty = self.trzy_rzuty() and not wewnetrznie and not pn and self.styl in ('iso', 'warsztat')
            odzysk=''
            if pn:
                analiza=analizuj_model(obs,ustawienia,pelny_raport=False)
            elif tryb=='auto':
                from rt_automatyka_beta8 import analizuj_z_odzyskiem
                analiza,ustawienia,odzysk=analizuj_z_odzyskiem(lambda u:analizuj_model(obs,u,pelny_raport=False),ustawienia)
                if odzysk:
                    self.tryb_skali.setCurrentIndex(0)
                    self.postep(odzysk)
            else: analiza=analizuj_model(obs,ustawienia,pelny_raport=True)
            p0=ustawienia.parametry(); pl=analiza.plan
            if trzy_rzuty:
                decyzje = Decyzje(trzy_rzuty=True)
            elif tryb=='auto':
                decyzje=decyzje_auto(pl,self.szczegolowe_arkusze.isChecked())
            else:
                dialog=Q.QDialog(self); dialog.setWindowTitle(tr('Plan rysunku — analiza 3D')); dialog.resize(720,580)
                u=Q.QVBoxLayout(dialog)
                etykieta=Q.QLabel(opis(pl)); etykieta.setWordWrap(True); u.addWidget(etykieta)
                rzuty=Q.QCheckBox(tr('Użyj proponowanego zestawu rzutów')); rzuty.setChecked(True); u.addWidget(rzuty)
                ed=Q.QPlainTextEdit(analiza.raport); ed.setReadOnly(True); u.addWidget(ed)
                u.addWidget(Q.QLabel(tr('Przekrój (wybierz proponowane cięcie lub zachowaj ustawienia panelu):')))
                ciecie=Q.QComboBox(); ciecie.addItem(tr('Według ustawień panelu'),None)
                for c in pl['ciecia'][:32]:
                    ciecie.addItem(tr(f'{c.rodzaj}, {c.procent:.4f}% — {len(c.cechy)} zespołów'),c)
                if pl['ciecia']: ciecie.setCurrentIndex(1)
                u.addWidget(ciecie)
                dodatkowe_ciecia=Q.QCheckBox(tr('Utwórz też arkusze uzupełniające dla niepokrytych cięć'))
                dodatkowe_ciecia.setChecked(self.szczegolowe_arkusze.isChecked()); u.addWidget(dodatkowe_ciecia)
                na_glownym=Q.QCheckBox(tr('Najpierw rozmieść dodatkowe przekroje na głównym arkuszu')); u.addWidget(na_glownym)
                auto_szczegoly=Q.QCheckBox(tr('Utwórz szczegóły drobnych cech rzutu głównego')); u.addWidget(auto_szczegoly)
                na_glownym.setChecked(self.szczegolowe_arkusze.isChecked()); auto_szczegoly.setChecked(self.szczegolowe_arkusze.isChecked())
                informacja=Q.QLabel(); informacja.setWordWrap(True); u.addWidget(informacja)
                def decyzja_dialogu():
                    i=ciecie.currentIndex()-1
                    return Decyzje(rzuty.isChecked(),i if i>=0 else None,na_glownym.isChecked(),auto_szczegoly.isChecked(),dodatkowe_ciecia.isChecked())
                def aktualizuj(*_):
                    try:
                        plan,c=zastosuj_decyzje(pl,p0,decyzja_dialogu()); uz,brak=uzupelnienia(plan,c)
                        dodatkowe_ciecia.setEnabled(bool(uz)); na_glownym.setEnabled(bool(uz or brak))
                        informacja.setText(f'Możliwe arkusze uzupełniające bez dodatkowych cięć na głównym: {len(uz)}. Zespoły niepokryte: {len(brak)}.')
                        zatwierdz.setEnabled(True)
                    except ValueError as e:
                        informacja.setText(str(e)); zatwierdz.setEnabled(False)
                b=Q.QDialogButtonBox(Q.QDialogButtonBox.Cancel); zatwierdz=b.addButton('Utwórz według propozycji',Q.QDialogButtonBox.AcceptRole); b.accepted.connect(dialog.accept); b.rejected.connect(dialog.reject); u.addWidget(b)
                ciecie.currentIndexChanged.connect(aktualizuj); rzuty.toggled.connect(aktualizuj); aktualizuj()
                if not dialog.exec_(): return 'Anulowano bez zmian.'
                d=decyzja_dialogu()
                decyzje=Decyzje(d.proponowane_rzuty,d.indeks_ciecia,d.ciecia_na_glownym and na_glownym.isEnabled(),d.szczegoly,d.arkusze_uzupelniajace and dodatkowe_ciecia.isEnabled())
            dane=self.dane_do_arkusza(obs)
            for k in self.dane: self.zapamietaj_pole(k)
            przed={o.Name for o in obs[0].Document.Objects}
            self.postep('Tworzenie arkusza, rzutów i przekrojów', 1, liczba_etapow)
            wyglad=rt_pn.profil() if pn else self.wyglad_wykonawczy()
            if pn:
                # Data opracowania nie potwierdza wydania dokumentu.
                dane=dict(dane,Data='')
            uwagi_rzutow = []
            def zglos_uwage(etap, blad):
                uwagi_rzutow.append(f'{etap}: {blad}')
                if wewnetrznie:
                    self.zapisz_diagnoze(etap, blad)
            arkusze=utworz_arkusze(obs,analiza,decyzje,dane,wyglad,izometria=self.izometria.isChecked() and tryb not in ("auto","polauto"),
                                    zglos_uwage=zglos_uwage)
            nowe_gabaryty={o.Name for o in obs[0].Document.Objects if o.Name not in przed and getattr(o,"RTGabaryt","")}
            strony=arkusze.strony; msg=arkusze.opis(); bledy=[*arkusze.bledy, *uwagi_rzutow]
            if tryb=='auto' and analiza.raport.strip():
                msg+=' '+analiza.raport.strip()
            if odzysk: msg+=' '+odzysk
            if strony:
                self.odswiez_numer(wymus=True)
                self.ostatni_arkusz=strony[0]
            if pn:
                for strona in strony:
                    if rt_pn.czy_pn(strona):
                        strona.Label=rt_pn.STATUS+' • '+strona.Label
                    else:
                        strona.Label='BŁĄD SZABLONU • '+strona.Label
                        bledy.append('Nie zastosowano szablonu PN-EN na stronie '+strona.Name)
            else:
                self.zapamietaj(p0)
            dodatkowy=self.dodaj_przeciwlegly(strony,pl if tryb=="auto" else None) if not trzy_rzuty else ''
            msg+=dodatkowy
            if 'pominięty:' in dodatkowy:
                bledy.append(dodatkowy.strip()); self._stan_operacji='uwagi'
            from rt_surface import uwagi_surface
            try: bledy.extend(uwagi_surface(obs[0].Document,obs))
            except Exception as e: bledy.append("Surface Studio: nie potwierdzono powiązania — "+str(e))
            uwagi_gwintu = []
            if tryb=='auto' and strony and len(obs)==1 and self.styl in ('iso','warsztat') and not wewnetrznie and not trzy_rzuty:
                try:
                    from rt_naciecia import przekroj_czola
                    sprawdz_zrodla(obs,analiza)
                    bledy.extend(przekroj_czola(strony[0],pl,obs[0]))
                except Exception as blad:
                    bledy.append('Kontrola przekroju nacięcia. '+str(blad))
                from rt_gwint_zapis import porownaj
                uwagi_gwintu = porownaj(obs[0])
                if uwagi_gwintu:
                    bledy.extend(uwagi_gwintu)
                    self._stan_operacji = 'uwagi'
            if tryb in ('auto','polauto'):
                from rt_proces_cad import opracuj, raport_koncowy, kontrola_po_dopracowaniu
                from rt_proces import Wynik
                try:
                    sprawdz_zrodla(obs,analiza)
                    self.postep('Automatyczne wymiarowanie', 2, liczba_etapow)
                    if tryb=='auto' and not wewnetrznie:
                        from rt_dopracowanie_cad import linie_niewidoczne
                        try:
                            bledy.extend(linie_niewidoczne(strony))
                        except Exception as e:
                            bledy.append('Kontrola linii niewidocznych: '+str(e))
                    if wewnetrznie:
                        from rt_proces_cad import opracuj_bez_dialogu
                        def postep_arkusza(opis):
                            self.postep(opis, 2, liczba_etapow); return True
                        wynik=opracuj_bez_dialogu(strony,postep_arkusza)
                    else: wynik=opracuj(strony,self,zatwierdz=tryb=='polauto',zwarte=self.styl in ('iso','warsztat'),etap=(2,liczba_etapow))
                    if tryb=='auto' and not wynik.przerwano and ustawienia.gabaryty:
                        try:
                            from rt_gabaryty_obrotowe_cad import uporzadkuj
                            sprawdz_zrodla(obs,analiza)
                            n=uporzadkuj(strony,obs,nowe_gabaryty)
                            if n and not wewnetrznie: bledy.append(f'Usunięto {n} nadmiarowych nowych gabarytów po potwierdzeniu średnicy zewnętrznej.')
                        except Exception as e: bledy.append('Nie potwierdzono uproszczenia gabarytów: '+str(e))
                except Exception as e:
                    if wewnetrznie: self.zapisz_diagnoze('Wymiarowanie arkusza pomocniczego',e)
                    bledy.append('Wymiarowanie nieukończone: '+str(e)); wynik=Wynik(0,0,None,'Nie uzyskano końcowej kontroli wymiarów.',True)
                if tryb=='auto' and not wynik.przerwano and not wewnetrznie:
                    if len(obs)>1:
                        from rt_wymiary_zespolu import uzupelnij
                        try: liczba,uwagi=uzupelnij(strony,self.postep)
                        except Exception as e: liczba,uwagi=0,['Średnice zespołu: '+str(e)]
                        bledy.extend(uwagi)
                        msg+=f' Dodatkowe natywne średnice widocznych okręgów zespołu: {liczba}. Nie przypisano ich do poszczególnych części.'
                        bledy.append('Pełna analiza średnic, długości stopni i otworów wymaga arkuszy poszczególnych części. Zaznacz część i ponownie opracuj rysunek.')
                        self._stan_operacji='uwagi'
                    from rt_dane_gwintow import historia
                    try: gwinty=historia(obs)
                    except Exception as e:
                        gwinty=[]; bledy.append('Odczyt historii gwintów: '+str(e))
                    if gwinty:
                        bledy.extend(f'Gwint z historii operacji: {g.etykieta}, M{g.srednica:g}×{g.skok:g}, {g.klasa}'+(' lewy' if g.lewy else '') for g in gwinty)
                        bledy.append('Oznaczenie wynika z historii, nie z samej średnicy. Adnotacja nie zastępuje natywnego wymiaru z odnośnikiem.')
                        self._stan_operacji='uwagi'
                if wynik.przerwano: self._stan_operacji='przerwano'
                if tryb=='auto' and not wynik.przerwano:
                    self.postep('Korekta układu wymiarów', 3, liczba_etapow)
                    from rt_korekta_ukladu_cad import korekta
                    for strona in strony:
                        try:
                            sprawdz_zrodla(obs,analiza)
                            n=korekta(strona,{o.Name for o in strona.Views if o.Name not in przed})
                            if n and not wewnetrznie: bledy.append(f'{strona.Label}: poprawiono położenie {n} nowych wymiarów.')
                        except Exception as e: bledy.append(f'{strona.Label}: nie ukończono korekty kolizji: {e}')
                izometria_po_wymiarach = tryb=='auto' and not wewnetrznie and self.styl in ('iso', 'warsztat')
                if self.izometria.isChecked() and not wynik.przerwano and not trzy_rzuty and not izometria_po_wymiarach:
                    try:
                        from rt_izometria_cad import utworz_izometrie
                        sprawdz_zrodla(obs,analiza)
                        front=next(g.Anchor for g in strony[0].Views if g.TypeId=='TechDraw::DrawProjGroup')
                        iso=utworz_izometrie(front)
                        if not wewnetrznie: bledy.append(iso.Label)
                    except Exception as e: bledy.append('Izometria nieutworzona: '+str(e))
                if tryb=='auto' and not wynik.przerwano and not wewnetrznie:
                    # Cechy bryły: wymiary ze szkiców, osie i odnośniki do rzeczywistych krawędzi.
                    self.postep('Rozpoznawanie cech i objaśnienia', 4, liczba_etapow)
                    try:
                        from rt_dopracowanie_cad import dopracuj
                        from rt_rozpoznanie_cech import rozpoznaj, opisy
                        sprawdz_zrodla(obs,analiza)
                        rozp=[]
                        for o in obs[:20]:
                            r=rozpoznaj(o); rozp.append(r)
                            cechy_txt=opisy(r.cechy,pelne=True)
                            if cechy_txt: bledy.append(('Rozpoznane cechy' if len(obs)==1 else 'Cechy – '+o.Label)+': '+'; '.join(cechy_txt)+'.')
                            bledy.extend(r.uwagi)
                        nowe={o.Name for o in obs[0].Document.Objects if o.Name not in przed}
                        bledy.extend(dopracuj(strony,obs[:len(rozp)],rozp,nowe))
                    except Exception as e: bledy.append('Dopracowanie arkusza: '+str(e))
                    if izometria_po_wymiarach and self.izometria.isChecked() and not trzy_rzuty:
                        try:
                            from rt_izometria_cad import utworz_izometrie
                            sprawdz_zrodla(obs,analiza)
                            front=next(g.Anchor for g in strony[0].Views if g.TypeId=='TechDraw::DrawProjGroup')
                            bledy.append(utworz_izometrie(front).Label)
                        except Exception as e:
                            bledy.append('Izometria nieutworzona: '+str(e))
                    if self.styl in ('iso', 'warsztat'):
                        from rt_dopasowanie_ramki_cad import wycentruj_kompozycje
                        for page in strony:
                            try:
                                wycentruj_kompozycje(page)
                            except (ValueError, RuntimeError) as e:
                                bledy.append(f'{page.Label}: nie potwierdzono korekty układu ({e}).')
                    wynik = kontrola_po_dopracowaniu(strony, wynik, zwarte=self.styl in ('iso', 'warsztat'))
                from rt_odbitka_epoki import PROFILY
                if pn:
                    msg=rt_pn.STATUS+'. Sprawdź tabliczkę i raport w sekcji Arkusz wykonawczy. '+msg
                    if any(not rt_pn.czy_pn(p) for p in strony):
                        msg='Błąd tworzenia wersji PN-EN. '+msg
                    for strona in strony:
                        bledy.append(rt_pn.raport(strona))
                    self._stan_operacji='uwagi'
                epoka=(self.styl in STYLE_PLANSZ or (self.auto_podglad_epoki.isChecked() and (self.styl in PROFILY or self.styl in PLANSZE_HISTORYCZNE))) and not wynik.przerwano
                self.postep('Kontrola i raport końcowy', 4, liczba_etapow)
                from rt_kontrola_rzutow_cad import uwagi_koncowe
                for strona in strony:
                    uwagi_ukladu=uwagi_koncowe(strona)
                    if uwagi_ukladu:
                        bledy.extend(uwagi_ukladu); self._stan_operacji='uwagi'
                if wewnetrznie and self.styl in STYLE_PLANSZ:
                    # Wynik techniczny jest pomocniczy. Nie otwieraj raportu ani nie blokuj planszy.
                    if bledy or wynik.przerwano:
                        self._diag.append('Dokumentacja wykonawcza: '+msg+'\n'+'\n'.join(bledy)+'\n'+wynik.raport)
                    self._stan_operacji='trwa'
                    if not strony: raise RuntimeError('Nie powstał arkusz pomocniczy.')
                    return self.plansza_historyczna(page=strony[0],aktualizuj_dane=True)
                raport_koncowy(strony,wynik,[msg,*bledy],self,odlozony=epoka or tryb=='auto')
                if tryb=='auto' and not epoka:
                    self._diag.append('\n'.join([msg,*bledy,wynik.raport]))
                    if pn or wynik.pozostale is None or wynik.pozostale>0 or arkusze.bledy: self._stan_operacji='uwagi'
                if strony and not wynik.przerwano:
                    msg+=self.podglad_po_opracowaniu(strony[0])
                self.pokaz_wynik(strony)
                if tryb == 'auto' and not wynik.przerwano and strony:
                    self.postep('Kontrola i raport końcowy', liczba_etapow, liczba_etapow)
                if uwagi_gwintu:
                    return tr('Sprawdź gwint przed zapisem. ')+uwagi_gwintu[0]+' '+tr('Zobacz szczegóły operacji.')
                return msg+' '+tr('Liczba potwierdzonych nowych wymiarów')+f' — {wynik.potwierdzone_nowe}. '+tr('Zobacz szczegóły operacji.')
            if strony: msg+=self.podglad_po_opracowaniu(strony[0])
            self.pokaz_wynik(strony)
            return msg
        if wewnetrznie: return akcja()
        self.wykonaj('Analiza modelu',akcja)

    def utworz(self,*_):
        def akcja():
            obs=self.zrodla_wykonawcze()
            if not obs: raise ValueError('Zaznacz bryłę w drzewie.')
            p=self.parametry(); dane=self.dane_do_arkusza(obs)
            trzy_rzuty = self.trzy_rzuty() and self.styl in ('iso', 'warsztat')
            parametry = dict(p, lewy=True, gora=True, wypelnij=p['skala'] is None) if trzy_rzuty else p
            page=self.R.utworz(obs,dane=dane,metoda=self.metoda.currentData() if self.styl in ('iso','warsztat') else 'E',**parametry)
            self.odswiez_numer(wymus=True); self.zapamietaj(p); self.pref.SetString('Autor',self.dane['Autor'].text().strip())
            dodatek=self.dodaj_przeciwlegly([page]) if not trzy_rzuty else ''
            self.pokaz_wynik([page])
            self.pref.SetBool('Stylizuj',self.stylizuj.isChecked()); self.pref.SetString('WygladJSON',self.wyglad().zapis())
            if self.wyglad_wykonawczy() is not None:
                n,pominiete=zastosuj_wyglad(page,self.wyglad_wykonawczy()); msg=f'Arkusz utworzony, zmieniono {n} właściwości wyglądu; pominięto {len(pominiete)}.'
            else: msg='Arkusz utworzony.'
            return msg+dodatek+self.podglad_po_opracowaniu(page)
        self.wykonaj('Utworzenie arkusza',akcja)

    def zastosuj(self,zachowaj=False):
        def akcja():
            from rt_arkusz import dane_arkusza, zastosuj
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1 or zaz[0].TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz arkusz w drzewie.')
            page=zaz[0]; dane=dane_arkusza(page); g,s,rozmiary,lewy,gora,przekroj,nazwa=dane
            p=self.parametry(); p.update(lewy=lewy,gora=gora,przekroj=przekroj)
            if profil_wykonawczy(self.styl)!=self.styl: p['styl']=nazwa[1]  # nie migruj istniejącego arkusza przy skalowaniu
            if zachowaj:
                p.update(skala=float(g.Scale),format_arkusza=nazwa[0],styl=nazwa[1],pion=nazwa[2]=='P',tabliczka=nazwa[3],wypelnij=False)
            plan=planuj(rozmiary,p); zastosuj(page,dane,plan,przenies_reczne=False)
        self.wykonaj('Zmiana układu',akcja)

    def arkusz_do_planszy(self):
        # Nie zmieniamy zaznaczenia modelu. Jawny wybór ma pierwszeństwo.
        doc=App.ActiveDocument
        if doc is None: raise ValueError('Otwórz dokument z rysunkiem.')
        strony=[p for p in doc.Objects if p.TypeId=='TechDraw::DrawPage']
        zaz=[p for p in Gui.Selection.getSelection() if p.TypeId=='TechDraw::DrawPage' and p.Document.Name==doc.Name]
        if len(zaz)==1: return zaz[0]
        ostatni=self.ostatni_w_biezacym_dokumencie()
        if ostatni is not None and not Gui.Selection.getSelection(): return ostatni
        if len(strony)==1: return strony[0]
        if not strony: raise ValueError('Najpierw opracuj rysunek.')
        nazwy=[p.Label+' ['+p.Name+']' for p in strony]
        nazwa,ok=Q.QInputDialog.getItem(self,'Plansza epoki','Wybierz arkusz:',nazwy,0,False)
        return strony[nazwy.index(nazwa)] if ok else None

    def podglad_po_opracowaniu(self,page):
        if not self.auto_podglad_epoki.isChecked(): return ''
        from rt_odbitka_epoki import PROFILY
        if self.styl not in PROFILY and self.styl not in (*PLANSZE_HISTORYCZNE,*STYLE_PLANSZ): return ''
        try:
            if App.ActiveDocument is None or App.ActiveDocument.Name!=page.Document.Name:
                raise ValueError('Zmieniono aktywny dokument.')
            wynik=(self.plansza_historyczna(page=page) if self.styl in (*PLANSZE_HISTORYCZNE,*STYLE_PLANSZ) else self.odbitka_historyczna(page=page))
            return ' '+wynik
        except Exception as e:
            App.Console.PrintError(raport_bledu('Podgląd epoki',e,App.Version()))
            return ' Rysunek zachowano. Błąd podglądu epoki: '+str(e)

    def rzuty_wykonawcze(self,*_):
        def akcja():
            from rt_wybor_rzutow import dialog
            from rt_rzuty_wykonawcze import utworz
            strona=self.arkusz_do_planszy()
            if strona is None: return 'Anulowano.'
            ok,wybor=dialog(self,strona,wykonawczy=True)
            if not ok or wybor is None: return 'Anulowano.'
            skala=self.procent.value()/100 if self.tryb_skali.currentIndex()==2 else None
            self.odswiez_numer()
            page=utworz(strona,wybor[0],numer=self.dane['Numer'].text(),format_arkusza=self.format.currentText(),pion=self.pion.isChecked(),skala=skala,rezerwa=self.rezerwa.value(),odstep=self.odstep.value(),ukryte=self.ukryte.isChecked())
            self.odswiez_numer(wymus=True)
            Gui.Selection.clearSelection(); Gui.Selection.addSelection(page)
            if wybor[1]:
                try:
                    from rt_izometria_cad import utworz_izometrie
                    front=next(g.Anchor for g in page.Views if g.TypeId=='TechDraw::DrawProjGroup')
                    utworz_izometrie(front)
                except Exception as e:
                    return 'Utworzono arkusz; izometria nie powstała: '+str(e)+'. Opracuj wymiary poleceniem Plan wymiarów.'
            return 'Utworzono nowy arkusz. Opracuj wymiary poleceniem Plan wymiarów; przekroje dodaj osobno.'
        self.wykonaj('Rzuty wykonawcze',akcja)

    def wybor_rzutow(self,*_,page=None):
        def akcja():
            from rt_wybor_rzutow import dialog
            if self.styl not in PLANSZE_HISTORYCZNE and self.styl not in STYLE_PLANSZ: raise ValueError('Wybierz styl planszy historycznej.')
            strona=page if page is not None else self.arkusz_do_planszy()
            if strona is None: return 'Anulowano.'
            from rt_wybor_rzutow_zapis import z_arkusza, zapisz_na_arkuszu
            poprzednie=z_arkusza(strona)
            ok,ustawienia=dialog(self,strona,poprzednie)
            if not ok: return 'Anulowano.'
            # Najpierw potwierdź możliwość renderowania, potem zapisz wybór.
            wynik=self.plansza_historyczna(page=strona,wybor=ustawienia)
            try:
                zapisz_na_arkuszu(strona,ustawienia)
            except Exception:
                self.plansza_historyczna(page=strona,wybor=poprzednie)
                raise
            return wynik
        self.wykonaj('Wybór rzutów',akcja)

    def plansza_sciany(self,*_):
        def akcja():
            from rt_wskaznik import widoki_strony
            from rt_bryla import zrodlo
            if self.styl not in PLANSZE_HISTORYCZNE and self.styl not in STYLE_PLANSZ: raise ValueError('Wybierz styl planszy historycznej.')
            n,_=self.R.orientacja('Zaznaczona płaszczyzna')
            zaz=Gui.Selection.getSelectionEx()
            nazwy={zrodlo(o.Object).Name for o in zaz if any(k.split('.')[-1].startswith('Face') for k in o.SubElementNames)}
            doc=App.ActiveDocument
            strony=[p for p in doc.Objects if p.TypeId=='TechDraw::DrawPage' and any(o.Name in nazwy for v in widoki_strony(p) for o in getattr(v,'Source',()))]
            if len(strony)!=1: raise ValueError('Zaznaczona ściana musi należeć do modelu jednego arkusza.')
            return self.plansza_historyczna(page=strony[0],wymus=(tuple(n),))
        self.wykonaj('Plansza historyczna',akcja)

    def plansza_historyczna(self,*_,page=None,wymus=(),wybor=...,opcje=None,styl=None,aktualizuj_dane=False):
        def akcja():
            strona=page if page is not None else self.arkusz_do_planszy()
            if strona is None: return 'Anulowano.'
            styl_planszy=styl or self.wyglad().styl
            if styl_planszy=='plakat' and (opcje or self.opcje_planszy(strona)).kolor_modelu in ('przekroj','rozstrzelony'):
                obs=[o for o in strona.Document.Objects if o.Name in self.zrodla_arkusza(strona)]
                return self.plansza_z_modelu(obs,strona,opcje=opcje,styl=styl_planszy)
            from rt_wybor_rzutow_zapis import z_arkusza as odczytaj_wybor
            ustawienia=odczytaj_wybor(strona) if wybor is ... else wybor
            if styl_planszy=='1989':
                return self.plansza_plotera(strona,ustawienia,wymus)
            from rt_plansza_cad import z_arkusza
            if wymus:
                kier,izo,prz=ustawienia if ustawienia else ((),True,())
                from rt_wybor_rzutow import unikalne
                ustawienia=(unikalne((*kier,*wymus)) if kier else unikalne(wymus),izo,prz)
            dane=self.dane_planszy(strona) if aktualizuj_dane else None
            ustawienia_planszy=opcje if opcje is not None else self.opcje_planszy(strona)
            if aktualizuj_dane:
                from rt_wskaznik import widoki_strony
                if any('Touched' in v.State for v in widoki_strony(strona)):
                    self.postep('Przeliczenie zmienionych widoków')
                    strona.Document.recompute()
            wynik=z_arkusza(strona,styl_planszy,ustawienia_planszy,ustawienia,self.postep,dane_nadpisane=dane)
            if aktualizuj_dane: self.zapisz_zmiany_tabliczki(strona,dane)
            self.ostatni_arkusz=strona
            self._cel_modelu=None
            self._ustawienia_ostatnie=self.podpis_ustawien()
            self._cel_tekstow=(strona.Document.Name,strona.Name); self._cel_stylu=styl_planszy
            self.postep('Wyświetlanie gotowej planszy')
            from rt_widok_historyczny import pokaz, miniatura
            try: mini=miniatura(strona)
            except Exception as e:
                self.zapisz_diagnoze('Miniatura arkusza',e); mini=None
            self._karta_epoki=pokaz(strona,styl_planszy,svg=wynik.svg,mini=mini,raport=getattr(self,'_raport_epoki',None),wynik=wynik)
            pasek=self._karta_epoki.widget().layout().itemAt(0).layout()
            b_ed=Q.QPushButton(tr('Edytuj teksty…')); b_ed.clicked.connect(lambda _=False:self.edytuj_teksty_planszy(strona,styl_planszy,wynik,ustawienia_planszy,ustawienia)); pasek.insertWidget(1,b_ed)
            b=Q.QPushButton(tr('Wybierz rzuty z miniatur…')); b.clicked.connect(lambda _=False:self.wybor_rzutow(page=strona)); self._karta_epoki.widget().layout().itemAt(0).layout().insertWidget(1,b)
            if wynik.uwagi: self._diag.extend(wynik.uwagi)
            return f'Plansza gotowa: {wynik.figury} figur. Rysunek wykonawczy dostępny pod miniaturą.'
        if page is not None: return akcja()
        self.wykonaj('Plansza historyczna',akcja)

    def edytuj_teksty_planszy(self,strona,styl,wynik,opcje,wybor):
        if self.zajety: return
        from rt_edycja_tekstow import edytuj
        from dataclasses import replace
        nowe=edytuj(self,styl,wynik,opcje)
        if nowe is None: return
        teksty,litery=nowe
        opcje=replace(opcje,teksty=teksty,litery=litery)
        def akcja():
            if App.ActiveDocument is None or App.ActiveDocument.Name!=strona.Document.Name:
                raise ValueError('Wróć do dokumentu źródłowego planszy.')
            wynik=self.plansza_historyczna(page=strona,wybor=wybor,opcje=opcje,styl=styl,aktualizuj_dane=True)
            self.zachowaj_teksty(teksty); self._litery_plansz[(strona.Document.Name,strona.Name,styl)]=litery
            return wynik
        self.wykonaj('Aktualizacja tekstów planszy',akcja)

    def zastosuj_opisy_planszy(self,*_):
        if self.zajety: return
        cel=getattr(self,'_cel_tekstow',None) if getattr(self,'_cel_stylu',None)==self.styl else None
        def akcja():
            from rt_widok_historyczny import strona
            page=strona(*cel) if cel else self.arkusz_do_planszy()
            if page is None: return 'Anulowano.'
            return self.plansza_historyczna(page=page,aktualizuj_dane=True)
        self.wykonaj('Aktualizacja tekstów planszy',akcja)

    def plansza_plotera(self,strona,ustawienia,wymus):
        """Ploter 1989 (styl archiwalny) — dotychczasowa ścieżka, bez zmian."""
        from rt_plansza_historyczna import plansza, z_arkusza
        from rt_szablony import rozpoznaj_szablon
        from rt_opis_historyczny import z_arkusza as opis_arkusza
        from rt_rzuty_epoki import uzupelnij
        fmt,_,orient,_=rozpoznaj_szablon(strona.Template.Template)
        dane=dict(strona.Template.EditableTexts); w=self.wyglad()
        if ustawienia is None: widoki=uzupelnij(strona,z_arkusza(strona,w.styl),wymus)
        else:
            from rt_wybor_rzutow import wybierz, unikalne
            kierunki,izo,przekroje=ustawienia
            widoki=wybierz(strona,w.styl,unikalne((*kierunki,*wymus)),izo,przekroje)
        svg=plansza(widoki,w.styl,dane.get('Nazwa') or strona.Label,dane.get('Autor',''),orient=='P',fmt,w.faktura,typografia=None,opis_techniczny=opis_arkusza(strona,w.styl))
        from rt_widok_historyczny import pokaz, miniatura
        self._karta_epoki=pokaz(strona,w.styl,svg=svg,mini=miniatura(strona),raport=getattr(self,'_raport_epoki',None))
        return 'Plansza plotera jest głównym widokiem.'

    def kolorowa_odbitka(self,*_):
        def akcja():
            from rt_odbitka_epoki import z_arkusza,obraz_qt,zapisz_png
            page=self.arkusz_do_okna(); profil=self.kolor_odbitki.currentData()
            self.postep('Eksport rzeczywistego arkusza')
            svg=z_arkusza(page)
            self.postep('Przygotowanie kolorowej odbitki 300 DPI')
            img=obraz_qt(svg,profil,300,0)
            d=Q.QDialog(self); d.setWindowTitle(tr('Kolorowa odbitka — '+page.Label)); d.resize(950,700)
            u=Q.QVBoxLayout(d); l=Q.QLabel(); l.setAlignment(QtCore.Qt.AlignCenter)
            l.setPixmap(QtGui.QPixmap.fromImage(img.scaled(850,550,QtCore.Qt.KeepAspectRatio,QtCore.Qt.SmoothTransformation))); u.addWidget(l,1)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); zapis=b.addButton('Zapisz PNG 300 dpi…',Q.QDialogButtonBox.ActionRole); b.rejected.connect(d.reject); u.addWidget(b)
            def zapisz():
                cel,_=Q.QFileDialog.getSaveFileName(d,tr('Odbitka PNG'),page.Name+'_'+profil+'.png','PNG (*.png)')
                if not cel: return
                try: zapisz_png(img,cel); zapis.setText(tr('Zapisano — zapisz kopię…'))
                except Exception as e: Q.QMessageBox.warning(d,tr('Nie zapisano odbitki'),tr(str(e)))
            zapis.clicked.connect(zapisz); d.exec_()
            return 'Odbitka gotowa. Natywny rysunek pozostaje bez zmian.'
        self.wykonaj('Kolorowa odbitka',akcja)

    def odbitka_historyczna(self,*_,page=None):
        def akcja():
            from rt_odbitka_epoki import PROFILY, z_arkusza, obraz_qt, zapisz_png
            strona=page if page is not None else self.arkusz_do_planszy()
            if strona is None: return 'Anulowano.'
            w=self.wyglad()
            if w.styl not in PROFILY: raise ValueError('Wybierz Szkołę lwowską, Polskę 1955 lub PN 1980.')
            svg=z_arkusza(strona)
            from rt_widok_historyczny import pokaz, miniatura
            img=obraz_qt(svg,w.styl,100,65)
            self._karta_epoki=pokaz(strona,w.styl,img=img,mini=miniatura(strona,svg),raport=getattr(self,'_raport_epoki',None),svg_zrodla=svg)
            return 'Odbitka epoki jest głównym widokiem.'
        if page is not None: return akcja()
        self.wykonaj('Odbitka epoki',akcja)

    def prezentacja(self,*_):
        def akcja():
            from rt_prezentacja_cad import eksportuj
            page=self.wybrany_arkusz()
            if self.styl in ('edison','1989'):
                self.plansza_historyczna(page=page)
                self._karta_epoki.widget().zapis()
                return 'Zakończono okno zapisu planszy epoki.'
            nazwa,_=Q.QFileDialog.getSaveFileName(self,tr('Kopia prezentacyjna SVG'),page.Name+'_prezentacja.svg','SVG (*.svg)')
            if not nazwa: return 'Anulowano.'
            eksportuj(page,nazwa,self.wyglad())
            return 'Zapisano oddzielną kopię prezentacyjną.'
        self.wykonaj('Eksport prezentacyjny',akcja)

    def skala_zlozona(self,*_):
        def akcja():
            from rt_skala_zlozona_cad import zastosuj
            page=self.wybrany_arkusz()
            n=zastosuj(page,self.procent.value()/100,self.odstep.value())
            return f'Przeliczono {n} widoków; niezależne skale szczegółów zachowano.'
        self.wykonaj('Skalowanie złożonego arkusza',akcja)

    def polecenie(self,id):
        if id in Gui.listCommands(): Gui.runCommand(id)


def pokaz():
    global _panel
    if _panel is None:
        _panel=Panel(); Gui.getMainWindow().addDockWidget(QtCore.Qt.RightDockWidgetArea,_panel)
    _panel.show(); _panel.raise_(); return _panel


def ukryj():
    if _panel is not None: _panel.hide()


class PoleceniePanelu:
    def GetResources(self):
        from pathlib import Path
        return {'MenuText':tr('Panel TechDraw Studio'),'ToolTip':tr('Otwórz panel: model → styl → rzuty → arkusz → opracuj'),'Pixmap':str(Path(__file__).with_name('ikona.svg'))}
    def IsActive(self): return True
    def Activated(self): pokaz()
