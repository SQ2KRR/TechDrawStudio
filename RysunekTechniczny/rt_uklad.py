"""Rozmieszczenie obwiedni w milimetrach arkusza; bez zależności od FreeCAD."""
from math import isfinite
# Skale zalecane w PN-EN ISO 5455, od największej.
SKALE = (20, 10, 5, 2, 1, .5, .2, .1, .05, .02, .01, .005, .002, .001)
FORMATY = {'A4': (297,210), 'A3': (420,297)}
from rt_gost_pl import MARGINESY, SZEROKOSC, WYSOKOSC
from rt_lwow_1931 import MARGINESY as MARGINESY_LWOW, SKALE_1931, SZEROKOSC as LWOW_W, WYSOKOSC as LWOW_H
STYLE = {'lwow1931': MARGINESY_LWOW, 'gost': MARGINESY, 'warsztat':(5,5,5,5), 'iso':(20,10,10,10), 'lwow':(5,5,5,5), '1955':(5,5,5,5), '1980':(5,5,5,5), 'leonardo':(5,5,5,5), 'tesla':(5,5,5,5)}
TAB_H = 34
TAB_W = 180
ODSTEP = 30
REZERWA = 17


def rozmiar_tabliczki(styl):
    """Jedno źródło rezerwy dla wszystkich algorytmów rozmieszczenia."""
    if styl == 'lwow1931': return (LWOW_W, LWOW_H)
    return (SZEROKOSC, WYSOKOSC) if styl == 'gost' else (TAB_W, TAB_H)


def skale_stylu(styl):
    return SKALE_1931 if styl == 'lwow1931' else SKALE


def tabliczka_arkusza(styl, w, h):
    l,r,t,b = STYLE[styl]
    tw,th = rozmiar_tabliczki(styl)
    return (w-r-tw,w-r,b,b+th)
# Z przekrojem gabaryty idą za oznaczenie linii cięcia, więc potrzeba więcej miejsca.
REZERWA_PRZEKROJ = 22


def opis_skali(s):
    """Zapis skali w tabliczce: 2:1, 1:1, 1:5."""
    if s >= 1:
        return f'{round(s, 6):g}:1'
    return f'1:{round(1 / s, 6):g}'


def skala_z_opisu(tekst):
    a, b = (float(x.strip().replace(',', '.')) for x in tekst.split(':'))
    if not all(isfinite(v) and v > 0 for v in (a,b)):
        raise ValueError('Podziałka musi zawierać dwie dodatnie liczby, np. 2:1.')
    return a / b


def uklad(szer, wys, gleb, lewy, gora, przekroj, format_arkusza, styl='warsztat', pion=False, skala=None):
    if not all(isfinite(v) and v >= 0 for v in (szer,wys,gleb)) or max(szer,wys,gleb)<=0:
        raise ValueError('Nieprawidłowe rozmiary modelu.')
    l,p,t,b=STYLE[styl]
    formaty=['A4','A3'] if format_arkusza=='Auto' else [format_arkusza]
    skale = skale_stylu(styl) if skala is None else (skala,)
    # Preferujemy A4, jeżeli mieści rysunek w skali naturalnej lub większej.
    kandydaci=[]
    for nazwa in formaty:
        a,c=FORMATY[nazwa]; a,c=(c,a) if pion else (a,c)
        for s in skale:
            dx,dy,dz=szer*s,wys*s,gleb*s
            odstep=ODSTEP; rezerwa=REZERWA_PRZEKROJ if przekroj else REZERWA
            # Kolumny mają wspólne osie, rzędy są wyrównane do przodu.
            prawa=max(dz if lewy else 0, (dz if przekroj=='Pionowy' else dx) if przekroj else 0)
            dol=max(dz if gora else 0, (dy if przekroj=='Pionowy' else dz) if przekroj else 0)
            cw=dx+(odstep+prawa if lewy or przekroj else 0)
            ch=dy+(odstep+dol if gora or przekroj else 0)
            wolna_w=a-l-p-2*rezerwa
            wolna_h=c-t-b-rozmiar_tabliczki(styl)[1]-2*rezerwa
            if cw<=wolna_w and ch<=wolna_h:
                x=l+rezerwa+(wolna_w-cw)/2+dx/2
                y=c-t-rezerwa-(wolna_h-ch)/2-dy/2
                # Natywna dystrybucja ustala położenia rzutów; przekrój ma osobny rząd.
                sx=x+dx/2+odstep+prawa/2
                sy=y-dy/2-odstep-dol/2
                kandydaci.append(dict(format=nazwa,skala=s,x=x,y=y,odstep=odstep,sx=sx,sy=sy,
                    szerokosc=a,wysokosc=c,styl=styl,pion=pion))
                break
    if not kandydaci:
        if skala is not None:
            raise ValueError(f'W skali {opis_skali(skala)} model nie mieści się na arkuszu '
                             f'{"/".join(formaty)}. Wybierz mniejszą skalę, większy format lub „Auto”.')
        raise ValueError('Model nie mieści się na obsługiwanych arkuszach.')
    naturalne=[k for k in kandydaci if k['skala']>=1]
    return naturalne[0] if naturalne else max(kandydaci,key=lambda k:k['skala'])

