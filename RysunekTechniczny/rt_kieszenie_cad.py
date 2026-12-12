"""Odczyt i objętościowy dowód kieszeni w BREP FreeCAD, bez zmian dokumentu."""
from math import isfinite
import FreeCAD as App
import Part
from rt_kieszenie import rozpoznaj
from rt_przejscia_cad import odczytaj_przejscia


def odczytaj_kieszenie(shape, sciany=None):
    if not shape.isValid() or len(shape.Solids)!=1:
        raise ValueError('Kieszenie wymagają pojedynczej poprawnej bryły.')
    bb=shape.optimalBoundingBox(False,False)
    granice=((bb.XMin,bb.YMin,bb.ZMin),(bb.XMax,bb.YMax,bb.ZMax))
    def objetosc(lo,hi):
        dl=[b-a for a,b in zip(lo,hi)]
        if min(dl)<=0: raise ValueError('Nieprawidłowa próbka BREP.')
        wsp=shape.common(Part.makeBox(*dl,App.Vector(*lo)))
        if wsp.isNull(): return 0.
        if not wsp.isValid() or not isfinite(wsp.Volume): raise ValueError('Nieprawidłowe przecięcie BREP.')
        return abs(float(wsp.Volume))
    def dowod(lo,hi,i,znak):
        # Pustka w całym prostopadłościanie; następnie cienka warstwa
        # materiału bezpośrednio za dnem. Nie rozszerzamy tolerancji wymiaru.
        if objetosc(lo,hi)>1e-10: return False
        a=list(lo); b=list(hi); eps=min(.001,(hi[i]-lo[i])*.01)
        if znak==1: a[i]=lo[i]-eps; b[i]=lo[i]
        else: a[i]=hi[i]; b[i]=hi[i]+eps
        ocz=(b[0]-a[0])*(b[1]-a[1])*(b[2]-a[2])
        return abs(objetosc(a,b)-ocz)<=max(1e-10,ocz*1e-6)
    return rozpoznaj(odczytaj_przejscia(shape) if sciany is None else sciany,granice,dowod)
