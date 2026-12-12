"""Współrzędne papieru i sceny, niezależne od Qt.
QGSPage od FreeCAD 1.1.3 ma obszar sceny większy od papieru.
Nie traktujemy otaczającego arkusz obszaru roboczego jako miejsca na wymiary.
"""
from math import isfinite, isclose


def prostokat_papieru(scena, w, h, rez):
    """Zwraca (x, y, szerokość, wysokość) w jednostkach sceny.
    Dopuszczamy jedynie dwa zweryfikowane układy: ścisły prostokąt
    papieru i scenę rozszerzoną o jedną stronę w każdym kierunku.
    """
    if len(scena)!=4 or not all(isfinite(v) for v in (*scena,w,h,rez)) or min(w,h,rez)<=0:
        raise ValueError('Nieprawidłowa geometria sceny arkusza.')
    x,y,a,b=(v/rez for v in scena)
    def zgodne(q,p):
        return all(isclose(v,k,rel_tol=0,abs_tol=.1) for v,k in zip(q,p))
    if zgodne((a,b),(w,h)):
        return tuple(scena)
    # QGSPage::matchSceneRectToTemplate, QGISVGTemplate::drawPageRectangle
    # (FreeCAD 1.1.3, 145529fe741292ff0b3977a01195bf0247425794).
    if zgodne((x,y,a,b),(-w,-2*h,3*w,3*h)):
        return (0.,-h*rez,w*rez,h*rez)
    raise ValueError('Niepotwierdzony układ sceny i papieru.')
