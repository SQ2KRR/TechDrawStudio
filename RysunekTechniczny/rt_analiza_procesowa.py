"""Opcjonalna analiza BREP poza procesem GUI, z wersjonowaną wymianą JSON.
Nie uruchamia się automatycznie przed odbiorem w natywnym FreeCAD.
"""
from dataclasses import asdict
from hashlib import sha256
from math import isfinite
from pathlib import Path
from uuid import uuid4
from rt_zadanie_procesowe import Zadanie, zapisz_json
from rt_dobor_widokow import Ciecie
from rt_kreator import Ustawienia
from rt_zgodnosc import WERSJA

PROTOKOL=1
LIMIT_BREP=64*1024*1024
LIMIT_ZRODEL=32
KATALOG=Path(__file__).resolve().parent


def zapis_planu(pl):
    return dict(pl,ciecia=[asdict(c) for c in pl['ciecia']])


def klucze(dane):
    if not isinstance(dane,list): raise ValueError('Nieprawidłowe klucze cech.')
    wynik=[]
    for k in dane:
        if not isinstance(k,list) or len(k)!=2 or not isinstance(k[0],str) or not isinstance(k[1],list) or not k[1] or any(type(i) is not int or i<1 for i in k[1]):
            raise ValueError('Nieprawidłowy klucz cechy.')
        wynik.append((k[0],tuple(k[1])))
    return tuple(wynik)


def odczyt_planu(d,ustawienia=None,*,automat=False):
    wymagane={'parametry','osie','rozmiary','uklad','ciecia','czolo','brak','brak_ciec','wymagane_ciecia','obrotowa'}
    if isinstance(d,dict) and 'kanal_osiowy' in d:
        if type(d['kanal_osiowy']) is not bool:
            raise ValueError('Nieprawidłowa flaga kanału osiowego.')
        wymagane.add('kanal_osiowy')
    if not isinstance(d,dict) or set(d)!=wymagane: raise ValueError('Niepełny plan procesu.')
    p=dict(d)
    for k in ('czolo','brak','brak_ciec','wymagane_ciecia'): p[k]=klucze(d[k])
    def wektor(w):
        if not isinstance(w,list) or len(w)!=3 or any(type(v) not in (float,int) or not isfinite(v) for v in w): raise ValueError('Nieprawidłowy wektor planu.')
        return tuple(w)
    p['rozmiary']=wektor(d['rozmiary']); p['osie']=tuple(wektor(w) for w in d['osie'])
    if min(p['rozmiary'])<=0 or len(p['osie'])!=2 or type(d['obrotowa']) is not bool: raise ValueError('Nieprawidłowa geometria planu.')
    from rt_geometria import skalarny
    n,x=p['osie']
    if any(abs(skalarny(w,w)-1)>1e-7 for w in (n,x)) or abs(skalarny(n,x))>1e-7: raise ValueError('Nieortogonalne osie planu.')
    cs=[]
    for c in d['ciecia']:
        if set(c)!={'rodzaj','procent','cechy'} or c['rodzaj'] not in ('Pionowy','Poziomy') or type(c['procent']) not in (float,int) or not 1<=c['procent']<=99: raise ValueError('Nieprawidłowe cięcie planu.')
        cs.append(Ciecie(c['rodzaj'],c['procent'],klucze(c['cechy'])))
    p['ciecia']=tuple(cs)
    param=p['parametry']
    if not isinstance(param,dict): raise ValueError('Nieprawidłowe parametry planu.')
    if ustawienia is not None:
        wzor=ustawienia.parametry_automatu() if automat else ustawienia.parametry()
        wzor.pop('zachowaj_trzy_rzuty',None)  # decyzja o rzutach, nie argument utworz()
        zmienne={'lewy','gora','format_arkusza','pion','przekroj','procent'}
        # ukryte_boczne: decyzja automatu (kieszeń poza przekrojem), nie ustawienie kreatora.
        if type(param.get('ukryte_boczne',False)) is not bool: raise ValueError('Nieprawidłowe parametry wyboru widoków.')
        if set(param)-{'ukryte_boczne'}!=set(wzor) or any(param[k]!=v or type(param[k]) is not type(v) for k,v in wzor.items() if k not in zmienne):
            raise ValueError('Plan zmienił stałe ustawienia kreatora.')
        if any(type(param[k]) is not bool for k in ('lewy','gora','pion')) or param['format_arkusza'] not in ('Auto','A4','A3') or param['przekroj'] not in (None,'Pionowy','Poziomy') or type(param['procent']) not in (int,float) or not 1<=param['procent']<=99:
            raise ValueError('Nieprawidłowe parametry wyboru widoków.')
        if not (ustawienia.auto_papier and wzor['format_arkusza']=='Auto') and (param['pion']!=wzor['pion'] or param['format_arkusza']!=wzor['format_arkusza']):
            raise ValueError('Plan zmienił ręczny wybór papieru.')
    # Układ musi odpowiadać rzeczywistym parametrom, nie dowolnym współrzędnym zwróconym przez proces.
    from rt_panel_model import planuj
    u=planuj(p['rozmiary'],p['parametry']); u.pop('tabliczka',None)
    if u!=d['uklad']: raise ValueError('Niespójny układ arkusza w wyniku procesu.')
    return p


