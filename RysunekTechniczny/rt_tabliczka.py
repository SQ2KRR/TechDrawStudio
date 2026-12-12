"""Jeden edytor tabliczki dla nowego i istniejącego arkusza."""
from rt_jezyk import tr
from rt_szablony import POLA
from rt_pn import POLA_PN
from rt_gost_pl import POLA_DODATKOWE
POLA = {**POLA, **POLA_DODATKOWE, **{k:v for k,v in POLA_PN.items() if k not in POLA}}

EDYTOWALNE = ('Nazwa','Numer','Material','Tolerancje','Technologia','Autor','Data','Rewizja',*POLA_DODATKOWE,'Wlasciciel','RodzajDokumentu')
PODPOWIEDZI = {
    'Wlasciciel':'Właściciel prawny dokumentu.',
    'RodzajDokumentu':'Na przykład rysunek części lub rysunek złożeniowy.',
    'Nazwa':'Nazwa części, np. Pokrętło moletowane.',
    'Numer':'Własny numer dokumentacji, nie numer obiektu FreeCAD.',
    'Material':'Gatunek materiału, np. C45. Pozostaw puste, jeśli nie ustalono.',
    'Tolerancje':'Wpisz uzgodnioną klasę lub normę z wydaniem. Program nie wybiera jej za Ciebie.',
    'Technologia':'Uzgodniona obróbka i wymagania ogólne. Indywidualne wymagania cech pozostają na rysunku.',
    'Autor':'Osoba opracowująca rysunek.',
    'Data':'Data opracowania; domyślnie aktualna data systemowa.',
    'Rewizja':'Oznaczenie wersji dokumentacji, np. A lub 01.',
    'Masa':'Masa w kg, wyłącznie potwierdzona. Nie jest liczona bez danych materiału.',
    'Litera':'Oznaczenie etapu dokumentacji, jeżeli zostało ustalone.',
    'Jednostka':'Nazwa własnej jednostki projektowej, opcjonalnie.',
    'Sprawdzil':'Osoba, która rzeczywiście sprawdziła dokument.',
    'Zatwierdzil':'Osoba, która rzeczywiście zatwierdziła dokument.',
}

def aktualizuj(wartosci, zmiany):
    """Nie zmieniamy skali, formatu, numeracji arkuszy i pól obcych szablonów."""
    if set(zmiany)-set(EDYTOWALNE) or set(zmiany)-set(wartosci):
        raise ValueError('Nieznane lub automatyczne pole tabliczki.')
    return {**wartosci, **{k:str(v).strip() or '—' for k,v in zmiany.items()}}


def dialog(rodzic, wartosci, tytul, *, nowy=False):
    from PySide import QtWidgets as Q
    from rt_pomoc_pol import wiersz, OPISY
    d=Q.QDialog(rodzic); d.setWindowTitle(tr(tytul)); d.setObjectName('RTTabliczka'); d.setMinimumWidth(490)
    u=Q.QVBoxLayout(d)
    opis=Q.QLabel(tr('Uzupełnij dane przed opracowaniem rysunku.' if nowy else 'Edytujesz tabliczkę wskazanego arkusza. Geometria, wymiary, skala i format pozostają bez zmian.'))
    opis.setWordWrap(True); u.addWidget(opis)
    f=Q.QFormLayout(); u.addLayout(f); edytory={}
    for k in EDYTOWALNE:
        if k not in wartosci: continue
        pole=Q.QLineEdit(str(wartosci[k]) if wartosci[k]!='—' else ''); pole.setObjectName('RTTabliczka'+k)
        opis=POLA_PN if 'Wlasciciel' in wartosci else {}
        pole.setPlaceholderText(tr('RRRR-MM-DD' if k=='Data' and opis else PODPOWIEDZI[k]))
        f.addRow(tr(opis.get(k,POLA[k])),wiersz(Q,pole,k,d) if k in OPISY and k not in opis else pole)
        edytory[k]=pole
    if not edytory: raise ValueError('Szablon nie ma rozpoznanych pól tabliczki.')
    info=Q.QLabel(tr('Puste pola oznaczają brak ustalenia. Skala, format i numeracja arkuszy są uzupełniane osobno.')); info.setWordWrap(True); u.addWidget(info)
    p=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); p.button(Q.QDialogButtonBox.Ok).setText(tr('Zapisz dane')); p.button(Q.QDialogButtonBox.Cancel).setText(tr('Anuluj')); p.accepted.connect(d.accept); p.rejected.connect(d.reject); u.addWidget(p)
    if not d.exec_(): return None
    return {k:e.text().strip() for k,e in edytory.items()}


def edytuj(page, rodzic):
    if page is None or page.TypeId!='TechDraw::DrawPage' or page.Template is None:
        raise ValueError('Wybierz arkusz z tabliczką.')
    t=page.Template; wartosci=dict(t.EditableTexts)
    zmiany=dialog(rodzic,wartosci,tr('Tabliczka — ')+page.Label)
    if zmiany is None: return False
    if dict(t.EditableTexts)!=wartosci or page.Template.Name!=t.Name:
        raise ValueError('Tabliczka zmieniła się podczas edycji. Otwórz ją ponownie.')
    return zapisz_dane(page,zmiany)


def zapisz_dane(page, zmiany):
    """Aktualizuje tylko edytowalne pola istniejącego szablonu, bez przebudowy rzutów."""
    t=page.Template; wartosci=dict(t.EditableTexts)
    nowe=aktualizuj(wartosci,zmiany)
    if nowe==wartosci: return False
    doc=page.Document; doc.openTransaction('Edycja tabliczki rysunkowej')
    try:
        t.EditableTexts=nowe; doc.recompute()
        if dict(t.EditableTexts)!=nowe: raise RuntimeError('Nie potwierdzono zapisu tabliczki.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return True
