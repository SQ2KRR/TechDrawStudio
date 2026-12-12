import FreeCADGui as Gui
from rt_jezyk import tr


class RysunekTechnicznyWorkbench(Gui.Workbench):
    MenuText = tr('Rysunek techniczny')
    ToolTip = tr('Automatyczne rysunki wykonawcze na natywnym TechDraw')

    def __init__(self):
        # InitGui.py jest wykonywany bez __file__; ścieżkę bierzemy z lekkiego modułu dodatku.
        import os
        import rt_uklad
        self.__class__.Icon = os.path.join(os.path.dirname(rt_uklad.__file__), 'ikona.svg')

    def Initialize(self):
        import FreeCADGui as Gui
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


# Zarejestruj zasoby przed utworzeniem panelu i otwarciem arkuszy.
try:
    from rt_kreslarskie_1931 import rejestruj
    rejestruj()
except Exception as e:
    import FreeCAD as App
    App.Console.PrintWarning('Brak pisma kreślarskiego STUDIO: '+str(e)+'\n')

Gui.addWorkbench(RysunekTechnicznyWorkbench())