# Nowy układ zwarty: odstępy wynikają z dostępnego miejsca, a nie z jednej stałej.
# Rozmiary rezerwy to ustawienia warsztatowe, nie wymagania normy.
TRYBY_SKALI = ('Auto – podziałki zalecane', 'Auto – wypełnij arkusz', 'Ręczna')


def uklad_zwarty(szer, wys, gleb, lewy, gora, przekroj, format_arkusza,
                 styl='warsztat', pion=False, skala=None, wypelnij=False,
                 rezerwa=14.0, odstep_min=22.0, preferuj_mniejszy=True):
    """Rozmieść trzy rzuty i opcjonalny przekrój w układzie pierwszego kąta.

    Skala swobodna jest jawnie nienormatywna. Rezerwa dotyczy obrysu,
    nie pełnego obszaru późniejszych wymiarów i napisów.
    """
    if not all(isfinite(v) and v >= 0 for v in (szer,wys,gleb)) or max(szer,wys,gleb)<=0:
        raise ValueError('Nieprawidłowe rozmiary modelu.')
    if not all(isfinite(v) and v >= 0 for v in (rezerwa,odstep_min)):
        raise ValueError('Nieprawidłowe odstępy.')
    if skala is not None and (not isfinite(skala) or skala<=0):
        raise ValueError('Skala musi być dodatnia.')
    l,p,t,b=STYLE[styl]
    formaty=['A4','A3'] if format_arkusza=='Auto' else [format_arkusza]
    if przekroj and not lewy and not gora:
        return _para_przekroju(szer,wys,gleb,przekroj,formaty,styl,pion,skala,wypelnij,rezerwa,odstep_min,preferuj_mniejszy)
    prawa=max(gleb if lewy else 0, (gleb if przekroj=='Pionowy' else szer) if przekroj else 0)
    dol=max(gleb if gora else 0, (wys if przekroj=='Pionowy' else gleb) if przekroj else 0)
    kol=bool(lewy or przekroj); rzad=bool(gora or przekroj)
    kandydaci=[]
    for nazwa in formaty:
        a,c=FORMATY[nazwa]; a,c=(c,a) if pion else (a,c)
        wolna_w=a-l-p-2*rezerwa; wolna_h=c-t-b-rozmiar_tabliczki(styl)[1]-2*rezerwa
        mw=szer+prawa; mh=wys+dol
        limit=min((wolna_w-odstep_min*kol)/mw if mw else float('inf'),
                  (wolna_h-odstep_min*rzad)/mh if mh else float('inf'))
        if limit<=0: continue
        if skala is not None: s=skala
        elif wypelnij: s=min(20, int(limit*1000)/1000)
        else: s=next((x for x in skale_stylu(styl) if x<=limit+1e-9),0)
        if s<=0 or s>limit+1e-9: continue
        dx,dy,dz=szer*s,wys*s,gleb*s
        # Niewykorzystany obszar zwiększa odstęp między rzutami, ale nie rozrzuca ich po arkuszu.
        luz_x=wolna_w-mw*s-odstep_min*kol; luz_y=wolna_h-mh*s-odstep_min*rzad
        ox=odstep_min+min(28,max(0,luz_x)*0.45) if kol else 0
        oy=odstep_min+min(28,max(0,luz_y)*0.45) if rzad else 0
        cw=mw*s+ox; ch=mh*s+oy
        # Wolna przestrzeń po obu stronach pozwala utrzymać zwarty blok.
        przesuniecie=(wolna_w-cw)/2
        x=l+rezerwa+przesuniecie+dx/2
        y=c-t-rezerwa-(wolna_h-ch)/2-dy/2
        sx=x+dx/2+ox+prawa*s/2
        sy=y-dy/2-oy-dol*s/2
        # Wypełnienie oznacza prostokąt zespołu rzutów, nie udział czarnych linii.
        kandydaci.append(dict(format=nazwa,skala=s,x=x,y=y,odstep=odstep_min,
             odstep_x=ox or odstep_min,odstep_y=oy or odstep_min,sx=sx,sy=sy,
             szerokosc=a,wysokosc=c,styl=styl,pion=pion,
             wypelnienie=(cw*ch)/(wolna_w*wolna_h), limit=limit))
    if not kandydaci:
        raise ValueError('Rysunek nie mieści się przy wybranej skali i rezerwie. Zmień skalę, format lub odstępy.')
    if skala is not None:
        return kandydaci[0]
    if preferuj_mniejszy:
        naturalne=[k for k in kandydaci if k['skala']>=1]
        if naturalne: return naturalne[0]
    return max(kandydaci,key=lambda k:k['skala'])



