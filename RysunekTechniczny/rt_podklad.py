"""Siatki w milimetrach fizycznego arkusza, bez zależności Qt i CAD."""
from math import ceil, floor, sqrt
SIATKI={'brak':'Bez siatki','5':'Kratka 5 × 5 mm','10':'Kratka 10 × 10 mm','1':'Papier milimetrowy','punkty':'Punkty co 5 mm','izo':'Siatka izometryczna'}

def svg_siatki(w,h,typ,marginesy,tabliczka,barwy=None):
    if typ not in SIATKI: raise ValueError('Nieznana siatka.')
    if typ=='brak': return ''
    l,r,t,b=marginesy; x=w-r; y=h-b; tw,th=tabliczka
    # Zostaw białą tabliczkę i nie prowadź siatki przez marginesy.
    u=ustawienia_papieru(barwy) if barwy else None
    if u and not u['sila']: return ''
    a=[]
    def styl(poziom):
        if not u:
            return ('#b9c5cf',.16) if poziom%10==0 else ('#d7dee5',.08)
        if typ=='5': return u['posrednia'],.13
        if poziom%10==0: return u['glowna'],.20
        if poziom%5==0: return u['posrednia'],.13
        return u['drobna'],.075
    def lin(x1,y1,x2,y2,kolor='#d7dee5',grubosc=.10):
        if u:
            if typ=='izo': kolor=u['posrednia']
            grubosc=round(grubosc*u['grubosc']/100,5)
        a.append(f'<path d="M{x1:.4f} {y1:.4f}L{x2:.4f} {y2:.4f}" stroke="{kolor}" stroke-width="{grubosc}" fill="none"/>')
    if typ in ('1','5','10'):
        krok=int(typ)
        for xx in range(ceil(l/krok)*krok,floor(x/krok)*krok+1,krok):
            koniec=y-th if xx>=x-tw else y
            lin(xx,t,xx,koniec,*styl(xx))
        for yy in range(ceil(t/krok)*krok,floor(y/krok)*krok+1,krok):
            koniec=x-tw if yy>=y-th else x
            lin(l,yy,koniec,yy,*styl(yy))
    elif typ=='punkty':
        for xx in range(ceil(l/5)*5,floor(x/5)*5+1,5):
            for yy in range(ceil(t/5)*5,floor(y/5)*5+1,5):
                if xx>=x-tw and yy>=y-th: continue
                r=.16 if not u else .16*u['grubosc']/100
                kolor='#aebbc5' if not u else u['posrednia']
                a.append(f'<circle cx="{xx}" cy="{yy}" r="{r}" fill="{kolor}"/>')
    else:
        # Trzy rodziny równoległych linii o prostopadłym odstępie 5 mm.
        for left,top,right,bottom in ((l,t,x,y-th),(l,y-th,x-tw,y)):
            if right<=left or bottom<=top: continue
            for nx,ny in ((1,0),(.5,sqrt(3)/2),(.5,-sqrt(3)/2)):
                rogi=[nx*xx+ny*yy for xx in (left,right) for yy in (top,bottom)]
                for c in range(ceil(min(rogi)/5)*5,floor(max(rogi)/5)*5+1,5):
                    pts=[]
                    if abs(ny)>1e-8:
                        for xx in (left,right):
                            yy=(c-nx*xx)/ny
                            if top-1e-8<=yy<=bottom+1e-8: pts.append((xx,yy))
                    if abs(nx)>1e-8:
                        for yy in (top,bottom):
                            xx=(c-ny*yy)/nx
                            if left-1e-8<=xx<=right+1e-8: pts.append((xx,yy))
                    if len(pts)>=2:
                        p,q=max(((p,q) for p in pts for q in pts),key=lambda pq:(pq[0][0]-pq[1][0])**2+(pq[0][1]-pq[1][1])**2)
                        if p!=q: lin(*p,*q)
    krycie=f' opacity="{u["sila"]/100:.2f}"' if u else ''
    return f'<g id="rt_siatka"{krycie}>' +''.join(a)+'</g>'


# Barwy poza geometrią rzutów. Pierwszy kolor oznacza papier, następne
# odpowiadają liniom co 1, 5 i 10 mm oraz narożnikom ramki strefowej.
BARWY = ('kartka','drobna','posrednia','glowna','obramowanie')
ZESTAWY = {
    'Arkusz wzorcowy': ('#ffffff','#c2c7cb','#939ba1','#707b84','#101114'),
    'Zeszyt niebieski': ('#fffef9','#a4c7e4','#669fd2','#4177ad','#214f82'),
    'Milimetrowy pomarańczowy': ('#fffdf7','#e8a16b','#d97838','#b45021','#723a21'),
    'Miętowy': ('#f9fffa','#91c6ae','#529780','#287462','#144d44'),
    'Kalka': ('#eef4f7','#a1b5c3','#738fa8','#496679','#1f3649'),
    'Krem i sepia': ('#fff8e6','#d5b78b','#ae8963','#855c36','#50351c')}
DOMYSLNY = dict(zip(BARWY,ZESTAWY['Arkusz wzorcowy']),typ='brak',sila=55,
                grubosc=100,strefy=False,obszar='Cały arkusz',czysty=True)


def ustawienia_papieru(dane=None):
    import json,re
    if isinstance(dane,str):
        try:
            dane=json.loads(dane)
        except (ValueError,RecursionError):
            dane={}
    u=DOMYSLNY.copy()
    if not isinstance(dane,dict):
        return u
    for k,w in dane.items():
        if k not in u or type(w)!=type(u[k]):
            continue
        if k in BARWY and not re.fullmatch('#[0-9A-Fa-f]{6}',w):
            continue
        if k=='typ' and w not in SIATKI:
            continue
        if k=='obszar' and w not in ('Cały arkusz','W ramce','Tylko ilustracje'):
            continue
        if k=='sila': w=max(0,min(w,100))
        if k=='grubosc': w=max(40,min(w,200))
        u[k]=w
    return u


def ramka_strefowa(w,h,kolor):
    from rt_ramki import oprawa
    # Te same naroża 10 × 5 i 5 × 10 mm oraz oznaczenia co na arkuszu.
    marginesy=(20,10,10,10)
    detale=oprawa(w,h,marginesy,'iso','techniczna').replace('"black"',f'"{kolor}"')
    return (f'<g id="rt_strefy" fill="{kolor}"><rect x="20" y="10" width="{w-30}" '
            f'height="{h-20}" stroke="{kolor}" stroke-width="0.65" fill="none"/>'
            +detale+'</g>')


def papier_plakatu(p,strefy):
    u=ustawienia_papieru(p.stylizacja.get('podklad'))
    w,h=p.W,p.H
    if u['typ']!='brak':
        if u['czysty']:
            p.warstwy['papier']=[f'<rect width="{w}" height="{h}" fill="{u["kartka"]}"/>']
        marginesy=(0,0,0,0)
        if u['obszar']=='W ramce':
            if u['strefy']:
                marginesy=(20,10,10,10)
            elif p.stylizacja['rama']!='Brak':
                marginesy=(9*p.k,)*4
        elif u['obszar']=='Tylko ilustracje':
            x,y,a,b=strefy['srodek']
            marginesy=(x,w-x-a,y,h-y-b)
        p.warstwy['papier'].append(svg_siatki(w,h,u['typ'],marginesy,(0,0),u))
    if u['strefy']:
        p.warstwy['ozdoby'].append(ramka_strefowa(w,h,u['obramowanie']))
    return u['strefy']
