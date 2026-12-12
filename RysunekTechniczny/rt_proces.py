"""Końcowy etap wspólnego procesu. Logika niezależna od interfejsu i CAD.
Nie utożsamia propozycji ani sukcesu transakcji z kompletnością wykonawczą.
"""
from dataclasses import dataclass
from typing import Optional
from collections import defaultdict
from math import isfinite

TRYBY = {'auto': 'Automatyczny', 'polauto': 'Półautomatyczny', 'reczny': 'Ręczny'}


@dataclass(frozen=True)
class Wynik:
    zaplanowane: int
    potwierdzone_nowe: int
    pozostale: Optional[int]
    raport: str
    przerwano: bool = False
    klucze: tuple = ()
    inwentarz: tuple = ()
    widoki: tuple = ()


    def dane(self):
        """Wartości dla paska diagnostyki, bez parsowania raportu tekstowego."""
        stan='niepotwierdzony' if self.pozostale is None else ('przerwano' if self.przerwano else 'do_kontroli')
        return dict(stan=stan,zaplanowane=self.zaplanowane,potwierdzone_nowe=self.potwierdzone_nowe,
                    pozostale=self.pozostale,przerwano=self.przerwano,raport=self.raport)


def wybor_z_danych(plan,propo,wybor):
    """Indeksy ważne tylko podczas jednego wyboru. Nie serializujemy uchwytów CAD.
    Funkcja wyboru zwraca iterable indeksów lub None (anulowanie).
    """
    pozycje=[dict(indeks=i,widok=k.widok,wartosc=k.wartosc,opis=plan[4][k][2]) for i,k in enumerate(propo)]
    indeksy=wybor(pozycje)
    if indeksy is None: return None
    indeksy=list(indeksy)
    if any(type(i) is not int or not 0<=i<len(propo) for i in indeksy) or len(set(indeksy))!=len(indeksy):
        raise ValueError('Nieprawidłowy wybór propozycji wymiarów.')
    return {propo[i].klucz for i in indeksy}


def klucze_planu(plan):
    return set(plan[1]) | {k.klucz for k in plan[2]}


def utracone_dane(inwentarz,widoki,plan):
    # Zniknięcie ostrzeżenia po udanym odczycie widoku jest poprawą,
    # nie utratą cechy. Zniknięcie samego widoku pozostaje błędem.
    return ({k for k in inwentarz if k[0]!='kontrola_widoku'}-klucze_planu(plan),
            set(widoki)-set(plan[0]))


def sprawdzone_wybrane(plan):
    """Tylko aktualni kandydaci o spójnych wartościach. Zgodność klucza
    nie zastępuje członkostwa w aktualnym planie ani potwierdzenia widoku.
    """
    wid, _, kand, wybrane, _, _ = plan
    grupy=defaultdict(list)
    for k in kand: grupy[k.klucz].append(k)
    wynik={}
    for kl,w in wybrane.items():
        ks=grupy[kl]
        if not kl or w not in ks or w.klucz!=kl or getattr(w,'widok',None) not in wid or w.stan not in ('potwierdzony','propozycja') or not getattr(w,'refs',()): continue
        try:
            if any(k.stan not in ('potwierdzony','propozycja') or type(k.wartosc) not in (int,float) or not isfinite(k.wartosc) or k.wartosc<=0 for k in ks): continue
            if max(k.wartosc for k in ks)-min(k.wartosc for k in ks)>1e-6: continue
        except (OverflowError,TypeError,ValueError): continue
        wynik[kl]=w
    return wynik


def podsumuj(plan):
    _, inw, _, _, _, _ = plan
    klucze = klucze_planu(plan)
    wybrane=sprawdzone_wybrane(plan)
    pokryte = {k for k, v in wybrane.items() if v.stan == 'potwierdzony' and k in inw and k[0]!='kontrola_widoku'}
    from rt_plan_calego import pokrycie_polozen
    pokryte.update(k for k,s in pokrycie_polozen(inw,wybrane).items() if s=='potwierdzony')
    return len(klucze - pokryte), pokryte


