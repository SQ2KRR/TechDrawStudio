"""Lokalny proces obliczeniowy. Nie przekazuje obiektów CAD do innego wątku.
Katalog tymczasowy należy wyłącznie do jednego zadania. Wywołujący zamyka je
po odebraniu wyniku, przerwaniu lub zamknięciu panelu.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

LIMIT_WYNIKU = 16 * 1024 * 1024
LIMIT_LOGU = 4 * 1024 * 1024


def zapisz_json(sciezka, dane):
    p=Path(sciezka); t=p.with_suffix('.tmp')
    with t.open('x',encoding='utf-8') as f:
        json.dump(dane,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    t.replace(p)


def odczytaj_json(p,limit=LIMIT_WYNIKU):
    with Path(p).open('rb') as f: dane=f.read(limit+1)
    if len(dane)>limit: raise ValueError('Przekroczono limit rozmiaru danych procesu.')
    def blad(x): raise ValueError('Nieprawidłowa liczba JSON: '+x)
    return json.loads(dane,parse_constant=blad)


class Zadanie:
    """Sprawdzanie stanu nie czeka na zakończenie geometrii.
    Brak odpowiedzi albo awaria nie są wynikiem poprawnym.
    """
    def __init__(self, przygotuj, polecenie, limit_s=180.):
        if not 1<=limit_s<=1800: raise ValueError('Limit procesu: 1–1800 sekund.')
        self._tmp=tempfile.TemporaryDirectory(prefix='rt_analiza_'); self.katalog=Path(self._tmp.name)
        self._p=None; self._zamkniete=False; self._stan='trwa'; self._opis=''
        self._koniec=time.monotonic()+limit_s
        try:
            env=os.environ.copy()
            for k,n in (('FREECAD_USER_HOME','home'),('FREECAD_USER_DATA','data'),('FREECAD_USER_TEMP','temp'),('HOME','home'),('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','xdgdata'),('XDG_CACHE_HOME','cache')):
                p=self.katalog/n; p.mkdir(exist_ok=True); env[k]=str(p)
            if os.name=='nt':
                for k,n in (('APPDATA','appdata'),('LOCALAPPDATA','localappdata')):
                    p=self.katalog/n; p.mkdir(); env[k]=str(p)
            env['RT_ANALIZA_KATALOG']=str(self.katalog)
            przygotuj(self.katalog)
            with (self.katalog/'proces.log').open('wb') as log:
                self._p=subprocess.Popen(polecenie(self.katalog),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                    cwd=str(self.katalog),env=env,shell=False,start_new_session=os.name!='nt',
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        except BaseException:
            self.zamknij(); raise

    def _zatrzymaj(self):
        if self._p is None or self._p.poll() is not None: return
        # Zabijamy wyłącznie własny proces/grupę. Nie dotykamy sesji użytkownika.
        try:
            if os.name=='nt': self._p.kill()
            else: os.killpg(self._p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        self._p.wait(timeout=5)

    def stan(self):
        if self._zamkniete: return 'zamkniete'
        if self._stan!='trwa': return self._stan
        kod=self._p.poll()
        if time.monotonic()>=self._koniec or (self.katalog/'proces.log').stat().st_size>LIMIT_LOGU:
            self._zatrzymaj(); self._stan='blad'; self._opis='Przekroczono czas lub rozmiar dziennika analizy.'
        elif kod is not None:
            if kod==0 and (self.katalog/'wynik.json').is_file(): self._stan='gotowe'
            else: self._stan='blad'; self._opis=f'Proces analizy zakończył się kodem {kod} bez poprawnego wyniku.'
        return self._stan

    def wynik(self):
        s=self.stan()
        if s!='gotowe': raise RuntimeError(self._opis or 'Wynik niedostępny: '+s)
        return odczytaj_json(self.katalog/'wynik.json')

    def anuluj(self):
        if self._zamkniete: return
        self._zatrzymaj(); self._stan='anulowane'; self._opis='Anulowano analizę.'

    def zamknij(self):
        if not self._zamkniete:
            self._zatrzymaj(); self._tmp.cleanup(); self._zamkniete=True

    def __enter__(self): return self
    def __exit__(self,*_): self.zamknij()
