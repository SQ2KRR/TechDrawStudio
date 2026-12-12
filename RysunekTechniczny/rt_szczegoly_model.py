"""Obliczenia szczegółów: skala bezwzględna, pozycje i wolne miejsce (mm arkusza)."""
from math import isfinite

SKALE_SZCZEGOLU=(2,5,10,20,50,100)


def proponowana_skala(baza):
    if not isfinite(baza) or baza<=0: raise ValueError('Nieprawidłowa skala rzutu.')
    return next((s for s in SKALE_SZCZEGOLU if s>baza),max(2,2*baza))


def sprawdz_parametry(x,y,r,skala):
    if not all(isfinite(a) for a in (x,y,r,skala)) or r<=0 or skala<2:
        raise ValueError('Środek i promień muszą być skończone, promień dodatni, podziałka co najmniej 2:1.')


def prostokat(x,y,p):
    return (x-p,x+p,y-p,y+p)


def przecina(a,b):
    return a[0]<b[1] and b[0]<a[1] and a[2]<b[3] and b[2]<a[3]


def wolne_miejsce(granice,przeszkody,polowa,preferowany=(0,0)):
    """Kandydaci styczni do granic i przeszkód; nie wymaga siatki próbkowania."""
    # Nie uruchamiamy kosztownego przeszukiwania dla bardzo zatłoczonego arkusza.
    if len(przeszkody)>200: return None
    l,p,b,t=granice
    if not all(isfinite(v) for v in (*granice,polowa,*preferowany)) or polowa<=0: raise ValueError('Nieprawidłowe granice.')
    if p-l<2*polowa or t-b<2*polowa: return None
    xs={l+polowa,p-polowa,min(p-polowa,max(l+polowa,preferowany[0]))}
    ys={b+polowa,t-polowa,min(t-polowa,max(b+polowa,preferowany[1]))}
    for a,c,d,e in przeszkody:
        xs.update((a-polowa,c+polowa)); ys.update((d-polowa,e+polowa))
    xs=[x for x in xs if l+polowa<=x<=p-polowa]; ys=[y for y in ys if b+polowa<=y<=t-polowa]
    for x,y in sorted(((x,y) for x in xs for y in ys),key=lambda q:((q[0]-preferowany[0])**2+(q[1]-preferowany[1])**2,-q[1],q[0])):
        if not any(przecina(prostokat(x,y,polowa),o) for o in przeszkody): return x,y
    return None


def symbol(nazwy):
    """A…Z, AA…AZ itd.; unikalny wśród istniejących przekrojów i szczegółów."""
    zajete=set(nazwy); i=0
    while True:
        n=i+1; wynik=''
        while n:
            n,r=divmod(n-1,26); wynik=chr(65+r)+wynik
        if wynik not in zajete: return wynik
        i+=1
