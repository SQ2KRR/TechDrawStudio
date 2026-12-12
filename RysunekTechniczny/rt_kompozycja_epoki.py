"""Układ ilustracji według obwiedni rzeczywistych rzutów, w mm papieru.
Nie zmienia proporcji figur i nie nadaje planszy podziałki wykonawczej.
"""
from math import isfinite
from functools import lru_cache


@lru_cache(maxsize=12)
def _podzialy(n):
    if n == 0:
        return ((),)
    return tuple((k,)+p for k in range(1,min(3,n)+1) for p in _podzialy(n-k))


def _rozmiar(r, komorka, marg, podpis):
    _,_,w,h=komorka
    if w<=2*marg or h<=2*marg+podpis:
        return (0.,0.)
    skala=min((w-2*marg)/r[0],(h-2*marg-podpis)/r[1])
    return r[0]*skala,r[1]*skala


def _ocena(rozmiary, komorki, marg, podpis):
    wymiary=[_rozmiar(r,k,marg,podpis) for r,k in zip(rozmiary,komorki,strict=True)]
    dl=[max(r) for r in wymiary]
    if not min(dl): return float('-inf')
    # Uwzględniamy także bardzo wydłużone rzuty, a nie tylko pole prostokąta.
    return sum(a*b for a,b in wymiary)+.24*sum(d*d for d in dl)+.6*len(dl)*min(dl)**2


def _rzedy(rozmiary, obszar, gap, marg, podpis):
    x,y,w,h=obszar
    najlepszy=None; ocena=float('-inf')
    for podzial in _podzialy(len(rozmiary)):
        nr=len(podzial)
        wolna_h=h-gap*(nr-1)-nr*(2*marg+podpis)
        if wolna_h<=0: continue
        grupy=[]; i=0
        for k in podzial:
            # Ograniczenie wpływu skrajnych proporcji dotyczy wyłącznie miejsca,
            # nie geometrii. Zapewnia przestrzeń na podpis także przy wąskim rzucie.
            aspekty=[max(.4,min(3.5,a/b)) for a,b in rozmiary[i:i+k]]
            wolna_w=w-gap*(k-1)-2*marg*k
            if wolna_w<=0: break
            grupy.append((aspekty,wolna_w,wolna_w/sum(aspekty))); i+=k
        if len(grupy)!=nr: continue
        # Wiersze o różnych proporcjach otrzymują różną wysokość.
        suma=sum(g[2] for g in grupy); yy=y; komorki=[]
        for asp,ww,hh in grupy:
            ch=2*marg+podpis+wolna_h*hh/suma; xx=x
            for a in asp:
                cw=2*marg+ww*a/sum(asp)
                komorki.append((xx,yy,cw,ch)); xx+=cw+gap
            yy+=ch+gap
        wynik=_ocena(rozmiary,komorki,marg,podpis)
        if wynik>ocena: najlepszy,ocena=tuple(komorki),wynik
    if najlepszy is None: raise ValueError('Za mało miejsca na figury i ich podpisy.')
    return najlepszy,ocena


def kompozycja(rozmiary, obszar, gap, marg, podpis, styl, glowna=False):
    """Kolejność figur pozostaje bez zmian. Leonardo ma studium dominujące.
    Patent: rzędy dopasowane do proporcji, bez wymuszania identycznych pól.
    """
    if not 1<=len(rozmiary)<=12 or styl not in ('leonardo','tesla','1989'):
        raise ValueError('Nieprawidłowa kompozycja planszy.')
    if any(len(r)!=2 or not all(isfinite(a) and a>0 for a in r) for r in rozmiary):
        raise ValueError('Nieprawidłowa obwiednia figury.')
    if not all(isfinite(a) for a in (*obszar,gap,marg,podpis)) or min(obszar[2:])<=0 or min(gap,marg,podpis)<0:
        raise ValueError('Nieprawidłowy obszar kompozycji.')
    if styl!='leonardo' or not glowna or len(rozmiary)==1:
        return _rzedy(rozmiary,obszar,gap,marg,podpis)[0]
    x,y,w,h=obszar; najlepszy=None; najlepsza_ocena=float('-inf')
    # Dominujące studium po lewej lub nad szczegółami, również na A4 pionowym.
    for poziomo in (True,False):
        for udzial in (.48,.55,.62,.68):
            if poziomo:
                d=(w-gap)*udzial; a=(x,y,d,h); b=(x+d+gap,y,w-gap-d,h)
            else:
                d=(h-gap)*udzial; a=(x,y,w,d); b=(x,y+d+gap,w,h-gap-d)
            try: reszta,_=_rzedy(rozmiary[1:],b,gap,marg,podpis)
            except ValueError: continue
            k=(a,)+reszta; wy=_rozmiar(rozmiary[0],a,marg,podpis)
            if not min(wy): continue
            # Dajemy głównej figurze większą rangę, bez pomniejszania wszystkich
            # innych kosztem czytelności. Nie wymuszamy dominacji długiego cienkiego rzutu.
            dl=max(wy); inne=max(max(_rozmiar(r,c,marg,podpis)) for r,c in zip(rozmiary[1:],reszta))
            bonus=dl*dl*(.65 if dl>=1.15*inne else .15)
            ocena=_ocena(rozmiary,k,marg,podpis)+bonus
            if ocena>najlepsza_ocena: najlepszy,najlepsza_ocena=k,ocena
    return najlepszy if najlepszy is not None else _rzedy(rozmiary,obszar,gap,marg,podpis)[0]