def zakoncz(odczytaj, wykonaj, podpis, raportuj, wybierz=None, podpis_modelu=None):
    """Wybór opcjonalny: None oznacza wszystkie bezkonfliktowe propozycje.
    Po akceptacji odczytujemy plan ponownie, a po zapisie ponawiamy kontrolę.
    Nie wycofujemy udanych niezależnych transakcji po błędzie kolejnego widoku.
    """
    migawka=podpis_modelu() if podpis_modelu is not None else None
    def sprawdz_model():
        if podpis_modelu is not None and podpis_modelu()!=migawka:
            raise ValueError("Źródła lub widoki zmieniły się podczas opracowania.")
    przed = odczytaj(); sprawdz_model()
    inwentarz=tuple(sorted(klucze_planu(przed),key=repr)); widoki=tuple(sorted(przed[0]))
    propo = [p for p in sprawdzone_wybrane(przed).values() if p.stan == 'propozycja']
    dostepne = {p.klucz for p in propo}
    wybrane = dostepne if wybierz is None else wybierz(przed, propo)
    sprawdz_model()
    if wybrane is None:
        return Wynik(0, 0, podsumuj(przed)[0], 'Anulowano wymiarowanie; utworzone arkusze zachowano.\n'+raportuj(przed), True, inwentarz=inwentarz,widoki=widoki)
    wybrane = set(wybrane)
    if not wybrane <= dostepne:
        raise ValueError('Wybrano nieaktualną propozycję.')
    if not wybrane:
        return Wynik(0, 0, podsumuj(przed)[0], raportuj(przed), inwentarz=inwentarz,widoki=widoki)
    nowy = odczytaj(); sprawdz_model()
    if set(przed[0])!=set(nowy[0]) or klucze_planu(przed)!=klucze_planu(nowy) or podpis(przed[3], przed[4]) != podpis(nowy[3], nowy[4]):
        raise ValueError('Plan zmienił się przed wykonaniem. Nie dodano wymiarów.')
    bezpieczne=sprawdzone_wybrane(nowy)
    if any(k not in bezpieczne or bezpieczne[k].stan!='propozycja' or bezpieczne[k]!=przed[3][k] for k in wybrane):
        raise ValueError('Wybrany wymiar utracił dowód przed wykonaniem.')
    try:
        log = wykonaj(nowy[0], [p for k,p in bezpieczne.items() if k in wybrane], nowy[4])
    except Exception as e:
        return Wynik(len(wybrane),0,None,'Przerwano wykonanie; możliwe wcześniejsze zatwierdzone transakcje: '+str(e),True,tuple(sorted(wybrane,key=repr)),inwentarz,widoki)
    try:
        sprawdz_model(); po = odczytaj(); sprawdz_model()
    except Exception as e:
        return Wynik(len(wybrane), 0, None, '\n'.join(log)+'\nNie potwierdzono wyniku po zapisie: '+str(e), True, tuple(sorted(wybrane,key=repr)), inwentarz, widoki)
    pozostale, pokryte = podsumuj(po)
    utracone,brak_widokow=utracone_dane(inwentarz,widoki,po)
    if utracone or brak_widokow:
        return Wynik(len(wybrane),len(wybrane & pokryte),None,'\n'.join(log)+'\nUtracono pozycje inwentarza: '+repr(sorted(utracone,key=repr))+'; widoki: '+repr(sorted(brak_widokow))+'\n'+raportuj(po),True,tuple(sorted(wybrane,key=repr)),inwentarz,widoki)
    ile = len(wybrane & pokryte)
    return Wynik(len(wybrane), ile, pozostale, '\n'.join(log)+'\n\n'+raportuj(po), False, tuple(sorted(wybrane,key=repr)), inwentarz, widoki)
