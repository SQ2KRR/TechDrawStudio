"""Opcjonalny wybór orientacji papieru przed utworzeniem dokumentu."""
from rt_dobor_widokow import planuj
from rt_uklad import FORMATY


def wybierz_papier(cechy,zs,rozmiary,ustawienia,pojedyncza=False):
    """Wyłącznie dla jawnie włączonej automatyki formatu i orientacji.
    Najpierw pokrycie geometryczne, potem podziałka. Dla zalecanej podziałki
    preferujemy mniejszy arkusz, jeżeli zapewnia co najmniej 1:1.
    Zachowujemy ręcznie zadaną podziałkę; przy remisie preferowaną orientację.
    """
    if ustawienia['format_arkusza']!='Auto':
        return planuj(cechy,zs,rozmiary,ustawienia,pojedyncza)
    # Geometria ramki nie zależy od papieru. Pamięć tylko tego przebiegu;
    # dokładne klucze, bez zaokrąglania kierunków ani zapamiętywania błędów.
    pamiec={}
    def obwiednia(n,x):
        k=(tuple(n),tuple(x))
        if k not in pamiec:
            r,c=rozmiary(n,x); pamiec[k]=(tuple(r),tuple(c))
        return pamiec[k]
    kand=[]; bledy=[]
    for fmt in FORMATY:
        for pion in (ustawienia['pion'],not ustawienia['pion']):
            try:
                p=planuj(cechy,zs,obwiednia,dict(ustawienia,format_arkusza=fmt,pion=pion),pojedyncza)
            except ValueError as e:
                bledy.append(str(e)); continue
            u=p['uklad']; s=u['skala']; w,h=FORMATY[fmt]
            pok=(len(p['czolo']),-len(p['brak_ciec']))
            zalecana=ustawienia['skala'] is None and not ustawienia['wypelnij']
            ocena=(*pok,min(s,1.) if zalecana and ustawienia.get('preferuj_mniejszy',True) else s,-w*h,s,u.get('wypelnienie',0.),u.get('limit',s),pion==ustawienia['pion'])
            kand.append((ocena,p))
    if not kand: raise ValueError('Żaden format A4/A3 w obu orientacjach nie mieści proponowanych widoków: '+'; '.join(dict.fromkeys(bledy)))
    return max(kand,key=lambda q:q[0])[1]
