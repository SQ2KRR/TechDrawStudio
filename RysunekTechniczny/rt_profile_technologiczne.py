"""Profile wymagań ogólnych. Rozwinięcie prototypu 01 dla rejestru v2.
Profil jest przenośną propozycją, a nie wymaganiem obowiązującym nową część.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from rt_wymagania import Decyzja, KLUCZE, POLA, puste

PRZENOSNE = ('material', 'polfabrykat', 'tolerancje')
LIMIT = 16384


def _tekst(wartosc, maksimum):
    if (not isinstance(wartosc, str) or not wartosc.strip() or
            len(wartosc) > maksimum or any(ord(c) < 32 or ord(c) == 127 for c in wartosc)):
        raise ValueError('Nieprawidłowy tekst profilu.')
    return wartosc


@dataclass(frozen=True)
class Profil:
    nazwa: str
    rewizja: str
    wymagania: tuple
    normy: tuple = ()

    def __post_init__(self):
        _tekst(self.nazwa, 120)
        _tekst(self.rewizja, 40)
        if not isinstance(self.wymagania, tuple) or not self.wymagania:
            raise ValueError('Profil nie zawiera wymagań.')
        klucze = set()
        for para in self.wymagania:
            if not isinstance(para, tuple) or len(para) != 2:
                raise ValueError('Nieprawidłowy wpis profilu.')
            k, t = para
            if k not in PRZENOSNE or k in klucze:
                raise ValueError('Niedozwolone lub powtórzone pole profilu.')
            Decyzja('okreslono', _tekst(t, 1000))
            klucze.add(k)
        if not isinstance(self.normy, tuple):
            raise ValueError('Nieprawidłowe wydania norm.')
        uzyte = set()
        for para in self.normy:
            if not isinstance(para, tuple) or len(para) != 2:
                raise ValueError('Nieprawidłowe wydanie normy.')
            k, n = para
            if k not in klucze or k in uzyte:
                raise ValueError('Norma bez wymagania lub powtórzona.')
            _tekst(n, 160)
            uzyte.add(k)
        object.__setattr__(self, 'wymagania', tuple(sorted(self.wymagania)))
        object.__setattr__(self, 'normy', tuple(sorted(self.normy)))

    def odniesienie(self):
        # Skrót rozróżnia także dwa różne pliki z taką samą nazwą i rewizją.
        identyfikator = sha256(zapis_profilu(self).encode('utf-8')).hexdigest()
        return f'{self.nazwa} | rew. {self.rewizja} | SHA-256 {identyfikator}'


def _sprawdz_rejestr(decyzje):
    if set(decyzje) != set(KLUCZE) or not all(isinstance(d, Decyzja) for d in decyzje.values()):
        raise ValueError('Niepełny rejestr decyzji.')


def z_decyzji(nazwa, rewizja, decyzje):
    _sprawdz_rejestr(decyzje)
    wpisy = tuple((k, decyzje[k].tresc) for k in PRZENOSNE if decyzje[k].stan == 'okreslono')
    normy = tuple((k, decyzje[k].norma) for k, _ in wpisy if decyzje[k].norma)
    return Profil(nazwa, rewizja, wpisy, normy)


def zapis_profilu(profil):
    # Zapis bez norm pozostaje zgodny z formatem prototypu 01.
    dane = dict(wersja=2 if profil.normy else 1, nazwa=profil.nazwa,
                rewizja=profil.rewizja, wymagania=dict(profil.wymagania))
    if profil.normy:
        dane['normy'] = dict(profil.normy)
    tekst = json.dumps(dane, ensure_ascii=False, sort_keys=True, indent=2)
    if len(tekst.encode('utf-8')) > LIMIT:
        raise ValueError('Profil przekracza limit rozmiaru.')
    return tekst


def odczyt_profilu(tekst):
    if not isinstance(tekst, str) or len(tekst.encode('utf-8')) > LIMIT:
        raise ValueError('Profil przekracza limit rozmiaru.')
    def unikalne(pary):
        d = dict(pary)
        if len(d) != len(pary):
            raise ValueError('Powtórzony klucz profilu.')
        return d
    try:
        d = json.loads(tekst, object_pairs_hook=unikalne)
        if not isinstance(d, dict) or type(d.get('wersja')) is not int or d['wersja'] not in (1, 2):
            raise ValueError('Nieobsługiwana struktura profilu.')
        klucze = {'wersja', 'nazwa', 'rewizja', 'wymagania'} | ({'normy'} if d['wersja'] == 2 else set())
        if set(d) != klucze or not isinstance(d['wymagania'], dict) or not isinstance(d.get('normy', {}), dict):
            raise ValueError('Nieobsługiwana struktura profilu.')
        return Profil(d['nazwa'], d['rewizja'], tuple(d['wymagania'].items()), tuple(d.get('normy', {}).items()))
    except (TypeError, RecursionError, OverflowError) as e:
        raise ValueError('Nieprawidłowy profil.') from e


@dataclass(frozen=True)
class Porownanie:
    nowe: tuple
    zgodne: tuple
    konflikty: tuple


def porownaj(profil, decyzje):
    _sprawdz_rejestr(decyzje)
    nowe, zgodne, konflikty = [], [], []
    normy = dict(profil.normy)
    for k, t in profil.wymagania:
        obecna = decyzje[k]
        if obecna.stan == 'okreslono' and obecna.tresc == t and obecna.norma == normy.get(k, ''):
            zgodne.append(k)
        elif obecna == Decyzja():
            nowe.append((k, t))
        else:
            konflikty.append(k)
    return Porownanie(tuple(nowe), tuple(zgodne), tuple(konflikty))


def zastosuj(profil, decyzje, wybrane, *, potwierdzono=False):
    """Wyłącznie po świadomym zatwierdzeniu zakresu. Nie zapisuje FCStd."""
    if potwierdzono is not True:
        raise ValueError('Najpierw potwierdź wybrane propozycje dla tej części.')
    nowe = dict(porownaj(profil, decyzje).nowe)
    klucze = tuple(wybrane)
    if len(set(klucze)) != len(klucze) or not set(klucze) <= set(nowe):
        raise ValueError('Propozycje zmieniły się lub kolidują z decyzjami.')
    normy = dict(profil.normy)
    odniesienie = profil.odniesienie()
    return dict(decyzje, **{k: Decyzja('okreslono', nowe[k], 'profil', odniesienie, normy.get(k, '')) for k in klucze})


def sprawdz_zmiany_zrodla(przed, po):
    """Nie przypisuj zmienionej treści do tej samej wersji profilu."""
    for k, stara in przed.items():
        nowa = po[k]
        if (stara.pochodzenie == nowa.pochodzenie == 'profil' and
                stara.odniesienie == nowa.odniesienie and stara != nowa):
            raise ValueError(dict(POLA)[k] + ': zmieniono decyzję z profilu. Zmień pochodzenie lub wskaż inną rewizję źródła.')


def wczytaj_plik(sciezka):
    with Path(sciezka).open('rb') as plik:
        dane = plik.read(LIMIT + 1)
    if len(dane) > LIMIT:
        raise ValueError('Profil przekracza limit rozmiaru.')
    return odczyt_profilu(dane.decode('utf-8'))


def zapisz_plik(sciezka, profil):
    cel = Path(sciezka)
    tymczasowy = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=cel.parent, delete=False) as plik:
            tymczasowy = Path(plik.name)
            plik.write(zapis_profilu(profil))
        tymczasowy.replace(cel)
    finally:
        if tymczasowy is not None:
            tymczasowy.unlink(missing_ok=True)


def dodaj_przyciski(Q, dlg, lay, ed, odczyt_zapisanych, komunikat):
    """Uzupełnia jedynie formularz v2. Dopiero Zapisz utrwala FCStd."""
    from PySide import QtCore
    etykiety = dict(POLA)
    przyjete = {}
    def sprawdz(pozniejsze):
        sprawdz_zmiany_zrodla(przyjete, pozniejsze)
    wiersz = Q.QHBoxLayout()
    importuj = Q.QPushButton('Wczytaj profil wymagań…')
    importuj.setObjectName('RTWczytajProfil')
    eksportuj = Q.QPushButton('Zapisz profil wymagań…')
    eksportuj.setObjectName('RTZapiszProfil')
    wiersz.addWidget(importuj)
    wiersz.addWidget(eksportuj)
    lay.addLayout(wiersz)
    def aktualne():
        return {k: Decyzja(s.currentData(), p.text(), z.currentData(), r.text(), n.text())
                for k, (s, p, z, r, n) in ed.items()}
    def wczytaj():
        try:
            sciezka, _ = Q.QFileDialog.getOpenFileName(dlg, 'Wczytaj profil', '', 'Profil JSON (*.json)')
            if not sciezka:
                return
            profil = wczytaj_plik(sciezka)
            przed = aktualne()
            wynik = porownaj(profil, przed)
            wybor = Q.QDialog(dlg)
            wybor.setObjectName('RTWyborProfilu')
            wybor.setWindowTitle('Propozycje: ' + profil.nazwa)
            wybor.resize(570, 360)
            uklad = Q.QVBoxLayout(wybor)
            opis = Q.QLabel('Rewizja: ' + profil.rewizja + '. Wybierz wymagania dla tej części. Zapis profilu nie jest zatwierdzeniem nowej części.')
            opis.setTextFormat(QtCore.Qt.PlainText); opis.setWordWrap(True); uklad.addWidget(opis)
            scroll = Q.QScrollArea(); scroll.setWidgetResizable(True); zaw = Q.QWidget(); lista = Q.QVBoxLayout(zaw)
            scroll.setWidget(zaw); uklad.addWidget(scroll)
            pola = {}
            normy = dict(profil.normy)
            for k, t in wynik.nowe:
                pole = Q.QCheckBox('Przyjmuję: ' + etykiety[k]); pole.setObjectName('RTProfil_'+k)
                lista.addWidget(pole); pola[k] = pole
                opis = Q.QLabel(t + ('\nWydanie normy: ' + normy[k] if k in normy else ''))
                opis.setTextFormat(QtCore.Qt.PlainText); opis.setWordWrap(True); lista.addWidget(opis)
            for opis, klucze in (('Już zgodne: ', wynik.zgodne), ('Nie przyjęto — kolidujące decyzje lub szkice: ', wynik.konflikty)):
                if klucze:
                    etykieta = Q.QLabel(opis + ', '.join(etykiety[k] for k in klucze))
                    etykieta.setWordWrap(True); lista.addWidget(etykieta)
            lista.addStretch(1)
            b = Q.QDialogButtonBox(Q.QDialogButtonBox.Ok | Q.QDialogButtonBox.Cancel)
            b.button(Q.QDialogButtonBox.Ok).setText('Przyjmij zaznaczone')
            b.accepted.connect(wybor.accept); b.rejected.connect(wybor.reject); uklad.addWidget(b)
            if not wybor.exec_():
                return
            if aktualne() != przed:
                raise ValueError('Formularz zmienił się podczas wyboru profilu.')
            wybrane = [k for k, p in pola.items() if p.isChecked()]
            po = zastosuj(profil, przed, wybrane, potwierdzono=True)
            for k in wybrane:
                s, p, z, r, n = ed[k]; d = po[k]
                przyjete[k] = d
                s.setCurrentIndex(s.findData(d.stan)); p.setText(d.tresc)
                z.setCurrentIndex(z.findData(d.pochodzenie)); r.setText(d.odniesienie); n.setText(d.norma)
                # Źródło musi być widoczne od razu po przyjęciu profilu.
                przycisk = s.parentWidget().findChild(Q.QToolButton)
                if przycisk is not None: przycisk.setChecked(True)
        except Exception as e:
            komunikat('Wczytywanie profilu', e)
    def zapisz():
        try:
            decyzje = odczyt_zapisanych()
            nazwa, ok = Q.QInputDialog.getText(dlg, 'Zapis profilu', 'Nazwa profilu:')
            if not ok: return
            rewizja, ok = Q.QInputDialog.getText(dlg, 'Zapis profilu', 'Rewizja profilu:')
            if not ok: return
            profil = z_decyzji(nazwa, rewizja, decyzje)
            sciezka, _ = Q.QFileDialog.getSaveFileName(dlg, 'Zapisz profil', '', 'Profil JSON (*.json)')
            if sciezka:
                # Ponowny odczyt chroni przed zmianą dokumentu podczas dialogów.
                if odczyt_zapisanych() != decyzje:
                    raise ValueError('Zapis zmienił się podczas eksportu profilu.')
                zapisz_plik(sciezka, profil)
        except Exception as e:
            komunikat('Zapisywanie profilu', e)
    importuj.clicked.connect(wczytaj)
    eksportuj.clicked.connect(zapisz)
    return sprawdz
