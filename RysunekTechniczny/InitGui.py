import FreeCADGui as Gui


class RysunekTechnicznyWorkbench(Gui.Workbench):
    # Aby środowisko pojawiło się na liście także przy usterce zasobów,
    # na etapie rejestracji potrzebne są jedynie FreeCADGui i biblioteka standardowa.
    MenuText = 'TechDraw Studio'
    ToolTip = 'Automatyczne rysunki wykonawcze na natywnym TechDraw'
    WersjaStudio = '1.0.10'

    def __init__(self):
        # FreeCAD kompiluje InitGui.py z pełną ścieżką. Globalne __file__
        # nie jest gwarantowane, a przy starcie z makra wskazuje inny plik.
        import os
        plik = type(self).__init__.__code__.co_filename
        self.katalog_studio = os.path.dirname(os.path.abspath(plik))
        type(self).Icon = os.path.join(self.katalog_studio, 'ikona.svg')

    def Initialize(self):
        import FreeCADGui as Gui
        import os
        import sys
        # Przy ręcznym uruchomieniu katalog dodatku może jeszcze nie
        # występować na liście ścieżek Pythona.
        klucz = os.path.normcase(os.path.realpath(self.katalog_studio))
        if not any(os.path.normcase(os.path.realpath(p)) == klucz for p in sys.path if isinstance(p, str)):
            sys.path.insert(0, self.katalog_studio)
        from rt_jezyk import tr
        from rt_informacje import PolecenieInformacji
        import rt_polecenia
        polecenia = rt_polecenia.rejestruj()
        from rt_panel_model import GRUPY, NATYWNE_WYMIARY
        from rt_bezpieczny_wymiar import rejestruj_natywne
        rejestruj_natywne(NATYWNE_WYMIARY)
        skroty=['RT_Nowy','RT_Gabaryty','RT_Okregi','RT_Wskaznik','RT_RozmiescArkusz','RT_Kontrola']
        try:
            import rt_panel
            Gui.addCommand('RT_Panel',rt_panel.PoleceniePanelu())
            skroty.insert(0,'RT_Panel')
            self.appendMenu(tr('Rysunek techniczny'),['RT_Panel'])
        except Exception as e:
            import FreeCAD as App
            App.Console.PrintWarning('Panel niedostępny; zachowano klasyczne polecenia: '+str(e)+'\n')
            skroty=polecenia
        Gui.addCommand('RT_Informacje', PolecenieInformacji())
        self.appendMenu(tr('Rysunek techniczny'), ['RT_Informacje'])
        self.appendToolbar(tr('Rysunek techniczny'),skroty)
        dostepne=set(polecenia) | set(Gui.listCommands())
        for nazwa,grupa in GRUPY:
            ids=[i for i,_ in grupa if i in dostepne]
            if ids: self.appendMenu([tr('Rysunek techniczny'),tr(nazwa)],ids)

    def Activated(self):
        try:
            import rt_panel
            rt_panel.pokaz()
        except Exception as e:
            import FreeCAD as App
            App.Console.PrintWarning('Nie otwarto panelu; użyj menu Rysunek techniczny: '+str(e)+'\n')

    def Deactivated(self):
        # Tryb Ø/R wskazaniem nie może zostać aktywny po zmianie środowiska pracy.
        import rt_wskaznik
        rt_wskaznik.zakoncz()
        import sys
        panel=sys.modules.get('rt_panel')
        if panel is not None: panel.ukryj()

    def GetClassName(self):
        return 'Gui::PythonWorkbench'


# W starszej wersji błędy zależności mogły zatrzymać wykonanie przed tym krokiem.
Gui.addWorkbench(RysunekTechnicznyWorkbench())

# Pisma są używane również przy otwieraniu istniejących arkuszy.
try:
    from rt_kreslarskie_1931 import rejestruj
    rejestruj()
except Exception as e:
    import FreeCAD as App
    App.Console.PrintWarning('Brak pisma kreślarskiego STUDIO: '+str(e)+'\n')
