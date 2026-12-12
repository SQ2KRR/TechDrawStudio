"""Rejestracja dwóch autorskich krojów w obrębie procesu FreeCAD."""
from pathlib import Path
RODZINY = {
    'STUDIO Kreslarskie 1931': 'STUDIOKreslarskie1931.ttf',
    'STUDIO Kreslarskie Proste': 'STUDIOKreslarskieProste.ttf',
}
RODZINY.update({'STUDIO Codex Pioro': 'STUDIOCodexPioro.ttf', 'STUDIO Patent Figura': 'STUDIOPatentFigura.ttf', 'STUDIO Patent Pioro': 'STUDIOPatentPioro.ttf', 'STUDIO Kreslarskie Tusz': 'STUDIOKreslarskieTusz.ttf', 'STUDIO Kreslarskie Grafit': 'STUDIOKreslarskieGrafit.ttf', 'STUDIO Patent Odnosnik': 'STUDIOPatentOdnosnik.ttf', 'STUDIO Patent Etykieta': 'STUDIOPatentEtykieta.ttf', 'STUDIO Patent Druk Proba': 'STUDIOPatentDrukProba.ttf'})
_ID = {}

def rejestruj():
    from PySide import QtGui
    if QtGui.QGuiApplication.instance() is None:
        raise RuntimeError('Brak sesji graficznej Qt.')
    katalog=Path(__file__).with_name('fonty_historyczne')
    brakujace = []
    for rodzina,nazwa in RODZINY.items():
        if rodzina in _ID:
            continue
        plik=katalog/nazwa
        if not plik.is_file():
            brakujace.append(nazwa)
            continue  # Plansze wektorowe nie wymagają tych plików.
        ident=QtGui.QFontDatabase.addApplicationFont(str(plik))
        if ident<0 or rodzina not in QtGui.QFontDatabase.applicationFontFamilies(ident):
            raise RuntimeError('Qt nie rozpoznał kroju '+rodzina)
        _ID[rodzina]=ident
    if brakujace:
        import FreeCAD as App
        App.Console.PrintWarning('TechDraw Studio: opcjonalne lokalne kroje niezarejestrowane: '+', '.join(brakujace)+'\n')
    return tuple(_ID)
