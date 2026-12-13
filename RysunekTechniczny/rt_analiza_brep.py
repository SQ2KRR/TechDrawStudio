"""Analiza odłączonych kształtów FreeCAD. Bez GUI i obiektów dokumentu.
Wspólny silnik dla dotychczasowej analizy oraz procesu konsolowego.
"""
import FreeCAD as App
import Part
from rt_bryla import obwiednia_rzutu
from rt_cechy_cad import analizuj_ksztalty, analizuj_zespoly_ksztaltow
from rt_dobor_widokow import planuj


def analizuj(ksztalty, ustawienia, pelny_raport=True):
    ksztalty=dict(ksztalty)
    cechy,uwagi=analizuj_ksztalty(ksztalty.items())
    zespoly=analizuj_zespoly_ksztaltow(ksztalty,cechy)
    bryly=list(ksztalty.values())
    pojedyncza=len(bryly)==1 and bryly[0].isValid() and len(bryly[0].Solids)==1 and len(bryly[0].Faces)==len(cechy)
    def rozmiary(n,x):
        r,c=obwiednia_rzutu(bryly,App.Vector(*n),App.Vector(*x)); return r,tuple(c)
    p0=ustawienia.parametry_automatu()
    if pojedyncza:
        from rt_wyciagniecie import dna_wnek, kierunek_wyciagniecia
        p0['kierunek_wyciagniecia'] = kierunek_wyciagniecia(bryly[0])
        p0['dna_wnek'] = dna_wnek(bryly[0])
    rowki = []
    if pojedyncza and p0['styl'] in ('iso', 'warsztat'):
        from rt_naciecia import naciecia
        try:
            rowki = naciecia(bryly[0])
        except (ValueError, RuntimeError, AttributeError, Part.OCCError) as blad:
            uwagi.append('Pominięto analizę nacięć. '+str(blad))
        p0['kierunki_naciec'] = tuple(w[0] for w in rowki)
    if ustawienia.auto_papier and p0['format_arkusza']=='Auto':
        from rt_dobor_papieru import wybierz_papier
        pl=wybierz_papier(cechy,zespoly,rozmiary,p0,pojedyncza)
    else: pl=planuj(cechy,zespoly,rozmiary,p0,pojedyncza)
    tresc=''
    if pelny_raport:
        from rt_profile_cad import analizuj_profile_ksztaltow
        from rt_profile_obrotowe import raport_profili
        from rt_otwory import raport_zespolow
        from rt_cechy import raport
        profile=analizuj_profile_ksztaltow(ksztalty.items())
        dodatkowe='\n\n'.join(nazwa+'\n'+raport_profili(*dane) for nazwa,dane in profile.items())
        tresc=raport_zespolow(zespoly)+'\n\n'+dodatkowe+'\n\n'+raport(cechy,uwagi)
    for _,nr,a,d,g in rowki:
        liczby = [format(v,'.5f').replace('.', ',') for v in (a,d,g)]
        tresc += (f'\nFace{nr} — otwarcie {liczby[0]} × {liczby[1]} mm, '
                  f'głębokość w środku {liczby[2]} mm.')
    return pl,tresc
