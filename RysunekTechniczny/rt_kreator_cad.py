"""Usługa kreatora CAD, bez własnych okien i odczytywania widżetów.
Wywoływać wyłącznie w głównym wątku FreeCAD. Operacje natywne mogą wymagać GUI.
"""
from dataclasses import dataclass
from hashlib import sha256
from copy import deepcopy
import FreeCAD as App
from rt_bryla import ksztalt_globalny, ten_sam
from rt_kreator import Ustawienia, zastosuj_decyzje, opis_analizy, podglad_decyzji
from rt_dobor_widokow import uzupelnienia
from rt_dane_tabliczki import nazwa_rysunku


@dataclass(frozen=True)
class Analiza:
    podpis: tuple
    ustawienia: Ustawienia
    _plan: dict
    raport: str

    def __post_init__(self):
        object.__setattr__(self,'_plan',deepcopy(self._plan))

    @property
    def plan(self):
        return deepcopy(self._plan)

    def dane(self):
        return dict(opis_analizy(self._plan),raport=self.raport)

    def podglad(self,decyzje,wyglad=None):
        return podglad_decyzji(self._plan,self.ustawienia.parametry(),decyzje,wyglad)


@dataclass(frozen=True)
class WynikArkuszy:
    strony: tuple  # natywne uchwyty, tylko dla adaptera w głównym wątku
    operacje: tuple
    bledy: tuple
    brak_ciec: tuple

    def dane(self):
        return dict(strony=[p.Name for p in self.strony],operacje=list(self.operacje),
                    bledy=list(self.bledy),brak_ciec=len(self.brak_ciec))

    def opis(self):
        from rt_jezyk import tr
        s=tr('Liczba utworzonych arkuszy')+f' — {len(self.strony)}. '+tr('Sprawdź widoczność, wymiary, przekroje i dane wykonawcze.')
        if self.operacje: s+=' Widoki uzupełniające: '+'; '.join(self.operacje)
        if self.bledy: s+=' Nieukończone operacje: '+'; '.join(self.bledy)
        if self.brak_ciec: s+=f' Pozostałe zespoły wymagające sprawdzenia cięć: {len(self.brak_ciec)}.'
        return s


def _dokument_zrodel(obs):
    doc = App.ActiveDocument
    if not obs or doc is None or len({o.Name for o in obs}) != len(obs):
        raise ValueError('Wybierz różne źródła jednego aktywnego dokumentu.')
    for o in obs:
        if o.Document.Name != doc.Name or not ten_sam(doc.getObject(o.Name), o):
            raise ValueError('Źródło nie należy już do aktywnego dokumentu: '+o.Name)
    return doc


def _obiekty_zrodel(obs):
    """Źródła i ich zależności w kolejności pozwalającej wskazać konkretną operację."""
    wynik = {}
    for o in obs:
        for q in (o, *o.OutListRecursive):
            wynik.setdefault((q.Document.Name, q.Name), q)
    return wynik.values()


def _sprawdz_stan_zrodla(o):
    stan = tuple(o.State)
    opis = f'{o.Label} ({o.Name}), stan FreeCAD: {", ".join(stan)}'
    if any(t in stan for t in ('Invalid', 'Error')):
        szczegoly = o.getStatusString() if hasattr(o, 'getStatusString') else ''
        raise ValueError(f'Błąd źródła rysunku: {opis}'+(f'. {szczegoly}' if szczegoly else ''))
    if 'Touched' in stan:
        raise ValueError(f'Źródło nadal wymaga przeliczenia: {opis}. Sprawdź operację źródłową i jej zależności.')


def _przelicz_zrodla_przed_analiza(obs):
    """Przelicz zaległe operacje FreeCAD przed pierwszym podpisem geometrii.

    Późniejsze kontrole podpisu nie przeliczają modelu. Zmiana po analizie
    wymaga nowego planu i nie może zostać zaakceptowana w tle.
    """
    doc = _dokument_zrodel(obs)
    if any('Touched' in o.State for o in _obiekty_zrodel(obs)):
        doc.recompute()


def migawka_zrodla(obs):
    """Jeden odczyt kształtu na źródło; podpis tej samej kopii BREP."""
    doc=_dokument_zrodel(obs)
    wynik=[]; ksztalty={}; brepy={}
    for o in _obiekty_zrodel(obs):
        _sprawdz_stan_zrodla(o)
    for o in obs:
        s=ksztalt_globalny(o); dane=s.exportBrepToString()
        if isinstance(dane,str): dane=dane.encode('utf-8')
        if not isinstance(dane,bytes) or not dane: raise ValueError('Nie potwierdzono BREP: '+o.Name)
        wynik.append((o.Name,sha256(dane).hexdigest())); ksztalty[o.Name]=s; brepy[o.Name]=dane
    return (doc.Name,tuple(wynik)),ksztalty,brepy


def podpis_zrodla(obs):
    return migawka_zrodla(obs)[0]


def sprawdz_zrodla(obs,analiza):
    if podpis_zrodla(obs)!=analiza.podpis: raise ValueError('Model zmienił się od analizy. Ponów plan rysunku.')


def analizuj_model(obs,ustawienia,pelny_raport=True):
    from rt_analiza_brep import analizuj
    if not isinstance(ustawienia,Ustawienia): raise ValueError('Nieprawidłowe ustawienia kreatora.')
    obs=tuple(obs)
    _przelicz_zrodla_przed_analiza(obs)
    podpis,ksztalty,_=migawka_zrodla(obs)
    pl,tresc=analizuj(ksztalty,ustawienia,pelny_raport)
    a=Analiza(podpis,ustawienia,pl,tresc); sprawdz_zrodla(obs,a)
    return a


