"""Zachowawcze średnice pełnych okręgów widocznych na rzutach zespołu.
Nie przypisuje cechy do części ani nie interpretuje gwintów. Natywny pomiar
jest weryfikowany przed zapisem i przez istniejącą transakcję wymiarowania.
"""


def pelne_srednice(v):
    from rt_warsztat import propozycje
    from rt_plan_calego import Pomiar
    from rt_plan_calego_cad import sprawdz_natywny
    s=float(v.getScale())
    if s<=0: raise ValueError('Nieprawidłowa podziałka widoku.')
    wpisy,_=propozycje(v)
    wynik=[]
    for w,refs,opis in wpisy:
        if w.rodzaj!='Diameter' or len(refs)!=1: continue
        # Pełne zamknięte koło, nie łuk ani złożony fragment rzutu.
        q=Pomiar(('okrag_zespolu',w.klucz),'Diameter',refs,tuple(a/s for a in w.a),tuple(a/s for a in w.b),w.wartosc)
        if sprawdz_natywny(v,q):
            from dataclasses import replace
            from rt_format_wymiaru import format_liczbowy
            try: napis,fmt=format_liczbowy(w.wartosc,'Diameter')
            except ValueError: continue
            wynik.append((replace(w,napis=napis,format_spec=fmt),refs,'Średnica widocznego okręgu: '+napis))
    return wynik


def uzupelnij(strony,postep):
    from rt_proces_cad import gotowy
    from rt_warsztat import widoki_strony, plan, utworz_wymiary
    from rt_izometria import pomocnicza
    liczba=0; uwagi=[]
    for page in strony:
        try: gotowy(page)
        except Exception as e:
            uwagi.append(page.Label+': '+str(e)); continue
        for v in widoki_strony(page):
            if pomocnicza(v) or v.TypeId in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail') or len(getattr(v,'Source',()))<2 or getattr(v,'XSource',[]) or getattr(v,'Perspective',False) or abs(float(v.Rotation))>1e-8: continue
            postep('Widoczne średnice zespołu — '+v.Label)
            try:
                wpisy=pelne_srednice(v)
                if not wpisy: continue
                xy,brak=plan(v,[w for w,_,_ in wpisy],rygorystycznie=True)
                # Każda udana transakcja pozostaje, nawet gdy inny okrąg zawiedzie.
                for w,refs,opis in wpisy:
                    if w.klucz not in xy: continue
                    aktualne={q.klucz:(q,r,o) for q,r,o in pelne_srednice(v)}
                    if aktualne.get(w.klucz)!=(w,refs,opis):
                        uwagi.append(v.Label+': zmieniona referencja '+str(refs)); continue
                    try:
                        liczba+=len(utworz_wymiary(v,[(w,refs,opis)],xy))
                    except Exception as e: uwagi.append(v.Label+' '+str(refs)+': '+str(e))
                if brak: uwagi.append(v.Label+': pełne okręgi bez miejsca: '+str(len(brak)))
            except Exception as e: uwagi.append(v.Label+': '+str(e))
    return liczba,uwagi