# Wspólny warsztat 0.8: jedna skala graficzna, ale różne pola podpisów.
# Stare API kompozycja zachowano dla zgodności z wcześniejszymi narzędziami.
MIN_PODPIS_MM = 18.0


def _limit_szerokosci(rozmiary, szer, marg, minimum):
    """Największa skala przy minimalnej szerokości każdego pola podpisu."""
    if len(rozmiary)*minimum > szer+1e-9:
        return 0.
    maksimum=(szer-2*marg*len(rozmiary))/sum(a for a,_ in rozmiary)
    if maksimum<=0: return 0.
    def zajete(s): return sum(max(minimum,a*s+2*marg) for a,_ in rozmiary)
    if zajete(maksimum)<=szer+1e-9: return maksimum
    lo,hi=0.,maksimum
    # Monotoniczny problem jednowymiarowy; liczba kroków jest ograniczona.
    for _ in range(35):
        s=(lo+hi)/2
        if zajete(s)<=szer: lo=s
        else: hi=s
    return lo


def _rzedy_wspolne(rozmiary, obszar, gap, marg, podpis):
    x,y,w,h=obszar
    minimum=2*marg+MIN_PODPIS_MM
    najlepszy=None
    # Te same ograniczenia i kolejność co w dotychczasowym rendererze.
    for podzial in _podzialy(len(rozmiary)):
        nr=len(podzial); wolna_h=h-gap*(nr-1)-nr*(2*marg+podpis)
        if wolna_h<=0: continue
        grupy=[]; i=0
        for k in podzial:
            r=rozmiary[i:i+k]; i+=k
            wolna_w=w-gap*(k-1)
            s=_limit_szerokosci(r,wolna_w,marg,minimum)
            if s<=0: break
            grupy.append((r,wolna_w,max(b for _,b in r),s))
        if len(grupy)!=nr: continue
        skala=min(wolna_h/sum(g[2] for g in grupy),*(g[3] for g in grupy))
        if not isfinite(skala) or skala<=0: continue
        if najlepszy is not None and skala<=najlepszy[1]: continue
        # Wolne miejsce rozszerza pola podpisów, nie powiększa samych figur.
        pozostala_h=max(0.,wolna_h-skala*sum(g[2] for g in grupy)); yy=y; komorki=[]
        for r,ww,hh,_ in grupy:
            wysokosc=hh*skala+2*marg+podpis+pozostala_h/nr
            szerokosci=[max(minimum,a*skala+2*marg) for a,_ in r]
            dodatek=max(0.,ww-sum(szerokosci))/len(r); xx=x
            for cw in szerokosci:
                cw+=dodatek; komorki.append((xx,yy,cw,wysokosc)); xx+=cw+gap
            yy+=wysokosc+gap
        najlepszy=(tuple(komorki),skala)
    if najlepszy is None: raise ValueError('Za mało miejsca na figury i ich podpisy; wybierz większy arkusz lub mniej rzutów.')
    return najlepszy


