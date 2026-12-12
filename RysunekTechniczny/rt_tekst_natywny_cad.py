"""Odczyt dwóch reprezentacji wymiaru, bez ingerencji w preferencje FreeCAD.

FreeCAD 1.1.3, commit 145529fe741292ff0b3977a01195bf0247425794:
DrawViewDimensionPy::getText używa Format::UNALTERED (Quantity),
QGIViewDimension używa Format::FORMATTED (FormatSpec). Niezależny eksport
PDF potwierdził różnicę. Dla innych kompilacji porównujemy wyłącznie niezależny odczyt Quantity;
nie stanowi to potwierdzenia renderera graficznego.
"""
from math import isfinite
from rt_format_wymiaru import zgodnosc_formatu, zgodny_napis

BUILD_QUANTITY = '145529fe741292ff0b3977a01195bf0247425794'


def jednostka_odczytu(raw, typ):
    if typ not in ('Distance','DistanceX','DistanceY','Diameter','Radius') or not isfinite(raw) or raw<=0: return None
    try:
        import FreeCAD as App
        napis,skala,jednostka=App.Units.Quantity(f'{raw:.17g} mm').getUserPreferred()
        if skala!=1. or jednostka!='mm' or not isinstance(napis,str): return None
        # Dokładny odczyt nie potrzebuje dodatkowej informacji w rewizji.
        return None if zgodny_napis(napis,'Distance',raw) else napis
    except (ImportError,AttributeError,TypeError,ValueError,RuntimeError,OverflowError):
        return None


def zwykly(d,typ,wartosc,pcd=False):
    raw=abs(float(d.getRawValue()))
    return zgodnosc_formatu(d.getText(),str(d.FormatSpec),raw,
        lambda t:zgodny_napis(t,typ,wartosc,pcd),kat=typ=='Angle3Pt',
        jednostka=jednostka_odczytu(raw,typ))


def zwarty(d,dowod,refs):
    from rt_oznaczenia_dowod import sprawdz_zwarty
    typ=str(d.Type); raw=abs(float(d.getRawValue())); fmt=str(d.FormatSpec)
    return zgodnosc_formatu(d.getText(),fmt,raw,
        lambda t:sprawdz_zwarty(dowod,typ,refs,raw,fmt,t,arbitrary=bool(d.Arbitrary)),
        jednostka=jednostka_odczytu(raw,typ))
