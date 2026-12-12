"""Chronologiczne profile arkusza. Identyfikatory są trwałe, niezależne od pozycji."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Profil:
    nazwa: str
    epoka: str
    papier: str
    atrament: str
    pismo: str
    kursywa: bool = False

PROFILE = {
    'leonardo': Profil('Leonardo da Vinci', 'ok. 1500', '#ead9b5', '#684829', 'serif', True),
    'tesla': Profil('Nikola Tesla', 'ok. 1890–1910', '#f7f3e7', '#242424', 'serif'),
    'lwow': Profil('Szkoła lwowska', '1935', '#f5efdf', '#272522', 'STUDIO Kreslarskie 1931', False),
    'lwow1931': Profil('Szkoła lwowska', '1931–1939', '#f5efdf', '#000000', 'STUDIO Kreslarskie 1931', True),
    '1955': Profil('Polska 1955', '1955', '#faf6e9', '#242424', 'sans-serif', True),
    '1980': Profil('PN 1980', '1980', '#ffffff', '#202020', 'sans-serif', True),
    'gost': Profil('GOST PL', 'ESKD 1968–1981', '#ffffff', '#000000', 'STUDIO Kreslarskie 1931', True),
    'iso': Profil('Współczesny ISO', 'współczesny', '#ffffff', '#000000', 'sans-serif'),
    'warsztat': Profil('Warsztatowy', 'współczesny', '#ffffff', '#000000', 'sans-serif'),
}


# Profil wyłącznie prezentacyjny; nie uczestniczy w generatorze szablonów natywnych.
PROFILE_WYBORU = {'leonardo': PROFILE['leonardo'],
    'edison': Profil('Edison 1880', '1880', '#ffffff', '#000000', 'serif'),
    **{k:v for k,v in PROFILE.items() if k not in ('leonardo','iso','warsztat')},
    '1989': Profil('Ploter 1989', '1989', '#ffffff', '#151515', 'sans-serif'),
    'plakat': Profil('Plakat techniczny', 'plakat', '#ead9b5', '#3a2210', 'serif', True),
    **{k:PROFILE[k] for k in ('iso','warsztat')}}
PLANSZE_HISTORYCZNE = ('leonardo','edison','tesla','1989')
# Główny wybór: style aktywnie rozwijane. Starsze identyfikatory pozostają
# w PROFILE_WYBORU, aby otwierały się zapisane dokumenty i preferencje.
PROFILE_MENU = {k:v for k,v in PROFILE_WYBORU.items() if k not in ('lwow','1955','1980','1989')}

def styl_zapamietany(klucz):
    return klucz if klucz in PROFILE_WYBORU else 'iso'


def kolor_papieru(styl, postarzenie):
    """0% to biały papier, 100% to pełny odcień profilu, bez efektów SVG."""
    if not 0 <= postarzenie <= 100:
        raise ValueError('Postarzenie musi mieścić się w zakresie 0–100%.')
    c = PROFILE_WYBORU[styl].papier.lstrip('#')
    return '#' + ''.join(f'{round(255+(int(c[i:i+2],16)-255)*postarzenie/100):02x}' for i in (0,2,4))


def profil_wykonawczy(styl):
    """W głównym panelu epoka jest prezentacją, nie profilem warsztatowym.
    Starsze arkusze i jawne polecenia edycji szablonu pozostają bez migracji.
    """
    if styl not in PROFILE_WYBORU: raise ValueError('Nieznany profil rysunku.')
    return styl if styl in ('iso','warsztat','gost','lwow1931') else 'iso'
