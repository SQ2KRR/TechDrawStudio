"""Kontrakt kreatora rysunku niezależny od Qt i FreeCAD.
Identyfikatory są trwałe, etykiety interfejsu nie są danymi sterującymi.
Wersja kontraktu 1 jest lokalna dla Rysunku Technicznego, nie dla całego STUDIO.
"""
from dataclasses import dataclass, asdict
from typing import Optional
from rt_dobor_widokow import uzupelnienia, opis
from rt_panel_model import planuj, podglad
from rt_style import PROFILE
from rt_szablony import TABLICZKI

WERSJA_KONTRAKTU = 1
ORIENTACJE = dict(aktualny='Aktualny widok', plaszczyzna='Zaznaczona płaszczyzna',
                  przod='Przód', tyl='Tył', lewo='Lewo', prawo='Prawo', gora='Góra', dol='Dół')
PRZEKROJE = {'brak': None, 'pionowy': 'Pionowy', 'poziomy': 'Poziomy'}

ZAKRESY = {'skala_procent':(10,500,'%'), 'rezerwa_mm':(14,40,'mm'),
           'odstep_mm':(22,70,'mm'), 'ciecie_procent':(1,99,'%')}
OPCJE = {'orientacja':tuple(ORIENTACJE), 'format':('Auto','A4','A3'), 'styl':tuple(PROFILE),
         'tabliczka':tuple(TABLICZKI), 'tryb_skali':('zalecana','wypelnienie','reczna'), 'przekroj':tuple(PRZEKROJE)}
PRZELACZNIKI = ('pion','lewy','gora','ukryte','gabaryty','auto_papier')


@dataclass(frozen=True)
class Ustawienia:
    orientacja: str = 'aktualny'
    format: str = 'Auto'
    pion: bool = False
    styl: str = 'iso'
    tabliczka: str = 'standard'
    tryb_skali: str = 'zalecana'
    skala_procent: int = 100
    rezerwa_mm: int = 22  # 14 mm mieściło jeden pas wymiarów; reszta trafiała „bez miejsca”
    odstep_mm: int = 22
    lewy: bool = True
    gora: bool = True
    przekroj: str = 'brak'
    ciecie_procent: int = 50
    ukryte: bool = False
    gabaryty: bool = True
    auto_papier: bool = False

    def __post_init__(self):
        for nazwa,opcje in OPCJE.items():
            v=getattr(self,nazwa)
            if not isinstance(v,str) or v not in opcje: raise ValueError('Nieznana opcja kreatora: '+repr(v))
        for nazwa,(a,b,_) in ZAKRESY.items():
            v=getattr(self,nazwa)
            if type(v) is not int or not a<=v<=b: raise ValueError('Parametr kreatora poza zakresem: '+nazwa)
        if any(type(getattr(self,nazwa)) is not bool for nazwa in PRZELACZNIKI):
            raise ValueError('Przełączniki wymagają wartości logicznej.')

    def parametry(self):
        return dict(tryb=ORIENTACJE[self.orientacja], format_arkusza=self.format,
                    lewy=self.lewy,gora=self.gora,przekroj=PRZEKROJE[self.przekroj],ukryte=self.ukryte,
                    procent=self.ciecie_procent,styl=self.styl,pion=self.pion,auto_wymiary=self.gabaryty,
                    skala=self.skala_procent/100 if self.tryb_skali=='reczna' else None,
                    zwarty=True,wypelnij=self.tryb_skali=='wypelnienie',rezerwa=self.rezerwa_mm,
                    odstep_min=self.odstep_mm,tabliczka=self.tabliczka)

    def parametry_automatu(self):
        """Polityka doboru widoków i czytelności, niezależna od transportu."""
        return dict(self.parametry(),preferuj_mniejszy=False,zachowaj_trzy_rzuty=True)

    def dane(self):
        return {'wersja': WERSJA_KONTRAKTU, 'ustawienia': asdict(self)}

    @classmethod
    def odczytaj(cls, dane):
        if not isinstance(dane,dict) or set(dane)!={'wersja','ustawienia'} or type(dane['wersja']) is not int or dane['wersja']!=WERSJA_KONTRAKTU or not isinstance(dane['ustawienia'],dict):
            raise ValueError('Nieobsługiwana wersja ustawień kreatora.')
        if set(dane['ustawienia'])!=set(cls.__dataclass_fields__): raise ValueError('Niepełne lub nieznane pola ustawień kreatora.')
        return cls(**dane['ustawienia'])


