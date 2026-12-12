"""Dane technologiczne planszy z jawnych operacji i metadanych modelu.
Geometria pozostaje bez zmian. Odnośnik tylko do potwierdzonej ściany.
"""
from dataclasses import replace
from math import dist


def opisy_i_sciany(obs, *, tylko_opisy=False):
    from rt_bryla import zrodlo, ksztalt_globalny, ten_sam
    from rt_dane_gwintow import historia, glebokosc_zadana, napis_operacji
    from rt_surface import relief, zrodlo_reliefu, kontrola_reliefu
    from rt_opis_historyczny import powierzchnie
    import json
    opisy=[]; przypisania={}
    for i,src in enumerate(obs):
        doc=src.Document
        for g in historia([src]):
            o=doc.getObject(g.operacja)
            if o is None: continue
            napis='Gwint '+', '.join(napis_operacji(g,glebokosc_zadana(o)))
            potwierdzony=False
            if not tylko_opisy:
                try:
                    from rt_gwint_operacji_cad import dane_osi, walce, zachowane_fragmenty
                    p,n=dane_osi(o); r=float(o.Diameter.Value)/2
                    if not 0<2*r<=g.srednica: raise ValueError('Średnica rdzenia.')
                    s=ksztalt_globalny(src)
                    frag=zachowane_fragmenty(walce(ksztalt_globalny(o),p,n,r),walce(s,p,n,r))
                    for j,f in enumerate(s.Faces):
                        if type(f.Surface).__name__=='Cylinder' and any(dist(tuple(f.CenterOfMass),c)<=1e-5 and abs(f.Area-a)<=max(1e-6,a*1e-6) for c,a in frag):
                            przypisania.setdefault((i,j),[]).append(napis); potwierdzony=True
                except (ValueError,RuntimeError,AttributeError,TypeError,OverflowError): pass
            opisy.append(napis+(' — potwierdzona ścianka otworu.' if potwierdzony else ' — z historii operacji '+g.etykieta+', położenie do potwierdzenia.'))
        znaleziono_relief=False
        for r in doc.Objects:
            if not relief(r): continue
            try:
                z=zrodlo_reliefu(r)
                if not ten_sam(zrodlo(z),zrodlo(src)): continue
                znaleziono_relief=True
                opisy.extend(powierzchnie(r))
                stan,_=kontrola_reliefu(r,len(z.Shape.Faces))
                if stan!='uzupelnij': continue
                if getattr(r,'OpisPowierzchniJSON',''):
                    try:
                        from rt_moletowanie import opis
                        opisy.append('Dane zastosowane: '+', '.join(opis(r)[:-1])+'.')
                    except (ValueError,RuntimeError,AttributeError,TypeError,KeyError,IndexError,OverflowError): pass
                if tylko_opisy: continue
                # Nie przypisujemy indeksu z innego kształtu (np. wcześniejszej operacji).
                # Porównujemy geometrię w układzie globalnym i zapisany podpis ściany.
                a=ksztalt_globalny(z); b=ksztalt_globalny(src)
                niepowiazane=[]
                for k,w in json.loads(r.ScianyJSON).items():
                    niepowiazane.append(k)
                    j=int(k[4:])-1; f=z.Shape.Faces[j]; podpis=w.get('podpis',{})
                    if (podpis.get('typ')!=type(f.Surface).__name__ or
                        abs(float(podpis['pole'])-f.Area)>1e-5 or
                        dist(podpis['srodek'],tuple(f.CenterOfMass))>1e-5): continue
                    af=a.Faces[j]
                    kandydaci=[l for l,bf in enumerate(b.Faces) if type(bf.Surface)==type(af.Surface)
                               and abs(bf.Area-af.Area)<=1e-5 and dist(tuple(bf.CenterOfMass),tuple(af.CenterOfMass))<=1e-5]
                    if len(kandydaci)!=1: continue
                    bf=b.Faces[kandydaci[0]]
                    if not af.isSame(bf):
                        # Kopie BREP nie muszą współdzielić uchwytu; powierzchnia wspólna
                        # musi pokrywać całą ścianę, nie tylko jej środek.
                        wsp=af.common(bf)
                        if abs(wsp.Area-af.Area)>max(1e-6,af.Area*1e-6): continue
                    p=w['parametry']; kod=p['wzor']
                    from rt_opis_historyczny import NAZWY, liczba
                    napis=NAZWY.get(kod,'Wzór '+kod.replace('_',' '))+' '+k
                    napis+=', p='+liczba(p['podzialka'])+' mm, amplituda zadana '+liczba(p['amplituda'])+' mm'
                    przypisania.setdefault((i,kandydaci[0]),[]).append(napis)
                    niepowiazane.remove(k)
                if niepowiazane: opisy.append("Nie potwierdzono położenia ścian Surface Studio: "+", ".join(niepowiazane)+".")
            except (ValueError,RuntimeError,AttributeError,TypeError,KeyError,IndexError,OverflowError) as e:
                opisy.append('Surface Studio: nie potwierdzono przypisania powierzchni ('+str(e)+').')
        if not znaleziono_relief and 'molet' in (str(src.Label)+' '+str(getattr(doc,'Label',''))).casefold():
            opisy.append('Brak powiązanych metadanych Surface Studio. Typ, podziałkę i wysokość moletowania należy potwierdzić w modelu.')
    return tuple(dict.fromkeys(opisy)), {k:'; '.join(dict.fromkeys(v)) for k,v in przypisania.items()}


def oznacz_figury(figury, przypisania, *, zrodlo=None):
    """Kopie figur: nie zmieniamy pamięci HLR ani opisów innych ścian."""
    from rt_scena_epoki import Cecha
    wynik=[]
    for f in figury:
        if f.rola=='przekroj' or (zrodlo is not None and f.zrodlo!=zrodlo):
            wynik.append(f); continue
        if not any(k in przypisania and sid in f.sciany for sid,k in f.sciany_zrodla.items()):
            wynik.append(f); continue
        sciany=dict(f.sciany); cechy=dict(f.cechy); nr=max(cechy,default=-1)+1
        for sid,klucz in f.sciany_zrodla.items():
            if sid not in sciany or klucz not in przypisania: continue
            opis=przypisania[klucz]; sc=sciany[sid]
            # Stary opis grupowy pozostaje dla pozostałych ścian, ale nie jako osierocona litera.
            waga=cechy[sc.cecha].waga if sc.cecha in cechy else 1.
            cechy[nr]=Cecha(nr,opis,waga); sciany[sid]=replace(sc,cecha=nr); nr+=1
        uzyte={s.cecha for s in sciany.values()}
        cechy={k:v for k,v in cechy.items() if k in uzyte}
        wynik.append(replace(f,sciany=sciany,cechy=cechy))
    return wynik
