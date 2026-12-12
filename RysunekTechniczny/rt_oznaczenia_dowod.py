"""Dowód zwartego oznaczenia w rzucie, niezależny od renderera.
Współrzędne w mm modelu. Adapter CAD musi potwierdzić pochodzenie punktów
z BREP/HLR i aktualność referencji, a następnie sprawdzić natywny wymiar.
Nie ustalamy baz funkcjonalnych, orientacji technologicznej ani tolerancji.
"""
from dataclasses import dataclass
from math import atan2, degrees, dist, isfinite, pi, sin, tau
import re
from rt_oznaczenia import liczba

TOL_POZ = 1e-4  # mm: dopasowanie geometrii, nie tolerancja wykonawcza
TOL_WART = 1e-6  # mm: zgodność wartości liczbowej
MAX_OTWOROW = 512


@dataclass(frozen=True)
class DowodOznaczenia:
    rodzaj: str
    typ: str
    refs: tuple[str, str]
    wartosc: float  # rzeczywista wartość natywnego pomiaru, nie PCD z cięciwy
    sufiks: str
    pcd: bool = False  # tylko rzeczywista średnica rozstawu
    osie: tuple = ()  # wszystkie potwierdzone środki i średnice w mm modelu
    obwody: tuple = ()  # odniesienia pełnych okręgów HLR, dodawane przez plan

    def napis(self):
        return ('Ø' if self.pcd or self.rodzaj=='srednica_przekroju' else '') + liczba(self.wartosc) + self.sufiks


def _liczba(v):
    try:
        return type(v) in (float, int) and isfinite(v)
    except OverflowError:
        return False


def _punkt(p):
    return isinstance(p, (list, tuple)) and len(p) == 2 and all(_liczba(x) for x in p)


def _refs(rr):
    return (isinstance(rr, tuple) and len(rr) == 2 and rr[0] != rr[1]
            and all(isinstance(r, str) and r for r in rr))


def faza45(a, b, refs, wartosc_x, wartosc_y, refs_y):
    """Dwie rzeczywiste prostopadłe składowe tej samej potwierdzonej fazy.
    Brak dowodu którejkolwiek składowej odrzuca złożenie. Rozpoznanie samej
    fazy (a nie dowolnej przekątnej) należy do wcześniejszego etapu BREP.
    """
    if not (_punkt(a) and _punkt(b) and _refs(refs)
            and _refs(refs_y) and set(refs)==set(refs_y)
            and _liczba(wartosc_x) and _liczba(wartosc_y)):
        raise ValueError('Niepełny dowód składowych fazy.')
    dx, dy = abs(b[0]-a[0]), abs(b[1]-a[1])
    if min(dx, dy, wartosc_x, wartosc_y) <= TOL_POZ or max(
            abs(dx-dy), abs(dx-wartosc_x), abs(dy-wartosc_y), abs(wartosc_x-wartosc_y)) > TOL_WART or abs(degrees(atan2(dy,dx))-45)>1e-6:
        raise ValueError('Nie potwierdzono symetrycznej fazy 45°.')
    return DowodOznaczenia('faza45', 'DistanceX', refs, wartosc_x, ' × 45°')