def wersja_freecad(App): return [str(v) for v in App.Version()]


def przygotuj(katalog,podpis,brepy,ustawienia,pelny_raport,wersja,ident):
    if not isinstance(ustawienia,Ustawienia) or type(pelny_raport) is not bool: raise ValueError('Nieprawidłowe ustawienia analizy.')
    if not 1<=len(brepy)<=LIMIT_ZRODEL or sum(map(len,brepy.values()))>LIMIT_BREP: raise ValueError('Przekroczono budżet migawki BREP procesu.')
    wpisy=[]
    if tuple(brepy)!=tuple(n for n,_ in podpis[1]): raise ValueError('Niezgodne źródła migawki.')
    for i,(n,hash_brep) in enumerate(podpis[1]):
        dane=brepy[n]
        if sha256(dane).hexdigest()!=hash_brep: raise ValueError('Niezgodna suma BREP.')
        (katalog/f'{i}.brep').write_bytes(dane); wpisy.append([n,hash_brep])
    zapisz_json(katalog/'zadanie.json',dict(protokol=PROTOKOL,wersja=WERSJA,freecad=wersja,ident=ident,
        zrodla=wpisy,ustawienia=ustawienia.dane(),pelny_raport=pelny_raport))


def polecenie_freecad(exe,katalog):
    # Application.cpp w 26.3: -c i pojedynczy argument będący kodem
    # wykonują go, a następnie kończą proces. Nie przekazujemy polecenia przez shell.
    kod='import sys; sys.path.insert(0,'+ascii(str(KATALOG))+'); from rt_analiza_worker import main; main()'
    return [str(exe),'--console','--user-cfg',str(katalog/'user.cfg'),'--system-cfg',str(katalog/'system.cfg'),kod]


class AnalizaProcesowa:
    def __init__(self,obs,ustawienia,exe,pelny_raport=True,limit_s=180.):
        import FreeCAD as App
        from rt_kreator_cad import migawka_zrodla
        exe=Path(exe).resolve()
        if not exe.is_file(): raise ValueError('Wskaż plik wykonywalny FreeCAD z tej samej instalacji.')
        self.podpis,_,brepy=migawka_zrodla(tuple(obs)); self.ustawienia=ustawienia
        self.ident=uuid4().hex; self.wersja=wersja_freecad(App)
        self._zadanie=Zadanie(lambda k:przygotuj(k,self.podpis,brepy,ustawienia,pelny_raport,self.wersja,self.ident),
                            lambda k:polecenie_freecad(exe,k),limit_s)

    def stan(self): return self._zadanie.stan()
    def anuluj(self): self._zadanie.anuluj()
    def zamknij(self): self._zadanie.zamknij()
    def __enter__(self): return self
    def __exit__(self,*_): self.zamknij()

    def wynik(self,obs,ustawienia):
        from rt_kreator_cad import Analiza, sprawdz_zrodla
        d=self._zadanie.wynik()
        if not isinstance(d,dict) or d.get('protokol')!=PROTOKOL or d.get('wersja')!=WERSJA or d.get('freecad')!=self.wersja or d.get('ident')!=self.ident:
            raise ValueError('Nie potwierdzono tożsamości procesu i jego wersji.')
        if d.get('blad'): raise RuntimeError('Analiza procesu: '+str(d['blad']))
        if ustawienia!=self.ustawienia or d.get('ustawienia')!=ustawienia.dane() or d.get('zrodla')!=[list(k) for k in self.podpis[1]]:
            raise ValueError('Nieaktualne ustawienia lub źródła analizy.')
        if not isinstance(d.get('raport'),str): raise ValueError('Brak raportu analizy.')
        a=Analiza(self.podpis,ustawienia,odczyt_planu(d['plan'],ustawienia,automat=True),d['raport'])
        sprawdz_zrodla(tuple(obs),a); return a