def _para_przekroju(w,h,d,przekroj,formaty,styl,pion,skala,wypelnij,rezerwa,odstep,preferuj_mniejszy):
    """Sam rzut odniesienia i przekrój: sąsiednia kolumna albo rząd zamiast
    marnowania dwóch pustych pól na przekątnej. Niezależne położenie przekroju.

    Przy tej samej podziałce przekrój stoi w rzucie: cięcie pionowe obok rzutu,
    poziome pod nim — wtedy krawędzie obu rysunków leżą w jednej linii. Odstęp
    mieści strzałkę z literą cięcia i pas wymiarów przekroju.
    """
    sw,sh=(d,h) if przekroj=='Pionowy' else (w,d)
    odstep=max(odstep,rezerwa+12)
    w_rzucie=przekroj=='Pionowy'
    l,p,t,b=STYLE[styl]; kand=[]
    for f in formaty:
        W,H=FORMATY[f]; W,H=(H,W) if pion else (W,H)
        aw=W-l-p-2*rezerwa; ah=H-t-b-rozmiar_tabliczki(styl)[1]-2*rezerwa
        if aw<=0 or ah<=0: continue
        for poziomo in (True,False):
            mw,mh=(w+sw,max(h,sh)) if poziomo else (max(w,sw),h+sh)
            ox,oy=(odstep,0) if poziomo else (0,odstep)
            limit=min((aw-ox)/mw if mw else float('inf'),(ah-oy)/mh if mh else float('inf'))
            if limit<=0: continue
            if skala is not None: s=skala
            elif wypelnij: s=min(20,int(limit*1000)/1000)
            else: s=next((x for x in skale_stylu(styl) if x<=limit+1e-9),0)
            if s<=0 or s>limit+1e-9: continue
            cw,ch=mw*s+ox,mh*s+oy
            cx=l+rezerwa+aw/2; cy=b+rozmiar_tabliczki(styl)[1]+rezerwa+ah/2
            if poziomo: x,y=cx-cw/2+w*s/2,cy; sx,sy=cx+cw/2-sw*s/2,cy
            else: x,y=cx,cy+ch/2-h*s/2; sx,sy=cx,cy-ch/2+sh*s/2
            kand.append(dict(format=f,skala=s,x=x,y=y,sx=sx,sy=sy,odstep=odstep,
                odstep_x=odstep,odstep_y=odstep,szerokosc=W,wysokosc=H,styl=styl,pion=pion,
                wypelnienie=cw*ch/(aw*ah),limit=limit,w_rzucie=poziomo==w_rzucie))
    if not kand: raise ValueError('Rzut i przekrój nie mieszczą się przy wybranej skali i rezerwie.')
    ocena=lambda k:(k['skala'],k['w_rzucie'],k['limit'])
    if skala is not None:
        # Przy stałej podziałce bierzemy najmniejszy arkusz, na którym
        # mieszczą się wyrównane widoki. Dopiero potem dopuszczamy inny układ.
        wyrownane = [k for k in kand if k['w_rzucie']]
        return (wyrownane or kand)[0]
    if preferuj_mniejszy:
        for f in formaty:
            pas=[k for k in kand if k['format']==f and k['skala']>=1]
            if pas: return max(pas,key=ocena)
    return max(kand,key=ocena)


def polozenia_rzutow(plan, rozmiary, metoda='E'):
    """Współrzędne względne grupy w mm papieru, bez powtórnego skalowania."""
    from rt_rzutowanie import znak
    w,h,d=rozmiary; s=plan['skala']; k=znak(metoda)
    return {'Front':(0.,0.),
            'Left':(k*((w+d)*s/2+plan.get('odstep_x',plan['odstep'])),0.),
            'Top':(0.,-k*((h+d)*s/2+plan.get('odstep_y',plan['odstep'])))}
