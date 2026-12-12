"""Czytelne podpisy figur: nie zmniejszamy pisma poniżej minimum.
Kompaktowa etykieta nie zastępuje pełnej nazwy zachowanej w SVG.
"""


def za_waski(blad):
    return 'nie mieści się' in str(blad).lower()


def podpisy(tytul, numer, nazwa, miesci):
    """Kolejne warianty jednowierszowe; wybór według rzeczywistej metryki.
    Najpierw pełna nazwa, potem skrócona nazwa, sam numer studium na końcu.
    Błędy inne niż brak miejsca (np. brak glifu) propagujemy bez zmian.
    """
    przedrostek=f'{tytul} {numer}'
    pelny=f'{przedrostek} — {nazwa}'
    kandydaci=[pelny]
    skroty={'Izometria bryły bazowej':'Izometria',
            'Widok wskazanej ściany':'Ściana',
            'Widok uzupełniający':'Rzut dodatkowy'}
    if nazwa in skroty:
        kandydaci.append(f'{przedrostek} — {skroty[nazwa]}')
    # W długim opisie zachowujemy najpierw całe słowa, nie przypadkowe znaki.
    slowa=nazwa.split()
    for i in range(len(slowa)-1,0,-1):
        kandydaci.append(f'{przedrostek} — '+ ' '.join(slowa[:i])+'...')
    kandydaci.extend((przedrostek,str(numer)))
    for napis in dict.fromkeys(kandydaci):
        if miesci(napis): return pelny,napis
    raise ValueError(f'Za mało miejsca nawet na numer figury {numer}.')
