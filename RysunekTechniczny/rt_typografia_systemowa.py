"""Awaryjne, lokalne kroje Qt. Nie pobiera i nie instaluje czcionek.
Stosowany tylko przy nieobecnych zasobach, nigdy przy błędzie ich integralności.
"""
from rt_typografia_historyczna import EM_PX, ZNAKI

RODZINY = {
    'leonardo_codex': (('Fondamento','Segoe Print','Lucida Handwriting','URW Chancery L','Z003','Times New Roman','Liberation Serif','DejaVu Serif'), True),
    'tesla_patent': (('Old Standard TT','Times New Roman','Liberation Serif','DejaVu Serif','Noto Serif'), False),
    'tesla_figure': (('Old Standard TT','Times New Roman','Liberation Serif','DejaVu Serif','Noto Serif'), True),
    'tesla_script': (('Pinyon Script','Segoe Script','Lucida Calligraphy','URW Chancery L','Z003','Times New Roman','Liberation Serif','DejaVu Serif'), True),
    'symbole': (('Noto Sans Math','Cambria Math','Segoe UI Symbol','DejaVu Sans','Noto Sans Symbols 2','Noto Sans','Arial'), False),
}


def kolejnosc(rola, dostepne):
    """Dopasowanie rzeczywistych rodzin (bez milczącego zastąpienia w Qt)."""
    preferowane, _ = RODZINY[rola]
    mapa={s.casefold():s for s in dostepne}
    return tuple(dict.fromkeys([mapa[s.casefold()] for s in preferowane if s.casefold() in mapa]+sorted(dostepne)))


def zaladuj(q, rola, szerokosc, wymagane):
    _, kursywa=RODZINY[rola]
    for rodzina in kolejnosc(rola, list(q.QFontDatabase.families())):
        f=q.QFont(rodzina); f.setPixelSize(EM_PX); f.setItalic(kursywa)
        f.setHintingPreference(q.QFont.HintingPreference.PreferNoHinting)
        f.setStyleStrategy(q.QFont.StyleStrategy.NoFontMerging)
        raw=q.QRawFont.fromFont(f)
        if not raw.isValid() or not all(raw.supportsCharacter(ord(c)) for c in wymagane):
            continue
        return f,raw,szerokosc,-1
    raise RuntimeError('Brak lokalnego kroju zawierającego wymagane znaki: '+rola)
