"""Normalizacja typograficzna, bez zmieniania znaczenia oznaczeń technicznych."""
import unicodedata

ZAMIANY = {'‘':'’', '‚':',', '‛':'’', '“':'”', '‟':'”', '«':'"', '»':'"',
           '`':"'", '´':"'", '\u00a0':' ', '\u202f':' ', '\u2009':' ', '\u2007':' ',
           '\u2010':'-', '\u2011':'-', '\u2012':'–'}


def normalizuj(tekst, znaki):
    tekst=unicodedata.normalize('NFC',tekst)
    wynik=[]
    for znak in tekst:
        cel=znak if znak in znaki else ZAMIANY.get(znak,znak)
        wynik.append(cel if cel in znaki else znak)
    return ''.join(wynik)


def opis_braku(znaki):
    return ', '.join(f'{z!r} (U+{ord(z):04X})' for z in sorted(znaki))