def kompozycja_wspolna(rozmiary, obszar, gap, marg, podpis, styl, glowna=False):
    """Komórki i jeden współczynnik mm papieru/mm modelu dla 1–12 figur.

    Nie nadaje skali wykonawczej. Ograniczenia opisu i nagłówka ustala renderer.
    Dominujące pole szkicownika jest preferencją, nie niezależnym powiększeniem.
    """
    if not 1<=len(rozmiary)<=12 or styl not in ('leonardo','edison','tesla','1989'):
        raise ValueError('Nieprawidłowa kompozycja planszy.')
    if any(len(r)!=2 or not all(isfinite(a) and a>0 for a in r) for r in rozmiary):
        raise ValueError('Nieprawidłowa obwiednia figury.')
    if len(obszar)!=4 or not all(isfinite(a) for a in (*obszar,gap,marg,podpis)) or min(obszar[2:])<=0 or min(gap,marg,podpis)<0:
        raise ValueError('Nieprawidłowy obszar kompozycji.')
    baza=_rzedy_wspolne(rozmiary,obszar,gap,marg,podpis)
    if len(rozmiary)==1 or (styl!='edison' and (styl not in ('leonardo','tesla') or not glowna)): return baza
    x,y,w,h=obszar; kand=[]
    for poziomo in ((False,) if styl=='edison' else (True,False)):
        for udzial in (.48,.60,.68):
            if poziomo:
                d=(w-gap)*udzial; a=(x,y,d,h); b=(x+d+gap,y,w-gap-d,h)
            else:
                d=(h-gap)*udzial; a=(x,y,w,d); b=(x,y+d+gap,w,h-gap-d)
            if a[2]<2*marg+MIN_PODPIS_MM or a[3]<=2*marg+podpis: continue
            try: reszta,s1=_rzedy_wspolne(rozmiary[1:],b,gap,marg,podpis)
            except ValueError: continue
            s0=min((a[2]-2*marg)/rozmiary[0][0],(a[3]-2*marg-podpis)/rozmiary[0][1])
            s=min(s0,s1)
            if s>0: kand.append(((a,)+reszta,s))
    najlepsza=max([baza,*kand],key=lambda k:k[1])
    preferowane=[k for k in kand if k[1]>=najlepsza[1]*.82]
    return max(preferowane,key=lambda k:k[1]) if preferowane else najlepsza


def kompozycja_studiow(rozmiary, role, obszar, gap, marg, podpis, styl):
    """Kompozycja semantyczna: wybór pola głównego bez zmiany numeracji figur.

    Role pochodzą z CAD, nie z etykiet. Wszystkie rzuty pozostają w tej samej
    skali. Preferencja kompozycyjna nie może kosztować ponad 10% skali.
    """
    if len(role)!=len(rozmiary) or any(r not in ('rzut','izometria','przekroj','szczegol') for r in role):
        raise ValueError('Nieprawidłowe role figur.')
    if styl not in ('leonardo','tesla','edison'):
        raise ValueError('Nieznany profil studium.')
    baza=kompozycja_wspolna(rozmiary,obszar,gap,marg,podpis,'1989')
    kolejnosc=('przekroj','rzut','izometria','szczegol') if styl=='edison' else ('izometria','rzut','przekroj','szczegol')
    i=max(range(len(role)),key=lambda j:(-kolejnosc.index(role[j]),rozmiary[j][0]*rozmiary[j][1],-j))
    if len(role)==1:
        return baza[0],baza[1],i
    x,y,w,h=obszar
    pozostale=[j for j in range(len(role)) if j!=i]
    # Kolejność pozostałych figur pozostaje taka, jaką wybrał użytkownik.
    r=[rozmiary[j] for j in pozostale]; a0,b0=rozmiary[i]
    # Gdy podział na główne pole i szczegóły zabrałby za dużo miejsca,
    # także zwykły układ rzędowy może rozpocząć się od figury głównej.
    alternatywa=None
    if i:
        try:
            kk,ss=_rzedy_wspolne([rozmiary[i],*r],obszar,gap,marg,podpis)
            pola=[None]*len(role); pola[i]=kk[0]
            for j,p in zip(pozostale,kk[1:],strict=True): pola[j]=p
            alternatywa=(tuple(pola),ss)
        except ValueError:
            pass
    kandydaci=[]
    for poziomo in (True,False):
        for udzial in (.38,.46,.54,.62):
            if poziomo:
                d=(w-gap)*udzial; a=(x,y,d,h); b=(x+d+gap,y,w-gap-d,h)
            else:
                d=(h-gap)*udzial; a=(x,y,w,d); b=(x,y+d+gap,w,h-gap-d)
            if a[2]<2*marg+MIN_PODPIS_MM or a[3]<=2*marg+podpis: continue
            try: reszta,s1=_rzedy_wspolne(r,b,gap,marg,podpis)
            except ValueError: continue
            s=min(s1,(a[2]-2*marg)/a0,(a[3]-2*marg-podpis)/b0)
            if s<=0: continue
            k=[None]*len(role); k[i]=a
            for j,p in zip(pozostale,reszta,strict=True): k[j]=p
            # Edison preferuje główny przekrój u góry; Tesla i Leonardo
            # pole z lewej. Geometria i czytelność mają pierwszeństwo.
            preferowana=(not poziomo) if styl=='edison' else poziomo
            kandydaci.append((tuple(k),s,preferowana,udzial))
    najlepsza=max([baza[1],alternatywa[1] if alternatywa else 0.,*(k[1] for k in kandydaci)])
    dobre=[k for k in kandydaci if k[1]>=.90*najlepsza]
    if dobre:
        k=max(dobre,key=lambda k:(k[2],k[1],-abs(k[3]-.46)))
        return k[0],k[1],i
    if alternatywa and alternatywa[1]>=.90*najlepsza:
        return alternatywa[0],alternatywa[1],i
    return baza[0],baza[1],i
