"""Przestrzenny przekrój i rozsunięcie kopii brył wyłącznie na potrzeby plakatu."""
from dataclasses import replace
import FreeCAD as App
import Part
from rt_scena_cad import figura, macierz_rzutu
from rt_bryla import osie_widoku, obwiednia_rzutu
from rt_izometria import osie_izometrii
from rt_rozsuniecie import przesuniecia


def rozloz_bryly(obs, ksztalty):
    bryly=[]; nazwy=[]
    for ob,ks in zip(obs,ksztalty):
        for i,b in enumerate(ks.Solids,1):
            bryly.append(b)
            nazwy.append(str(ob.Label)+(f' / {i}' if len(ks.Solids)>1 else ''))
    if not bryly: raise ValueError('Plakat wymaga rzeczywistych brył zamkniętych.')
    from rt_cechy_planszy import czytelne_nazwy
    return bryly, czytelne_nazwy(nazwy)


def przekroj_przestrzenny(ks,n,x,rodzaj,procent,postep=None):
    # Widok izometryczny patrzy od lewej i z góry; usuwamy półprzestrzeń od strony widza.
    ox,oy,on=osie_widoku(App.Vector(*n),App.Vector(*x))
    (w,h,_),centrum=obwiednia_rzutu(ks,on,ox)
    pion=rodzaj!='Poziomy'
    normalna=-ox if pion else oy
    punkt=centrum+(ox*w if pion else oy*h)*((procent/100)-.5)
    poziom=on if pion else ox
    m,(a,b,c)=macierz_rzutu(tuple(normalna),tuple(poziom))
    # Odwrotność macierzy ortonormalnej jest jej transpozycją.
    odw=App.Matrix(a.x,b.x,c.x,0,a.y,b.y,c.y,0,a.z,b.z,c.z,0,0,0,0,1)
    lokalne=[s.transformed(m) for s in ks]
    bb=Part.makeCompound(lokalne).BoundBox
    z=punkt.dot(c); r=max(bb.XLength,bb.YLength,bb.ZLength)*2+10
    narzedzie=Part.makeBox(2*r,2*r,r,App.Vector(bb.Center.x-r,bb.Center.y-r,z))
    pozostale=[]; indeksy=[]; ubytek=0.
    for i,s in enumerate(lokalne):
        if postep: postep('Przecinanie rzeczywistej bryły',i+1,len(lokalne))
        if s.BoundBox.ZMin>=z: ubytek+=float(s.Volume); continue
        q=s if s.BoundBox.ZMax<=z else s.cut(narzedzie)
        if q.isNull() or not q.Solids: ubytek+=float(s.Volume); continue
        if not q.isValid(): raise ValueError('Nieprawidłowa geometria przekroju części '+str(i+1))
        ubytek+=max(0.,float(s.Volume)-float(q.Volume))
        pozostale.append(q.transformed(odw)); indeksy.append(i)
    if not pozostale or ubytek<=1e-8:
        raise ValueError('Płaszczyzna nie usuwa materiału lub usuwa cały model. Zmień położenie cięcia.')
    ni,xi=osie_izometrii(n,x)
    f=figura(pozostale,ni,xi,'Przekrój przestrzenny','izometria',znacz_ciecie=(tuple(normalna),tuple(punkt)),postep=postep)
    if not any(sc.cieta for sc in f.sciany.values()):
        raise ValueError('Nie powstała rzeczywista powierzchnia cięcia. Zmień położenie płaszczyzny.')
    # Zachowaj numery części nawet po całkowitym usunięciu części przez płaszczyznę.
    f.sciany={i:replace(sc,bryla=indeksy[sc.bryla]) for i,sc in f.sciany.items()}
    f.cechy={i:replace(cecha,opis='część '+str(indeksy[int(cecha.opis.split()[-1])-1]+1)) if cecha.opis.startswith('część ') else cecha for i,cecha in f.cechy.items()}
    return f


def rozstrzelony(ks,n,x,postep=None):
    if not 2<=len(ks)<=20:
        raise ValueError('Widok rozstrzelony: wybierz zespół od 2 do 20 brył. Dla większego zespołu wybierz podzespół.')
    ni,xi=osie_izometrii(n,x); m,_=macierz_rzutu(ni,xi)
    bb=[s.transformed(m).BoundBox for s in ks]
    przedzialy=[(b.XMin,b.XMax) for b in bb]
    odstep=max(1.,max(b.XLength for b in bb)*.14)
    d=przesuniecia(przedzialy,odstep); przesuniete=[]
    for i,(s,v) in enumerate(zip(ks,d)):
        if postep: postep('Rozsuwanie kopii części',i+1,len(ks))
        t=App.Vector(*xi)*v
        mat=App.Matrix(1,0,0,t.x,0,1,0,t.y,0,0,1,t.z,0,0,0,1)
        przesuniete.append(s.transformed(mat))
    return figura(przesuniete,ni,xi,'Widok rozstrzelony','izometria',postep=postep)
