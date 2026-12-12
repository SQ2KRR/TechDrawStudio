"""Przykłady do jawnego wyboru, nie domyślne wymagania wykonawcze."""
from rt_jezyk import tr
PRZYKLADY = {
    'Nazwa': ('Tuleja kołnierzowa', 'Wał stopniowany', 'Korpus', 'Zespół ramienia'),
    'Numer': ('001', 'RT-001', '001-02'),
    'Material': ('Nie ustalono', 'C45', 'S235JR', 'EN AW-6082', 'PA6'),
    'Autor': ('Do uzupełnienia', 'J. Nowak'),
    'Rewizja': ('A', 'B', '01', '02'),
    'Tolerancje': ('Nie ustalono', '±0,1 mm', '±0,2 mm', '±0,5 mm', 'ISO 2768:2026 — ustal klasę', 'ISO 2768-1:1989 f', 'ISO 2768-1:1989 m', 'ISO 2768-1:1989 c', 'ISO 2768-1:1989 v'),
    'Technologia': ('Nie ustalono', 'Toczenie', 'Frezowanie', 'Wiercenie i gratowanie', 'Cięcie laserowe i gięcie', 'Druk 3D FDM', 'Szlifowanie'),
    'Masa': ('—', '0,125', '1,250'), 'Litera': ('—', 'P', 'O'),
    'Jednostka': ('Pracownia projektowa', 'Warsztat'),
    'Sprawdzil': ('—', 'A. Nowak'), 'Zatwierdzil': ('—', 'P. Kowalski'),
}
PRZYKLADOWA_TABLICZKA = dict(Numer='001',Material='C45',Autor='J. Nowak',Rewizja='A',Tolerancje='±0,2 mm',Technologia='Toczenie',Masa='0,125',Litera='P',Jednostka='Warsztat',Sprawdzil='A. Nowak',Zatwierdzil='P. Kowalski')
OPISY = {
    'Nazwa': 'Nazwa części lub zespołu. Wybierz przykład albo wpisz własną nazwę. Nazwa modelu jest używana, gdy pole pozostaje puste.',
    'Numer': 'Numer następnego rysunku. Po utworzeniu rośnie o 1 (np. RT-009 → RT-010) i jest zapisywany w preferencjach FreeCAD. Identyfikator bez cyfr na końcu nie zmienia serii. Edycja starej tabliczki nie zużywa numeru.',
    'Material': 'Podaj rzeczywisty gatunek materiału. Przykłady są wyłącznie propozycjami do wyboru, nie wynikiem rozpoznania materiału modelu.',
    'Autor': 'Osoba opracowująca rysunek. Ostatni własny wpis jest pamiętany.',
    'Data': 'Aktualna data systemowa przy otwarciu panelu. Możesz wpisać inną datę dla danego rysunku.',
    'Rewizja': 'Oznaczenie wersji dokumentu, np. A, B lub 01. Zmień je po zatwierdzonej zmianie dokumentacji.',
    'Tolerancje': 'Tolerancje ogólne dotyczą wymiarów bez indywidualnie podanej tolerancji. Możesz wpisać dowolną wartość, np. ±0,15 mm, albo uzgodnioną normę i klasę. ISO 2768-1:1989 (f, m, c, v) wycofano 9.11.2026. ISO 2768:2026 dotyczy rozmiarów liniowych i kątowych, nie dowolnych odległości; ustal klasę i pozostałe wymagania. Wartości zależą od zakresu i rodzaju cechy. Wybór przykładu nie potwierdza przydatności technologicznej.',
    'Technologia': 'Opis sposobu wykonania i wymagań ogólnych. Możesz wpisać własny tekst, np. toczenie, frezowanie, gratowanie, wykończenie Ra 3,2, albo ustaloną obróbkę cieplną. Wymagania poszczególnych powierzchni oznaczaj także na rysunku.',
    'Masa': 'Masa w kg. Wpisz wynik obliczenia dla potwierdzonej gęstości lub pomiaru. Przykładowe liczby nie są masą bieżącej części.',
    'Litera': 'Oznaczenie etapu dokumentacji w tabliczce GOST/ESKD. Wpisz oznaczenie stosowane w swojej dokumentacji; przykłady nie są automatycznym przypisaniem etapu.',
    'Jednostka': 'Nazwa jednostki projektowej, pracowni lub warsztatu.',
    'Sprawdzil': 'Nazwisko osoby, która rzeczywiście sprawdziła dokument. Nie wpisuj fikcyjnego zatwierdzenia.',
    'Zatwierdzil': 'Nazwisko osoby, która rzeczywiście zatwierdziła dokument. Kreska oznacza brak zatwierdzenia.',
}


def wiersz(Q, pole, klucz, rodzic):
    """Pole pozostaje QLineEdit; menu jest wyłącznie skrótem wpisywania tekstu."""
    from textwrap import fill
    opis=fill(tr(OPISY[klucz]),width=72)
    pole.setToolTip(tr(opis)); pole.setWhatsThis(tr(opis))
    if klucz not in PRZYKLADY: return pole
    w=Q.QWidget(rodzic); h=Q.QHBoxLayout(w); h.setContentsMargins(0,0,0,0); h.setSpacing(3); h.addWidget(pole,1)
    b=Q.QToolButton(w); b.setText('▾'); b.setToolTip(tr(opis)); b.setPopupMode(Q.QToolButton.InstantPopup)
    m=Q.QMenu(b)
    for tekst in PRZYKLADY[klucz]:
        a=m.addAction(tekst); a.triggered.connect(lambda _=False,t=tekst: pole.setText(t))
    b.setMenu(m); h.addWidget(b)
    return w