def utworz_arkusze(obs,analiza,decyzje,dane,wyglad=None,*,izometria=False,zglos_uwage=None):
    """Wykonanie zaakceptowanego planu; zachowuje udane transakcje częściowe.
    Brak weryfikacji źródła blokuje dalsze działania, a nie kasuje arkuszy.
    """
    from rt_polecenia import utworz
    from rt_szczegoly_model import symbol
    from rt_szablony import pola_stylu
    POLA=pola_stylu(analiza.ustawienia.styl)
    from rt_wyglad import Wyglad
    if not isinstance(dane,dict) or any(k not in POLA or k in ('Skala','Format','Arkusz') or not isinstance(v,str) for k,v in dane.items()):
        raise ValueError('Nieprawidłowe dane tabliczki.')
    if wyglad is not None and (not isinstance(wyglad,Wyglad) or wyglad.styl!=analiza.ustawienia.styl): raise ValueError('Niezgodny profil wyglądu.')
    obs=tuple(obs); sprawdz_zrodla(obs,analiza)
    pl,pierwsze=zastosuj_decyzje(analiza.plan,analiza.ustawienia.parametry(),decyzje)
    n,x=pl['osie']; p=dict(pl['parametry'],osie_wlasne=(n,x)); doc=App.ActiveDocument
    from rt_numeracja import numer_do_rysunku
    from rt_polecenia import USTAWIENIA
    dane=dict(dane, Numer=numer_do_rysunku(App.ParamGet(USTAWIENIA),dane.get('Numer')))
    page=utworz(list(obs),dane=dane,**({'zglos_uwage':zglos_uwage} if zglos_uwage is not None else {}),metoda=wyglad.metoda if wyglad else 'E',**p); strony=[page]; bledy=[]; operacje=[]; wykonane=[]
    def gotowe():
        sprawdz_zrodla(obs,analiza)
    if izometria and not decyzje.trzy_rzuty:
        try:
            from rt_izometria_cad import utworz_izometrie
            gotowe(); front=next(g.Anchor for g in page.Views if g.TypeId=='TechDraw::DrawProjGroup')
            v=utworz_izometrie(front); operacje.append(v.Label)
        except Exception as e: bledy.append('Izometria: '+str(e))
    if not decyzje.trzy_rzuty and (decyzje.ciecia_na_glownym or decyzje.szczegoly):
        try:
            from rt_dodatkowe_cad import czekaj_na_arkusz, przekroje, szczegoly, wykonaj_przekroje, wykonaj_szczegoly
            front=next(g.Anchor for g in page.Views if g.TypeId=='TechDraw::DrawProjGroup')
            czekaj_na_arkusz(front); gotowe()
            if decyzje.ciecia_na_glownym:
                pc,bc=przekroje(front); gotowe(); operacje.extend(wykonaj_przekroje(front,pc,wykonane))
            if decyzje.szczegoly:
                czekaj_na_arkusz(front); gotowe()
                ps,bs=szczegoly(front); gotowe(); operacje.extend(wykonaj_szczegoly(front,ps))
                if bs: operacje.append(f'Szczegóły bez miejsca lub poza zakresem: {len(bs)}.')
        except Exception as e: bledy.append('Widoki na głównym arkuszu: '+str(e))
    pokryte={k for cut in wykonane for k in cut.cechy}
    uz,_=uzupelnienia(pl,pierwsze,8 if decyzje.arkusze_uzupelniajace and not decyzje.trzy_rzuty else 0,pokryte)
    oznaczenia=[str(getattr(q,'SectionSymbol','')) for q in page.Views]+[str(getattr(q,'Reference','')) for q in page.Views]
    for cut,param,_ in uz:
        try:
            gotowe(); nazwa=symbol(oznaczenia); oznaczenia.append(nazwa)
            kolejny=utworz(list(obs),dane=dane,numeruj=False,**({'zglos_uwage':zglos_uwage} if zglos_uwage is not None else {}),**dict(param,osie_wlasne=(n,x),symbol_przekroju=nazwa,metoda=wyglad.metoda if wyglad else 'E')); strony.append(kolejny)
            pokryte.update(cut.cechy); kolejny.Label=f'Przekrój uzupełniający {nazwa} – {nazwa_rysunku(obs,dane.get("Nazwa"))}'
        except Exception as e:
            bledy.append('Arkusz uzupełniający: '+str(e)); break
    brak=set(pl['wymagane_ciecia'])-set(pierwsze.cechy if pierwsze else ())-pokryte
    if len(strony)>1:
        try:
            gotowe(); doc.openTransaction('Numeracja arkuszy rysunku')
            try:
                for strona_i,strona in enumerate(strony,1):
                    pola=dict(strona.Template.EditableTexts)
                    if 'Arkusz' in pola: pola['Arkusz']=f'{strona_i}/{len(strony)}'; strona.Template.EditableTexts=pola
                doc.recompute(); doc.commitTransaction()
            except Exception:
                doc.abortTransaction(); raise
        except Exception as e: bledy.append('Nie zaktualizowano numeracji: '+str(e))
    if wyglad is not None:
        from rt_wyglad_cad import zastosuj_wyglad
        for strona in strony:
            try: gotowe(); zastosuj_wyglad(strona,wyglad)
            except Exception as e: bledy.append(strona.Label+': wygląd — '+str(e))
    return WynikArkuszy(tuple(strony),tuple(operacje),tuple(bledy),tuple(sorted(brak)))