def kontrakt():
    """Opis pól dla wspólnych kontrolek; tłumaczenia należą do interfejsu."""
    u=Ustawienia(); pola={}
    for nazwa,opcje in OPCJE.items(): pola[nazwa]=dict(typ='wybor',opcje=list(opcje),domyslna=getattr(u,nazwa))
    for nazwa,(a,b,j) in ZAKRESY.items(): pola[nazwa]=dict(typ='liczba_calkowita',min=a,max=b,krok=1,jednostka=j,domyslna=getattr(u,nazwa))
    for nazwa in PRZELACZNIKI: pola[nazwa]=dict(typ='logiczny',domyslna=getattr(u,nazwa))
    return dict(wersja=WERSJA_KONTRAKTU,pola=pola)


@dataclass(frozen=True)
class Decyzje:
    proponowane_rzuty: bool = True
    # None: ręczne cięcie z ustawień; indeks jest ważny tylko dla tej analizy.
    indeks_ciecia: Optional[int] = None
    ciecia_na_glownym: bool = False
    szczegoly: bool = False
    arkusze_uzupelniajace: bool = False
    trzy_rzuty: bool = False

    def __post_init__(self):
        if any(type(v) is not bool for v in (self.proponowane_rzuty,self.ciecia_na_glownym,self.szczegoly,self.arkusze_uzupelniajace,self.trzy_rzuty)):
            raise ValueError('Nieprawidłowe decyzje kreatora.')
        if self.indeks_ciecia is not None and (type(self.indeks_ciecia) is not int or self.indeks_ciecia<0):
            raise ValueError('Nieprawidłowy indeks cięcia.')


def decyzje_auto(pl, szczegolowe=False):
    # Domyślnie jeden arkusz z przekrojem podstawowym. Rozbudowa tylko na żądanie.
    return Decyzje(True,0 if pl['ciecia'] else None,
                   bool(pl['ciecia']) and szczegolowe, szczegolowe, szczegolowe)


def zastosuj_decyzje(pl,p0,d):
    """Wspólny plan wykonania i podglądu; nie zmieniamy przekazanego planu."""
    if not isinstance(d,Decyzje): raise ValueError('Wymagane decyzje kreatora.')
    p=dict(pl['parametry'])
    if not d.proponowane_rzuty:
        p.update({k:p0[k] for k in ('lewy','gora','format_arkusza','pion')})
    if d.trzy_rzuty:
        p.update(lewy=True, gora=True, wypelnij=p['skala'] is None)
    indeks_ciecia = d.indeks_ciecia
    if indeks_ciecia is None and d.trzy_rzuty and p0['przekroj'] and p0['procent'] == 50:
        # Domyślne położenie może przejść przez oś otworu. Zachowujemy
        # wybrany kierunek cięcia, chyba że rozpoznano dominujący kanał.
        indeks_ciecia = next((i for i, c in enumerate(pl['ciecia'])
                             if pl.get('kanal_osiowy') or c.rodzaj == p0['przekroj']), None)
    if indeks_ciecia is None:
        p.update(przekroj=p0['przekroj'],procent=p0['procent'])
        pierwsze=next((c for c in pl['ciecia'] if c.rodzaj==p['przekroj'] and abs(c.procent-p['procent'])<=1e-10),None)
    else:
        if indeks_ciecia>=len(pl['ciecia']): raise ValueError('Nieaktualna propozycja cięcia.')
        pierwsze=pl['ciecia'][indeks_ciecia]
        p.update(przekroj=pierwsze.rodzaj,procent=pierwsze.procent)
    # Obliczamy układ ponownie, ponieważ użytkownik może odrzucić propozycję.
    u=planuj(pl['rozmiary'],p)
    # Dodatkowe arkusze dziedziczą rzeczywisty wybór formatu głównego.
    p['format_arkusza']=u['format']
    return dict(pl,parametry=p,uklad=u),pierwsze


def podglad_decyzji(pl,p0,d,wyglad=None):
    p,c=zastosuj_decyzje(pl,p0,d)
    uz,brak=uzupelnienia(p,c,8 if d.arkusze_uzupelniajace and not d.trzy_rzuty else 0)
    return dict(wersja=WERSJA_KONTRAKTU,format=p['uklad']['format'],skala=p['uklad']['skala'],
                svg=podglad(p['rozmiary'],p['parametry'],p['uklad'],wyglad),
                dodatkowe_arkusze=len(uz),niepokryte_ciecia=len(brak),rodzaj_podgladu='obwiednie')


def opis_analizy(pl):
    """Dane dla dowolnego panelu; nie przekazuje obiektów CAD ani Qt."""
    return dict(wersja=WERSJA_KONTRAKTU,opis=opis(pl),format=pl['uklad']['format'],
                skala=pl['uklad']['skala'],rozmiary_mm=list(pl['rozmiary']),
                osie=[list(v) for v in pl['osie']],obrotowa=pl['obrotowa'],
                ciecia=[dict(indeks=i,rodzaj=c.rodzaj,procent=c.procent,liczba_cech=len(c.cechy)) for i,c in enumerate(pl['ciecia'])],
                brak_wlotow=len(pl['brak']),brak_ciec=len(pl['brak_ciec']))