def rozstaw_kolowy(srodek, srednica, srednica_otworu, osie, refs, wartosc):
    """Wszystkie osie grupy w jednym rzucie: (referencja, punkt, średnica).
    PCD parzysty: para przeciwległa; nieparzysty: para sąsiednia i cięciwa.
    Wynik dotyczy rozstawu, nie położenia ani orientacji grupy w części.
    """
    if not (_punkt(srodek) and _refs(refs) and all(_liczba(v) and v>TOL_POZ
            for v in (srednica, srednica_otworu, wartosc))):
        raise ValueError('Niepełny dowód rozstawu.')
    osie = tuple(osie)
    n = len(osie)
    if not 3 <= n <= MAX_OTWOROW:
        raise ValueError('Nieobsługiwana liczba osi rozstawu.')
    mapa = {}
    katy = []
    r = srednica/2
    krok = tau/n
    cieciwa = srednica*sin(pi/n)
    if srednica_otworu >= cieciwa-TOL_POZ:
        raise ValueError('Nie potwierdzono rozłączności otworów.')
    for ref, p, d in osie:
        if (not isinstance(ref, str) or not ref or ref in mapa or not _punkt(p)
                or not _liczba(d) or abs(d-srednica_otworu)>TOL_WART
                or abs(dist(p,srodek)-r)>TOL_POZ):
            raise ValueError('Niepotwierdzona oś lub średnica otworu.')
        mapa[ref] = p
        katy.append(atan2(p[1]-srodek[1],p[0]-srodek[0]) % tau)
    katy.sort()
    # Odchylenie po łuku w mm, także dla przedziału przez 0°.
    odstepy = [b-a for a,b in zip(katy,katy[1:]+[katy[0]+tau])]
    if any(abs(a-krok)*r>TOL_POZ for a in odstepy):
        raise ValueError('Nie potwierdzono regularnego podziału kątowego.')
    if not all(ref in mapa for ref in refs):
        raise ValueError('Referencje nie należą do grupy.')
    ocz = cieciwa if n%2 else srednica
    if abs(dist(mapa[refs[0]],mapa[refs[1]])-ocz)>TOL_POZ or abs(wartosc-ocz)>TOL_WART:
        raise ValueError('Para osi nie dowodzi deklarowanego rozstawu.')
    suf = (' (cięciwa); PCD Ø'+liczba(srednica) if n%2 else ' PCD')
    suf += f'; {n} × Ø{liczba(srednica_otworu)}; co {liczba(360/n)}°'
    return DowodOznaczenia('rozstaw', 'Distance', refs, wartosc, suf, n%2==0,
        tuple(sorted((ref,tuple(p),d) for ref,p,d in osie)))


def zgodny_natywny(dowod, typ, refs, wartosc, tekst, *, arbitrary):
    """Niezależna kontrola odczytu wartości i napisu po utworzeniu wymiaru.
    Brak odpowiedzi natywnego renderera lub różnica skutkują odrzuceniem.
    Nie zastępuje walidacji źródła, bieżącej geometrii i transakcji CAD.
    """
    if (not isinstance(dowod, DowodOznaczenia) or arbitrary is not False
            or typ != dowod.typ or not _refs(refs) or set(refs)!=set(dowod.refs)
            or not _liczba(wartosc) or wartosc<=0 or abs(wartosc-dowod.wartosc)>TOL_WART
            or not isinstance(tekst,str) or not tekst.strip().endswith(dowod.sufiks)):
        return False
    poczatek=tekst.strip()[:-len(dowod.sufiks)].strip() if dowod.sufiks else tekst.strip()
    prefiks=r'[Ø⌀ø]\s*' if dowod.pcd or dowod.rodzaj=='srednica_przekroju' else ''
    dop=re.fullmatch(prefiks+r'([+]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?)\s*(?:mm)?',poczatek)
    if dop is None:
        return False
    liczba_napisu=float(dop[1].replace(',','.'))
    return isfinite(liczba_napisu) and abs(liczba_napisu-wartosc)<=TOL_WART


def format_zwarty(dowod):
    """Zachowuje natywne pole liczbowe i jednostki dotychczasowego formattera."""
    from rt_format_wymiaru import format_liczbowy
    if dowod.rodzaj=='srednica_przekroju':
        if dowod.typ not in ('DistanceX','DistanceY') or dowod.sufiks or dowod.pcd: raise ValueError('Niezgodny dowód średnicy przekroju.')
        return format_liczbowy(dowod.wartosc,'Diameter')
    napis,fmt=format_liczbowy(dowod.wartosc,dowod.typ,dowod.pcd)
    if dowod.pcd:
        napis,fmt=napis[:-4],fmt[:-4]
    return napis+dowod.sufiks,fmt+dowod.sufiks


def czy_zwarty(fmt):
    return isinstance(fmt,str) and (('PCD' in fmt and ';' in fmt) or fmt.strip().endswith('× 45°'))


def sprawdz_zwarty(dowod, typ, refs, wartosc, fmt, tekst, *, arbitrary):
    if not isinstance(dowod,DowodOznaczenia) or fmt!=format_zwarty(dowod)[1]:
        return False
    return zgodny_natywny(dowod,typ,refs,wartosc,tekst,arbitrary=arbitrary)


def bez_tolerancji(d):
    """Nie przykrywamy świadomie zmodyfikowanych wymiarów użytkownika."""
    try:
        return (not any(bool(getattr(d,n,False)) for n in ('Arbitrary','ArbitraryTolerances','TheoreticalExact',
                    'ShowSupplementary','Inverted','RTGwint','RTGwintPomiar','RTGabaryt'))
                and all(abs(float(getattr(d,n,0)))<=1e-12 for n in ('OverTolerance','UnderTolerance')))
    except (TypeError,ValueError,OverflowError):
        return False
