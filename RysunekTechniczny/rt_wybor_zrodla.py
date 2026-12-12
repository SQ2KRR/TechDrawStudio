"""Zachowawczy wybór końcowej bryły bez zależności od GUI.
Nie traktuje folderu, arkusza ani historii operacji jako osobnego detalu.
"""
def koncowe(kandydaci, zaleznosci, klucz):
    """Usuń tylko obiekty będące zależnością innego kandydata.
    Przejście także przez obiekty pośrednie (np. operacje pomocnicze).
    """
    mapa={klucz(o):o for o in kandydaci}; uzyte=set()
    for k,o in mapa.items():
        odwiedzone={k}; stos=list(zaleznosci(o))
        while stos:
            q=stos.pop(); r=klucz(q)
            if r in odwiedzone: continue
            odwiedzone.add(r)
            if len(odwiedzone)>10000: raise ValueError('Zbyt rozbudowany graf zależności modelu.')
            if r in mapa: uzyte.add(r)
            stos.extend(zaleznosci(q))
    return [o for k,o in mapa.items() if k not in uzyte]


def jeden(kandydaci):
    if len(kandydaci)==1: return list(kandydaci)
    if not kandydaci: raise ValueError('Nie znaleziono końcowej bryły. Zaznacz model w drzewie.')
    raise ValueError('Kilka niezależnych brył: '+', '.join(o.Label for o in kandydaci[:8])+'. Zaznacz właściwy model.')
