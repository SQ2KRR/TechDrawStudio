"""Zachowawcza ocena korekty układu całego arkusza, bez zależności CAD."""
from rt_audyt_ukladu import audyt, WymiarArkusza, przesun_wymiar
from rt_plan_wymiarow import obszar_napisu
from rt_kolizje_linii import przebieg

PARY = frozenset(('widok_widok','napis_napis','linia_napis','nakladanie','przeciecie'))


def podziel(raport):
    istotne=set(); pomocnicze=set()
    for kod,a,b in raport['kolizje']:
        kl=(kod,*sorted((a,b))) if kod in PARY else (kod,a,b)
        (pomocnicze if kod=='przeciecie' else istotne).add(kl)
    return istotne,pomocnicze


def poprawa(przed,po):
    """Nie wymieniamy jednej istotnej kolizji na inną ani nie tracimy dowodów.
    Dopuszczamy nowe zwykłe przecięcie linii, tylko jeśli usunięto istotną
    kolizję; ostateczna kontrola rzeczywistego renderu pozostaje niezbędna.
    """
    if any(przed[k]!=po[k] for k in ('liczba_widokow','liczba_wymiarow')): return False
    if not set(po['bez_linii'])<=set(przed['bez_linii']): return False
    a,b=podziel(przed); c,d=podziel(po)
    return c<a or (c==a and d<b)


def symuluj(dane,widok,xy_widoku,wpisy,polozenia):
    """Zmienia położenie tekstu oraz ponownie oblicza linie z nieruchomych
    punktów pomiarowych; nigdy nie przesuwa całych linii razem z tekstem.
    """
    g,t,ww,dd=dane
    if set(wpisy)!=set(polozenia) or not set(wpisy)<= {d.nazwa for d in dd if d.widok==widok}:
        raise ValueError('Niepotwierdzony zakres korekty wymiarów.')
    nowe=[]
    for d in dd:
        if d.nazwa not in wpisy: nowe.append(d); continue
        w=wpisy[d.nazwa]; p=polozenia[d.nazwa]
        if w.klucz!=d.nazwa: raise ValueError('Niezgodny identyfikator wymiaru.')
        nowe.append(przesun_wymiar(WymiarArkusza(d.nazwa,widok,obszar_napisu(w,p),przebieg(w,p)),xy_widoku))
    return audyt(g,t,ww,nowe)
