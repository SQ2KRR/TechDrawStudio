"""Półautomatyczny plan całego arkusza, natywne wymiary, bez zmiany modelu.
Dane z aktualnego BREP i HLR, również głębokości na prostych przekrojach osiowych.
"""
from rt_zgodnosc import arkusz_widoku
from rt_zgodnosc import krawedzie_rzutu
from math import dist, isfinite
import FreeCAD as App
import FreeCADGui as Gui
import Part
from rt_bryla import ten_sam
from rt_pamiec_brep import ZmianaModelu, odczytaj_dziedzine
from rt_cechy_cad import xyz
from rt_powiazania_cad import kontekst
from rt_powiazania import TOL_POZ, rzutuj
from rt_plan_calego import Odcinek, Pomiar, Kandydat, dlugosci, pozycje, wymagane, wybierz, zgodny_odcinek, grupy_otworow
from rt_plan_wymiarow import Wymiar
from rt_warsztat import (widoki_strony, wymiary_widoku, refs_wymiaru, proste_widoczne,
                          punkty_widoku, proste_ukryte, plan, utworz_wymiary, Q, QtCore)
from rt_wymiary import parametry_pisma, tekst_wartosci, komunikat, luki_widoku
from rt_wskaznik import istniejacy_wymiar


def sprawdz_natywny(v,p):
    try: return _sprawdz_natywny(v,p)
    except (ValueError,RuntimeError,IndexError,TypeError,AttributeError): return False


def _sprawdz_natywny(v,p):
    if p.rodzaj=='Diameter':
        e=v.getEdgeBySelection(p.refs[0]); c=e.Curve
        if not isinstance(c,Part.Circle): return False
        pelny=e.isClosed()
        if not pelny and p.klucz[0]=='srednica':
            from rt_wymiary import wycinek_krawedzi
            pelny=wycinek_krawedzi(e,(c.Center.x,c.Center.y))[1]>=180-1e-6
        return pelny and dist((c.Center.x,c.Center.y),p.a)<=TOL_POZ and abs(c.Radius-p.wartosc/2)<=TOL_POZ
    if p.rodzaj=='Radius':
        e=v.getEdgeBySelection(p.refs[0]); c=e.Curve
        if not isinstance(c,Part.Circle) or e.isClosed(): return False
        mid=e.valueAt((e.FirstParameter+e.LastParameter)/2)
        return dist((c.Center.x,c.Center.y),p.a)<=TOL_POZ and dist((mid.x,mid.y),p.b)<=TOL_POZ and abs(c.Radius-p.wartosc)<=TOL_POZ
    if len(p.refs)==1:
        e=v.getEdgeBySelection(p.refs[0]); vs=e.Vertexes
        if not isinstance(e.Curve,(Part.Line,Part.LineSegment)) or len(vs)!=2: return False
        a,b=((q.Point.x,q.Point.y) for q in vs)
        return zgodny_odcinek(Odcinek(p.refs[0],a,b),p.a,p.b)
    # Punkty zostały zweryfikowane pod kątem kosmetyki przez punkty_widoku.
    if len(p.refs)!=2 or p.refs[0]==p.refs[1]: return False
    return all(dist((q.x,q.y),c)<=TOL_POZ for q,c in zip((v.getVertexBySelection(n).Point for n in p.refs),(p.a,p.b)))


def zgodny_aktualny_pomiar(v,p,q):
    """Identyczny pomiar oraz potwierdzony natywny indeks każdej alternatywy.
    W przeciwnym razie ponowna analiza, zamiast ryzyka duplikatu.
    """
    if (p.klucz!=q.klucz or p.rodzaj!=q.rodzaj or p.refs!=q.refs or
            abs(p.wartosc-q.wartosc)>1e-6 or dist(p.a,q.a)>TOL_POZ or dist(p.b,q.b)>TOL_POZ): return False
    return sprawdz_natywny(v,p) and all(sprawdz_natywny(v,Pomiar(p.klucz,p.rodzaj,r,a,b,p.wartosc)) for r,a,b in p.alternatywy_punktow)


def stan_pomiaru(v,p,luki,dowody=None):
    refs={tuple(sorted(q)) for q in (p.refs,*p.alternatywy)}
    pas=[d for d in wymiary_widoku(v) if refs_wymiaru(d,v) in refs]
    if p.rodzaj in ('Diameter','Radius'):
        luk=next((o for o in luki if p.refs==(f'Edge{o["indeks"]}',)),None)
        d=istniejacy_wymiar(v,luk,luki) if luk is not None else None
        if d is not None and not any(ten_sam(d,o) for o in pas): pas.append(d)
    # Para punktów może jednocześnie opisywać położenie X i Y.
    inna_os={'DistanceX':'DistanceY','DistanceY':'DistanceX'}.get(p.rodzaj)
    if inna_os and len(p.refs)==2: pas=[d for d in pas if str(d.Type)!=inna_os]
    if not pas: return 'propozycja'
    # Nie uznajemy promienia, tekstu dowolnego, oznaczenia gwintu lub błędnego
    # pomiaru za dowód pokrycia średnicy. Nie usuwamy takich wymiarów.
    # Nawet jeden sprzeczny wymiar obok poprawnego wymaga kontroli.
    for d in pas:
        try:
            from rt_rownowaznosc import rownowazny_typ
            typ=str(d.Type)
            if not rownowazny_typ(p,typ,refs_wymiaru(d,v)) or getattr(d,'Arbitrary',False) or str(d.MeasureType)!='Projected': return 'konflikt'
            if refs_wymiaru(d,v) not in refs or any(not ten_sam(o,v) for o,_ in d.References2D): return 'konflikt'
            if any(x in list(d.State) for x in ('Error','Invalid','Touched')): return 'konflikt'
            fmt=str(d.FormatSpec)
            from rt_przekroje import format_pomiaru
            pcd=p.klucz[0]=='rozstaw_pcd'
            from rt_oznaczenia_dowod import czy_zwarty, bez_tolerancji
            from rt_tekst_natywny_cad import zwykly,zwarty
            if czy_zwarty(fmt) or (p.klucz[0]=='srednica' and p.rodzaj in ('DistanceX','DistanceY')):
                rr=refs_wymiaru(d,v); dowod=(dowody or {}).get(tuple(sorted(rr)))
                if not bez_tolerancji(d) or not zwarty(d,dowod,rr):
                    return 'konflikt'
                continue
            if not format_pomiaru(fmt,typ,pcd): return 'konflikt'
            val=abs(float(d.getRawValue()))
            if not isfinite(val) or abs(val-p.wartosc)>TOL_POZ: return 'konflikt'
            if not zwykly(d,typ,p.wartosc,pcd): return 'konflikt'
        except Exception: return 'konflikt'
    return 'potwierdzony'


def przygotuj_arkusz(page, wybrany=None, baza=None, pamiec=None, *, zwarte=False, fazy=False):
    if not page.isDerivedFrom('TechDraw::DrawPage'): raise ValueError('Wybierz arkusz TechDraw.')
    if getattr(page,'RTPunktKontrolny',''):
        from rt_punkt_kontrolny_cad import blokada
        blokada(page)
    zapis_bazy=getattr(page,'RTBazaPolozenia','')
    if zapis_bazy:
        from rt_baza_zapisana_cad import odczytaj
        vb,rb=odczytaj(page)
        if baza is not None and (not ten_sam(vb,wybrany) or baza!=rb):
            raise ValueError('Arkusz ma inną zapisaną bazę. Najpierw zmień lub usuń jej zapis.')
        wybrany,baza=vb,rb
    widoki={v.Name:v for v in widoki_strony(page)}
    kolejnosc=sorted(widoki.values(),key=lambda v:(0 if ten_sam(v,wybrany) else 1,v.Name))
    if len(kolejnosc)>12: raise ValueError('Ponad 12 widoków na arkuszu. Użyj wymiarowania pojedynczych rzutów lub podziel dokumentację.')
    kand=[]; wpisy={}; inw={}; uwagi=[]; pozycje_otworow={}; profilowane={}; przejsciowe={}; alternatywy_kand={}
    if pamiec is None: pamiec={}
    szczegoly=[]; kieszenie={}; topologia={}
    from rt_izometria import pomocnicza
    from rt_wymiary import obwiednia_z_geometrii
    for i,v in enumerate(kolejnosc):
        if pomocnicza(v): continue
        if any(t in v.State for t in ('Touched','Invalid','Error')) or obwiednia_z_geometrii(v) is None:
            opis = f'{v.Label}: pominięto wymiarowanie widoku bez gotowej geometrii.'
            inw[('kontrola_widoku',v.Name,'geometria')] = opis
            uwagi.append(opis)
            continue
        if getattr(v,"TypeId","")=="TechDraw::DrawViewDetail":
            szczegoly.append(v); continue
        poczatek=len(kand)
        ukryte_kieszenie=set(); ukryte=[]
        try:
            geo={}; dowody_rozstawow={}; dowody_boczne={}
            if getattr(v,'TypeId','')=='TechDraw::DrawViewSection':
                from rt_przekroje_cad import kontekst_przekroju
                zs,p,kom=kontekst_przekroju(v,pamiec,geo)
                odc=geo.get('widoczne',[]); uwagi.extend(f'{v.Label}: {s}' for s in kom)
            else:
                shape,zs,obrz,pas,kom0,c,n,x,luki=kontekst(v,pamiec)
                p=[Pomiar(('srednica',q.klucz),'Diameter',(q.ref,),q.srodek,(q.srodek[0]+q.srednica/2,q.srodek[1]),q.srednica) for q in pas]
                odc=[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)]
                d,kom=dlugosci(zs,obrz,odc,c,n,x); p.extend(d); uwagi.extend(f'{v.Label}: {s}' for s in kom)
                # Średnice stopni w rzucie wzdłużnym (oś w płaszczyźnie rzutu).
                try:
                    from rt_srednice_boczne_cad import srednice_boczne
                    db,dowody_boczne,kom=srednice_boczne(shape,zs,odc,punkty_widoku(v),c,n,x)
                    znane={q.klucz for q in p}
                    p.extend(q for q in db if q.klucz not in znane); uwagi.extend(f'{v.Label}: {s}' for s in kom)
                except Exception as e:
                    dowody_boczne={}; uwagi.append(f'{v.Label}: nie ukończono średnic rzutu wzdłużnego: {e}')
                if baza and ten_sam(v,wybrany):
                    konce=[(q.Point.x/v.getScale(),q.Point.y/v.getScale()) for e in krawedzie_rzutu(v.getVisibleEdges) for q in e.Vertexes]
                    w3=[rzutuj(xyz(q.Point),c,n,x) for q in shape.Vertexes]
                    d,kom,pozycje_otworow=pozycje(zs,pas,punkty_widoku(v),baza,konce,w3)
                    p.extend(d); uwagi.extend(f'{v.Label}: {s}' for s in kom)
                uwagi.extend(f'{v.Label}: {s}' for s in kom0)
            # Potwierdzone kieszenie i nacięcia są osobnymi cechami, nie
            # kandydatami o tej samej wartości co gabaryt lub rozstaw osi.
            try:
                from rt_kieszenie_cad import odczytaj_kieszenie
                from rt_kieszenie import wymagane_kieszenie, planuj_kieszenie, planuj_glebokosc_przekroju, planuj_glebokosc_ukryta
                nazwa=(v.BaseView if geo else v).Source[0].Name
                ksztalt=geo['shape'] if geo else shape
                if nazwa not in kieszenie:
                    from rt_przejscia_cad import odczytaj_przejscia
                    if nazwa not in topologia:
                        topologia[nazwa],_=odczytaj_dziedzine(pamiec,nazwa,'topologia',ksztalt,
                            lambda:(tuple(odczytaj_przejscia(ksztalt)),()))
                    ks,kom=odczytaj_dziedzine(pamiec,nazwa,'kieszenie',ksztalt,
                        lambda:odczytaj_kieszenie(ksztalt,topologia[nazwa]))
                    kieszenie[nazwa]=ks
                    inw.update(wymagane_kieszenie(nazwa,ks))
                    from rt_polozenie_kieszeni import wymagane_polozenia
                    inw.update(wymagane_polozenia(nazwa,ks))
                    uwagi.extend(f'{nazwa}: {u}' for u in kom)
                if geo:
                    p.extend(planuj_glebokosc_przekroju(nazwa,kieszenie[nazwa],geo['widoczne'],geo['przeciecie'],geo['centrum'],geo['n'],geo['x']))
                else:
                    p.extend(planuj_kieszenie(nazwa,kieszenie[nazwa],odc,c,n,x))
                    ukryte = [Odcinek(r,a,b) for r,a,b in proste_ukryte(v)] if kieszenie[nazwa] else []
                    zajete = {q.klucz for q in p}
                    nowe = [q for q in planuj_glebokosc_ukryta(nazwa,kieszenie[nazwa],ukryte,c,n,x) if q.klucz not in zajete]
                    ukryte_kieszenie = {q.klucz for q in nowe}
                    if nowe:
                        p.extend(nowe)
                    if baza and ten_sam(v,wybrany):
                        from rt_polozenie_kieszeni import planuj_polozenia
                        dp,kom,pok=planuj_polozenia(nazwa,kieszenie[nazwa],odc,punkty_widoku(v),baza,konce,[xyz(q.Point) for q in shape.Vertexes],c,n,x)
                        p.extend(dp); pozycje_otworow.update(pok); uwagi.extend(f'{v.Label}: {u}' for u in kom)
            except ZmianaModelu: raise
            except Exception as e:
                inw[('kontrola_widoku',v.Name,'kieszenie')]='Nie ukończono analizy kieszeni: '+v.Label
                uwagi.append(f'{v.Label}: nie ukończono analizy kieszeni: {e}')
            # Przejścia płaskie i walcowe analizujemy niezależnie od profili obrotowych.
            if not geo:
                try:
                    from rt_przejscia_cad import odczytaj_przejscia, luki_rzutu
                    from rt_krawedzie_przejsciowe import rozpoznaj_przejscia, wymagane_przejscia, planuj_przejscia
                    nazwa=v.Source[0].Name
                    if nazwa not in przejsciowe:
                        if nazwa not in topologia:
                            topologia[nazwa],_=odczytaj_dziedzine(pamiec,nazwa,'topologia',shape,
                                lambda:(tuple(odczytaj_przejscia(shape)),()))
                        sci=topologia[nazwa]
                        pr,_=odczytaj_dziedzine(pamiec,nazwa,'przejscia',shape,
                            lambda:(tuple(rozpoznaj_przejscia(sci)),()))
                        przejsciowe[nazwa]=(sci,pr); inw.update(wymagane_przejscia(nazwa,pr))
                    sci,pr=przejsciowe[nazwa]
                    if pr:
                        dp,kom=planuj_przejscia(nazwa,pr,sci,odc,luki_rzutu(v),punkty_widoku(v),c,n,x)
                        p.extend(dp); uwagi.extend(f'{v.Label}: {u}' for u in kom)
                except ZmianaModelu: raise
                except Exception as e:
                    inw[('kontrola_widoku',v.Name,'przejscia')]='Nie ukończono analizy przejść: '+v.Label
                    uwagi.append(f'{v.Label}: nie ukończono analizy przejść: {e}')
            inw.update(wymagane(zs))
            grupy=grupy_otworow(zs,None if geo else (c,n,x))
            for kg,(rep,_) in grupy.items():
                if kg!=rep: inw.pop(kg,None)  # opisane krotnością przy reprezentancie
            from rt_rozstawy import inwentarz_rozstawow, wymagane_rozstawy, planuj_rozstawy
            rozstawy,kom_rozstawow=inwentarz_rozstawow(zs)
            inw.update(rozstawy); uwagi.extend(kom_rozstawow)
            if baza is None:
                inw.update(wymagane_rozstawy(zs))
            if baza is not None and rozstawy:
                uwagi.append(f'{v.Label}: wybrano wymiarowanie od bazy; nie dokładamy równocześnie automatycznych rozstawów.')
            if not geo and rozstawy:
                try:
                    konce=[(q.Point.x/v.getScale(),q.Point.y/v.getScale()) for e in krawedzie_rzutu(v.getVisibleEdges) for q in e.Vertexes]
                    w3=[rzutuj(xyz(q.Point),c,n,x) for q in shape.Vertexes]
                    dp,kom=planuj_rozstawy(zs,pas,punkty_widoku(v),konce,w3,c,n,x,dowody=dowody_rozstawow)
                    from rt_oznaczenia_rozstawow_cad import filtruj_dowody
                    dowody_rozstawow=filtruj_dowody(v,dowody_rozstawow,sprawdz_natywny)
                    p.extend(dp); uwagi.extend(f'{v.Label}: {u}' for u in kom)
                except Exception as e:
                    inw[('kontrola_widoku',v.Name,'rozstawy')]='Nie ukończono analizy rozstawów: '+v.Label
                    uwagi.append(f'{v.Label}: nie ukończono analizy rozstawów: {e}')

            # Profil obrotowy jest dodatkową informacją, nie może zablokować
            # poprawnych propozycji wymiarów walców ani być policzony wiele razy.
            try:
                zrodla=getattr(v.BaseView if getattr(v,'TypeId','')=='TechDraw::DrawViewSection' else v,'Source',[])
                from rt_profile_cad import odczytaj
                from rt_profile_obrotowe import rozpoznaj, inwentarz
                from rt_wymiary_profili import wymagane_profile, planuj_profile
                for o in zrodla:
                    if o.Name not in profilowane:
                        ksztalt_profilu=geo['shape'] if geo else shape
                        def analiza_profilu():
                            sci=odczytaj(ksztalt_profilu)
                            pr,kom=rozpoznaj(sci)
                            return (tuple(sci),tuple(pr)),kom
                        (sciany,profile),kom_profile=odczytaj_dziedzine(pamiec,o.Name,'profile',ksztalt_profilu,analiza_profilu)
                        profilowane[o.Name]=(sciany,profile)
                        inw.update(inwentarz(o.Name,profile))
                        inw.update(wymagane_profile(o.Name,profile,zs))
                        uwagi.extend(f'{o.Name}: {u}' for u in kom_profile)
                    sciany,profile=profilowane[o.Name]
                    if not profile: continue
                    if geo:
                        dp,kom=planuj_profile(o.Name,profile,sciany,zs,geo['widoczne'],geo['punkty'],geo['centrum'],geo['n'],geo['x'],geo['przeciecie'])
                    else:
                        dp,kom=planuj_profile(o.Name,profile,sciany,zs,odc,punkty_widoku(v),c,n,x)
                    # Ta sama informacja o długości dna rowka może być już
                    # zaplanowana przez analizę stopni: nie dubluj propozycji.
                    klucze={q.klucz for q in p}
                    p.extend(q for q in dp if q.klucz not in klucze)
                    uwagi.extend(f'{v.Label}: {u}' for u in kom)
            except ZmianaModelu: raise
            except Exception as e:
                inw[('kontrola_widoku',v.Name,'profile')]='Nie ukończono analizy profili: '+v.Label
                uwagi.append(f'{v.Label}: nie ukończono analizy profili: {e}')
            for z in zs:
                if z.rodzaj not in ('profil_zewnetrzny','przelotowy','przelotowy_stopniowany','slepy_plaski','slepy_plaski_stopniowany'):
                    uwagi.append(f'{v.Label}: {z.zrodlo}, ściany {tuple(s.sciana for s in z.stopnie)} — nierozstrzygnięte: {z.uwaga}')
            wszystkie=luki_widoku(v); s=float(v.getScale()); f=parametry_pisma()[0]
            if not geo and not baza:
                from rt_wymiary_szkicu_cad import potwierdzone_polozenia
                p.extend(potwierdzone_polozenia(v,zs,odc,punkty_widoku(v),wszystkie,sprawdz_natywny,stan_pomiaru))
            tekst=getattr(page,'RTWyglad','')
            if isinstance(tekst,str) and tekst:
                from rt_wyglad_cad import profil_arkusza
                f=profil_arkusza(page).wysokosc
            from rt_oznaczenia_faz import sprawdzone_pary
            pary=sprawdzone_pary(v,p,sprawdz_natywny)
            fazy_y={y.klucz:(xp,y,d) for xp,y,d in pary.values()}
            for j,q in enumerate(p):
                if q.klucz in grupy and (q.klucz!=grupy[q.klucz][0] or q.rodzaj!='Diameter'):
                    continue  # grupa otworów: jeden okrąg z krotnością, bez powtórzeń w przekroju
                if not sprawdz_natywny(v,q):
                    uwagi.append(f'{v.Label}: {q.refs} — niepotwierdzona referencja.'); continue
                # Druga linia konturu może być użyta do rozpoznania istniejącego
                # wymiaru tylko wtedy, gdy jej indeks wyboru również jest zgodny.
                if q.alternatywy:
                    from dataclasses import replace
                    altern=[]
                    for refs in q.alternatywy:
                        o=next((o for o in (ukryte if q.klucz in ukryte_kieszenie else odc) if (o.ref,)==refs),None)
                        punkty=next(((a,b) for r,a,b in q.alternatywy_punktow if r==refs),None)
                        if o is not None: punkty=(o.a,o.b)
                        if punkty is not None and sprawdz_natywny(v,Pomiar(q.klucz,q.rodzaj,refs,*punkty,q.wartosc)):
                            altern.append(refs)
                    q=replace(q,alternatywy=tuple(altern))
                dowody=(geo.get('dowody_srednic',{}).get(q.klucz,{}) or dowody_boczne.get(q.klucz,{})
                        or dowody_rozstawow.get(q.klucz,{}))
                if q.klucz[0]=='srednica' and q.rodzaj in ('DistanceX','DistanceY') and not dowody:
                    uwagi.append(f'{v.Label}: {q.refs} — brak dowodu średnicy przekroju.'); continue
                if q.klucz in pary:
                    xp,yp,df=pary[q.klucz]
                    dowody={tuple(sorted(df.refs)):df}
                # Alternatywna para musi być także potwierdzona przez natywny indeks.
                dozwolone={tuple(sorted(rr)) for rr in (q.refs,*q.alternatywy)}
                dowody={rr:d for rr,d in dowody.items() if rr in dozwolone}
                stan=stan_pomiaru(v,q,wszystkie,dowody) if dowody else stan_pomiaru(v,q,wszystkie)
                if baza is not None and q.klucz[0].startswith('rozstaw_') and stan=='propozycja': continue
                if q.klucz in fazy_y and stan=='propozycja':
                    from rt_oznaczenia_faz_cad import potwierdzona_faza
                    xp,_,df=fazy_y[q.klucz]
                    if potwierdzona_faza(v,df) and stan_pomiaru(v,xp,wszystkie,{tuple(sorted(df.refs)):df})=='potwierdzony': stan='potwierdzony'
                # Położenia odnoszą się do jawnej bazy jednego rzutu, nie łączymy
                # współrzędnych dwóch różnych układów odniesienia.
                kl=q.klucz if q.klucz[0]!='polozenie' else q.klucz+(v.Name,)
                if q.klucz[0]=='polozenie' and q.klucz[3]=='obrys':
                    inw[kl]=f'{inw[q.klucz[:2]]}: {"XY"[q.klucz[2]]}, {v.Label} / obrys'
                from rt_format_wymiaru import format_liczbowy
                try:
                    napis,format_spec=format_liczbowy(q.wartosc,q.rodzaj,q.klucz[0]=='rozstaw_pcd')
                except ValueError as e:
                    uwagi.append(f'{v.Label}: {q.refs} — {e}'); continue
                dowod=dowody.get(tuple(sorted(q.refs))) if (zwarte or fazy or (q.klucz[0]=='srednica' and q.rodzaj in ('DistanceX','DistanceY'))) else None
                if dowod is not None:
                    if dowod.rodzaj=='srednica_przekroju': pass
                    elif stan!='propozycja': dowod=None
                    elif dowod.rodzaj=='faza45':
                        if not fazy or stan_pomiaru(v,pary[q.klucz][1],wszystkie)!='propozycja': dowod=None
                    elif not zwarte: dowod=None
                if dowod is not None:
                    from rt_oznaczenia_dowod import format_zwarty
                    napis,format_spec=format_zwarty(dowod)
                elif q.klucz in grupy:
                    ile=grupy[q.klucz][1]; napis,format_spec=f'{ile}×'+napis,f'{ile}×'+format_spec
                # Średnica na rzucie wzdłużnym lub w przekroju ma pierwszeństwo przed
                # okręgiem w rzucie od czoła — tak wymiaruje się części toczone.
                k=Kandydat(kl,v.Name,q.refs,stan,q.wartosc,i+(20 if q.klucz in ukryte_kieszenie else 0)+(-50 if dowod is not None and dowod.rodzaj=='srednica_przekroju' else 0)); kand.append(k)
                rodzaj=('Położenie '+('X','Y')[q.klucz[2]]+' od '+q.klucz[3]) if q.klucz[0]=='polozenie' else {'srednica':'Średnica','dlugosc':'Długość stopnia','glebokosc':'Głębokość od wlotu','profil_wymiar':'Wymiar profilu','przejscie':'Faza / zaokrąglenie','kieszen':'Wymiar zagłębienia','rozstaw_pcd':'Okrąg podziałowy','rozstaw_liniowy':'Rozstaw osi','rozstaw_cieciwa':'Cięciwa sąsiednich osi (nie PCD)'}[q.klucz[0]]
                opis=f'{rodzaj} {q.klucz[1][0]} {q.klucz[1][1]}: {napis}'
                if q.klucz in ukryte_kieszenie:
                    opis += ' — głębokość z linii niewidocznych'
                w=Wymiar(f'3DPlan:{v.Name}:{j}',q.rodzaj,tuple(t*s for t in q.a),tuple(t*s for t in q.b),q.wartosc,f,napis,format_spec=format_spec,dowod_oznaczenia=dowod,dowody_rozstawu=tuple(dowody.values()),zapis_bazy=zapis_bazy if q.klucz[0]=='polozenie' else '')
                from dataclasses import replace
                if q.klucz in geo.get('dlugosci_zewnetrzne',set()): w=replace(w,dowod_przekroju='dlugosc')
                if geo and q.klucz[0]=='profil_wymiar' and q.klucz[-1]=='glebokosc':
                    w=replace(w,dowod_przekroju='glebokosc'); opis=f'Głębokość od płaskiego wlotu do dna {q.klucz[1][0]} {q.klucz[1][1]}: {napis}'
                wpisy[k]=(w,q.refs,opis); alternatywy_kand[k]=q.alternatywy
        except ZmianaModelu: raise
        except Exception as e:
            # Nie zatwierdzamy częściowo zbudowanego planu wadliwego widoku.
            for k in kand[poczatek:]: wpisy.pop(k,None)
            del kand[poczatek:]
            inw[('kontrola_widoku',v.Name,'geometria')]='Nie ukończono analizy widoku: '+v.Label
            uwagi.append(f'{v.Label}: pominięty widok — {e}')
    # Drugi przebieg: szczegół dziedziczy wyłącznie dowody potwierdzone na bazie,
    # nie jej indeksy krawędzi. Wybór wspólnych kluczy eliminuje duplikaty.
    for v in szczegoly:
        try:
            from rt_wymiary_szczegolu_cad import przygotuj
            nowe,kom=przygotuj(v,widoki,kand,wpisy,sprawdz_natywny,stan_pomiaru)
            for k,w in nowe: kand.append(k); wpisy[k]=w
            uwagi.extend(kom)
        except Exception as e:
            inw[('kontrola_widoku',v.Name,'szczegol')]='Nie ukończono analizy szczegółu: '+v.Label
            uwagi.append(f'{v.Label}: pominięty szczegół — {e}')
    if not any(not pomocnicza(v) for v in widoki.values()): inw[('kontrola_widoku',page.Name,'brak')]='Brak widoków do analizy: '+page.Label
    from rt_plan_calego import konflikty_referencji
    from dataclasses import replace
    kol=konflikty_referencji(kand,lambda k:wpisy[k][0].rodzaj,lambda k:alternatywy_kand.get(k,()))
    for j,k in enumerate(kand):
        if k in kol:
            nowy=replace(k,stan="konflikt"); wpisy[nowy]=wpisy[k]; kand[j]=nowy
            uwagi.append(f"{k.widok}: {k.refs} — różne cechy wskazują tę samą referencję i typ wymiaru.")
    preferuj_miejsce_dlugosci(widoki,kand,wpisy)
    wybrane,kom=wybierz(kand)
    uwagi.extend(f'{k}: {s}' for k,s in kom)
    # Wymagane składowe zapisujemy jawnie również wtedy, gdy natywny
    # kandydat został odrzucony. Zerowej różnicy nie wymiarujemy.
    for k,klucze in pozycje_otworow.items():
        for kl in klucze:
            inw[kl+(wybrany.Name,)]=f'{inw[("polozenie",k)]}: {"XY"[kl[2]]}, {wybrany.Label} / {kl[3]}'
    return widoki,inw,kand,wybrane,wpisy,uwagi


def preferuj_miejsce_dlugosci(widoki, kandydaci, wpisy):
    """Przy równoważnych długościach wybierz widok z miejscem na wymiar."""
    from collections import defaultdict
    from dataclasses import replace

    grupy = defaultdict(list)
    for i, k in enumerate(kandydaci):
        if k.klucz[0] == 'dlugosc' and k.stan == 'propozycja':
            grupy[k.klucz].append(i)
    for indeksy in grupy.values():
        if len(indeksy) < 2:
            continue
        bez_miejsca = []
        for i in sorted(indeksy, key=lambda i: (kandydaci[i].priorytet, kandydaci[i].widok)):
            k = kandydaci[i]
            w = wpisy[k][0]
            try:
                polozenia, _ = plan(widoki[k.widok], [w], rygorystycznie=True)
            except (ValueError, RuntimeError, AttributeError):
                break
            if w.klucz in polozenia:
                for j in bez_miejsca:
                    stary = kandydaci[j]
                    nowy = replace(stary, priorytet=k.priorytet + 1)
                    kandydaci[j] = nowy
                    wpisy[nowy] = wpisy.pop(stary)
                break
            bez_miejsca.append(i)


def raport_plan(inw,wybrane,uwagi,kandydaci=()):
    linie=['Pokrycie rozpoznanych cech, profili i rozstawów (nie pełna kontrola wykonawcza).']
    from rt_plan_calego import pokrycie_polozen
    pokrycie=pokrycie_polozen(inw,wybrane)
    # Jeden indeks zamiast wielokrotnego przeglądania wszystkich kandydatów.
    from collections import defaultdict
    grupy=defaultdict(list); polozenia=defaultdict(list)
    for q in kandydaci:
        grupy[q.klucz].append(q)
        if q.klucz[0]=='polozenie' and len(q.klucz)>2: polozenia[q.klucz[:2]].append(q)
    for k,opis in inw.items():
        p=wybrane.get(k)
        stan=('ISTNIEJE — '+p.widok if p.stan=='potwierdzony' else 'PROPOZYCJA — '+p.widok) if p else 'DO UZUPEŁNIENIA'
        if k[0]=='kontrola_widoku': stan='NIEZWERYFIKOWANE'
        if k in pokrycie: stan='BAZA — '+('pokryte' if pokrycie[k]=='potwierdzony' else 'propozycje w jednym rzucie')
        ks=grupy[k]+(polozenia[k] if k[0]=='polozenie' and len(k)==2 else [])
        if any(q.stan=='konflikt' for q in ks) or (ks and k[0]!='polozenie' and max(q.wartosc for q in ks)-min(q.wartosc for q in ks)>TOL_POZ):
            stan='KONFLIKT — wymaga sprawdzenia'
        linie.append(f'{stan}: {opis}')
    if not inw: linie.append('Nie uzyskano potwierdzonego inwentarza cech. Nie oznacza to kompletności.')
    linie.extend(['','Uwagi:']+list(dict.fromkeys(uwagi)))
    return '\n'.join(linie)


def podpis_plan(wybrane,wpisy):
    return tuple(sorted((repr(k),v.widok,v.refs,v.stan,v.wartosc,wpisy[v][0].a,wpisy[v][0].b,wpisy[v][0].format_spec,repr(wpisy[v][0].dowod_oznaczenia),wpisy[v][0].zapis_bazy,getattr(wpisy[v][0],'dowod_przekroju','')) for k,v in wybrane.items()))


def zastosuj_grupy(widoki,wybrane,wpisy):
    """Niezależna transakcja na widok. Przed zapisem ponownie sprawdza
    referencje w układzie modelu i odczyt stanu dokumentu, a nie tylko wartość.
    Brak miejsca lub błąd nie kasuje innych, poprawnych grup.
    """
    grupy={}
    for p in wybrane:
        if p.stan=='propozycja': grupy.setdefault(p.widok,[]).append((p,wpisy[p]))
    wyniki=[]
    for n,para in grupy.items():
        try:
            v=widoki[n]; s=float(v.getScale())
            page=arkusz_widoku(v)
            if getattr(page,'RTPunktKontrolny',''):
                from rt_punkt_kontrolny_cad import blokada
                blokada(page)
            if not isfinite(s) or s<=0 or any(x in list(o.State) for o in [v,*v.Source] for x in ('Touched','Invalid','Error')):
                raise ValueError('Widok lub źródło zmieniło stan; ponów plan.')
            grupa=[]; aktualne=None; pozycje_aktualne=None; przekroj_aktualny=None; kieszenie_aktualne=None
            for p,(w,rr,_) in para:
                if w.dowod_oznaczenia is not None and w.dowod_oznaczenia.rodzaj=='faza45':
                    if any(w2.rodzaj=='DistanceY' and p2.klucz[:2]==p.klucz[:2] and set(rr)==set(rr2) for p2,(w2,rr2,_) in para):
                        raise ValueError('Wybierz zwarty opis fazy albo obie zwykłe składowe, nie oba warianty.')
            for p,(w,refs,opis) in para:
                if p.klucz[0]=='polozenie' and (getattr(page,'RTBazaPolozenia','') or w.zapis_bazy):
                    from rt_baza_zapisana_cad import odczytaj
                    if getattr(page,'RTBazaPolozenia','')!=w.zapis_bazy:
                        raise ValueError('Zmieniono zapisaną bazę; ponów plan.')
                    vb,rb=odczytaj(page)
                    if not ten_sam(v,vb) or rb not in refs: raise ValueError('Niezgodna baza położenia.')
                q=Pomiar(p.klucz,w.rodzaj,refs,tuple(t/s for t in w.a),tuple(t/s for t in w.b),w.wartosc)
                if not sprawdz_natywny(v,q): raise ValueError(f'{refs}: zmieniła się referencja; ponów plan.')
                if p.klucz[0]=='rozstaw_liniowy':
                    from rt_rozstawy import planuj_rozstawy
                    shape,zs,_,pas,_,c,normalna,x,_=kontekst(v)
                    konce=[(u.Point.x/s,u.Point.y/s) for e in krawedzie_rzutu(v.getVisibleEdges) for u in e.Vertexes]
                    w3=[rzutuj(xyz(u.Point),c,normalna,x) for u in shape.Vertexes]
                    pomiary,_=planuj_rozstawy(zs,pas,punkty_widoku(v),konce,w3,c,normalna,x)
                    aktualny=next((a for a in pomiary if a.klucz==q.klucz),None)
                    if aktualny is None or not zgodny_aktualny_pomiar(v,aktualny,q) or stan_pomiaru(v,aktualny,luki_widoku(v))!='propozycja':
                        raise ValueError('Zmienił się rozstaw osi lub pojawił się wymiar; ponów plan.')
                if p.klucz[0]=='kieszen':
                    # Sama długość krawędzi nie potwierdza już tej samej cechy.
                    # Ponawiamy dowód objętościowy BREP oraz dopasowanie HLR.
                    if kieszenie_aktualne is None:
                        from rt_kieszenie_cad import odczytaj_kieszenie
                        from rt_kieszenie import planuj_kieszenie, planuj_glebokosc_przekroju, planuj_glebokosc_ukryta
                        if getattr(v,'TypeId','')=='TechDraw::DrawViewSection':
                            from rt_przekroje_cad import kontekst_przekroju
                            geo={}; kontekst_przekroju(v,{},geo)
                            ks,_=odczytaj_kieszenie(geo['shape'])
                            pp=planuj_glebokosc_przekroju(v.BaseView.Source[0].Name,ks,geo['widoczne'],geo['przeciecie'],geo['centrum'],geo['n'],geo['x'])
                        else:
                            shape,_,_,_,_,c,n,x,_=kontekst(v)
                            ks,_=odczytaj_kieszenie(shape)
                            odc=[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)]
                            pp=planuj_kieszenie(v.Source[0].Name,ks,odc,c,n,x)
                            if ks:
                                ukryte=[Odcinek(r,a,b) for r,a,b in proste_ukryte(v)]
                                zajete={pomiar.klucz for pomiar in pp}
                                pp.extend(pomiar for pomiar in planuj_glebokosc_ukryta(v.Source[0].Name,ks,ukryte,c,n,x)
                                          if pomiar.klucz not in zajete)
                        kieszenie_aktualne={z.klucz:z for z in pp}
                    pp=kieszenie_aktualne.get(p.klucz)
                    if pp is None or not zgodny_aktualny_pomiar(v,pp,q) or stan_pomiaru(v,pp,luki_widoku(v))!='propozycja':
                        raise ValueError('Zmieniła się kieszeń lub pojawił się wymiar; ponów plan.')
                if p.klucz[0]=='polozenie':
                    if pozycje_aktualne is None:
                        shape,zs,_,pas,_,c,n,x,_=kontekst(v)
                        konce=[(u.Point.x/s,u.Point.y/s) for e in krawedzie_rzutu(v.getVisibleEdges) for u in e.Vertexes]
                        w3=[rzutuj(xyz(u.Point),c,n,x) for u in shape.Vertexes]
                        pp,_,_=pozycje(zs,pas,punkty_widoku(v),p.klucz[3],konce,w3)
                        from rt_kieszenie_cad import odczytaj_kieszenie
                        from rt_polozenie_kieszeni import planuj_polozenia
                        pk=[]
                        try:
                            ks,_=odczytaj_kieszenie(shape)
                            odc=[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)]
                            pk,_,_=planuj_polozenia(v.Source[0].Name,ks,odc,punkty_widoku(v),p.klucz[3],konce,[xyz(u.Point) for u in shape.Vertexes],c,n,x)
                        except (ValueError,RuntimeError,TypeError,AttributeError):
                            pass  # bez dowodu nie będzie nowego wymiaru kieszeni
                        pozycje_aktualne={z.klucz+(v.Name,):z for z in [*pp,*pk]}
                    pp=pozycje_aktualne.get(p.klucz)
                    if pp is None or pp.refs!=q.refs or pp.rodzaj!=q.rodzaj or abs(pp.wartosc-q.wartosc)>TOL_POZ or dist(pp.a,q.a)>TOL_POZ or dist(pp.b,q.b)>TOL_POZ or stan_pomiaru(v,pp,luki_widoku(v))!='propozycja':
                        raise ValueError('Zmieniło się położenie cechy lub pojawił się wymiar; ponów plan.')
                if getattr(w,'dowod_przekroju',''):
                    from rt_przekroje_cad import kontekst_przekroju
                    if przekroj_aktualny is None:
                        geo={}; zs,pp,_=kontekst_przekroju(v,{},geo)
                        przekroj_aktualny=(zs,pp,geo)
                    zs,pp,geo=przekroj_aktualny
                    if w.dowod_przekroju=='dlugosc':
                        pas=[a for a in pp if a.klucz==q.klucz and a.klucz in geo.get('dlugosci_zewnetrzne',set())]
                    elif w.dowod_przekroju=='glebokosc':
                        from rt_profile_cad import odczytaj
                        from rt_profile_obrotowe import rozpoznaj
                        from rt_wymiary_profili import planuj_profile
                        sc=odczytaj(geo['shape']); pr,_=rozpoznaj(sc)
                        pp1,_=planuj_profile(q.klucz[1][0],pr,sc,zs,geo['widoczne'],geo['punkty'],geo['centrum'],geo['n'],geo['x'],geo['przeciecie'])
                        pas=[a for a in pp1 if a.klucz==q.klucz]
                    else: raise ValueError('Nieznany dowód przekroju.')
                    if len(pas)!=1 or not zgodny_aktualny_pomiar(v,pas[0],q) or stan_pomiaru(v,pas[0],luki_widoku(v))!='propozycja':
                        raise ValueError('Utracono dowód przekroju lub pojawił się wymiar; ponów plan.')
                if w.dowod_oznaczenia is not None:
                    if w.dowod_oznaczenia.rodzaj=='srednica_przekroju':
                        if przekroj_aktualny is None:
                            if getattr(v,'TypeId','')=='TechDraw::DrawViewSection':
                                from rt_przekroje_cad import kontekst_przekroju
                                geo={}; zs,pp,_=kontekst_przekroju(v,{},geo)
                            else:
                                # Rzut wzdłużny: ten sam dowód liczony od nowa z BREP i HLR.
                                from rt_srednice_boczne_cad import srednice_boczne
                                shape,zs,_,_,_,c,normalna,x,_=kontekst(v)
                                pp,ds_b,_=srednice_boczne(shape,zs,[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)],
                                                          punkty_widoku(v),c,normalna,x)
                                geo={'dowody_srednic':ds_b}
                            przekroj_aktualny=(zs,pp,geo)
                        _,pp,geo=przekroj_aktualny
                        ds=geo.get('dowody_srednic',{}).get(p.klucz,{})
                        pas=[a for a in pp if a.klucz==q.klucz]
                        if ds.get(tuple(sorted(refs)))!=w.dowod_oznaczenia or len(pas)!=1 or not zgodny_aktualny_pomiar(v,pas[0],q) or stan_pomiaru(v,pas[0],luki_widoku(v),ds)!='propozycja':
                            raise ValueError('Zmienił się dowód średnicy przekroju; ponów plan.')
                        grupa.append((w,refs,opis)); continue
                    if w.dowod_oznaczenia.rodzaj=='faza45':
                        from rt_oznaczenia_faz_cad import aktualne_fazy
                        para_fazy=aktualne_fazy(v,sprawdz_natywny).get(p.klucz)
                        if para_fazy is None or para_fazy[2]!=w.dowod_oznaczenia:
                            raise ValueError('Zmieniła się faza; ponów plan.')
                        dx,dy,df=para_fazy
                        if any(stan_pomiaru(v,pom,luki_widoku(v))!='propozycja' for pom in (dx,dy)):
                            raise ValueError('Pojawił się wymiar składowej fazy; ponów plan.')
                        grupa.append((w,refs,opis)); continue
                    if aktualne is None:
                        from rt_oznaczenia_rozstawow_cad import aktualne_dowody
                        aktualne=aktualne_dowody(v,sprawdz_natywny)
                    if aktualne.get(p.klucz,{}).get(tuple(sorted(refs)))!=w.dowod_oznaczenia:
                        raise ValueError('Zmieniła się grupa otworów; ponów plan.')
                    from dataclasses import replace
                    # Wymiar na równoważnej parze mógł powstać po analizie planu.
                    # Nie dokładamy drugiego wymiaru tej samej grupy.
                    altern=tuple(d.refs for d in aktualne[p.klucz].values() if set(d.refs)!=set(refs))
                    q=replace(q,alternatywy=altern)
                    if stan_pomiaru(v,q,luki_widoku(v),aktualne[p.klucz])!='propozycja':
                        raise ValueError('Pojawił się wymiar rozstawu; ponów plan.')
                grupa.append((w,refs,opis))
            xy,brak=plan(v,[w for w,_,_ in grupa],rygorystycznie=True)
            zastapiono=False
            if brak and any(w.dowod_oznaczenia is not None for w,_,_ in grupa):
                # Zwięzły opis jest opcją, nie powodem utraty pomiaru. Gdy długi
                # tekst nie mieści się na arkuszu, porównujemy zwykłe wymiary.
                from dataclasses import replace
                from rt_format_wymiaru import format_liczbowy
                zwykle=[]
                for w,rr,opis in grupa:
                    d=w.dowod_oznaczenia
                    if d is not None and d.rodzaj in ('faza45','srednica_przekroju'):
                        zwykle.append((w,rr,opis)); continue
                    if d is not None:
                        napis,fmt=format_liczbowy(w.wartosc,w.rodzaj,d.pcd)
                        w=replace(w,napis=napis,format_spec=fmt,dowod_oznaczenia=None)
                        opis=opis.rsplit(': ',1)[0]+': '+napis
                    zwykle.append((w,rr,opis))
                xy0,brak0=plan(v,[w for w,_,_ in zwykle],rygorystycznie=True)
                if len(xy0)>len(xy):
                    xy,brak,grupa=xy0,brak0,zwykle; zastapiono=True
            # Transakcje poszczególnych pomiarów: wadliwa referencja lub
            # napis nie może wycofać innych prawidłowych wymiarów tego rzutu.
            now=utworz_wymiary(v,grupa,xy) if not xy else []; odrzucone=[]
            for w,refs,opis in grupa:
                if w.klucz not in xy: continue
                try:
                    if any(t in o.State for o in [v,*v.Source] for t in ('Invalid','Error','Touched')):
                        raise ValueError('Model lub rzut wymaga ponownego przeliczenia.')
                    # Wartość i napis są niezależnie odczytywane po zapisie.
                    now.extend(utworz_wymiary(v,[(w,refs,opis)],xy))
                except Exception as e: odrzucone.append(f'{v.Label}: {opis} — {e}')
            wyniki.extend(odrzucone)
            wyniki.append(f'{v.Label}: dodano {len(now)}, bez miejsca {len(brak)}.'+
                (' Zastosowano zwykłe wymiary, aby zachować pokrycie.' if zastapiono else ''))
        except Exception as e: wyniki.append(f'{n}: nie wykonano — {e}')
    return wyniki


def propozycje_baz(page, preferowany=None):
    """Proponujemy tylko geometryczny narożnik, nie bazę funkcjonalną."""
    from rt_bazy import proponuj_bazy
    wynik=[]; pamiec={}; widoki=widoki_strony(page)
    if len(widoki)>12: return []
    from rt_wymiary import obwiednia_z_geometrii
    for v in widoki:
        if preferowany is not None and not ten_sam(v,preferowany): continue
        try:
            shape,zs,_,pas,_,c,n,x,_=kontekst(v,pamiec)
            odc=[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)]
            konce=[(q.Point.x/v.getScale(),q.Point.y/v.getScale()) for e in krawedzie_rzutu(v.getVisibleEdges) for q in e.Vertexes]
            w3=[rzutuj(xyz(q.Point),c,n,x) for q in shape.Vertexes]
            obw=obwiednia_z_geometrii(v)
            if obw is None: continue
            from rt_kieszenie_cad import odczytaj_kieszenie
            from rt_polozenie_kieszeni import planuj_polozenia
            try: ks,_=odczytaj_kieszenie(shape)
            except (ValueError,RuntimeError,TypeError,AttributeError): ks=[]
            punkty=punkty_widoku(v); wierzcholki=[xyz(q.Point) for q in shape.Vertexes]
            def dodatkowe(ref):
                return planuj_polozenia(v.Source[0].Name,ks,odc,punkty,ref,konce,wierzcholki,c,n,x)
            for b in proponuj_bazy(zs,pas,punkty,odc,konce,w3,tuple(t/v.getScale() for t in obw),dodatkowe=dodatkowe):
                wynik.append((v,*b))
        except Exception: continue
    return sorted(wynik,key=lambda b:(-b[3],-b[4],b[0].Name))


class PlanArkusza:
    def GetResources(self):
        import os
        return {'MenuText':'Plan wymiarów całego arkusza', 'ToolTip':'Wybierz arkusz lub rzut; opcjonalnie wskaż wierzchołek bazowy. Propozycje średnic, długości, położeń i głębokości z modelu 3D.', 'Pixmap':os.path.join(os.path.dirname(__file__),'ikona_cechy.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelectionEx()
            if len(zaz)!=1: raise ValueError('Zaznacz jeden arkusz, rzut albo wierzchołek bazowy na rzucie.')
            o=zaz[0].Object; v=None; baza=None
            if o.isDerivedFrom('TechDraw::DrawPage'): page=o
            elif o.isDerivedFrom('TechDraw::DrawViewPart'):
                v=o; page=arkusz_widoku(o); pod=list(zaz[0].SubElementNames)
                if len(pod)==1 and pod[0].startswith('Vertex'): baza=pod[0]
            else: raise ValueError('Zaznaczenie nie należy do arkusza TechDraw.')
            if page is None: raise ValueError('Nie znaleziono arkusza.')
            if baza is None and not getattr(page,'RTBazaPolozenia',''):
                bazy=propozycje_baz(page,v)
                if bazy:
                    opisy=['Bez automatycznej bazy']+[f'{w.Label}: {r}, narożnik ({xy[0]:g}, {xy[1]:g}) ({ile} cech, {liczba} wymiarów)' for w,r,xy,ile,liczba in bazy]
                    wybor,ok=Q.QInputDialog.getItem(Gui.getMainWindow(),'Baza geometryczna','Potwierdź proponowaną bazę geometryczną. Nie jest to automatycznie baza funkcjonalna:',opisy,1,False)
                    if not ok: return
                    if wybor!=opisy[0]: v,baza,*_=bazy[opisy.index(wybor)-1]
            wid,inw,kand,wyb,wpisy,uw=przygotuj_arkusz(page,v,baza)
            dialog=Q.QDialog(Gui.getMainWindow()); dialog.setWindowTitle('Plan wymiarów całego arkusza'); dialog.resize(780,600)
            lay=Q.QVBoxLayout(dialog); info=Q.QLabel('Zatwierdź potrzebne propozycje. Położenia od bazy wymagają wskazanego lub potwierdzonego rzeczywistego wierzchołka rzutu. Istniejące wymiary pozostają bez zmian.'); info.setWordWrap(True); lay.addWidget(info)
            lista=Q.QListWidget(); lay.addWidget(lista)
            propo=[p for p in wyb.values() if p.stan=='propozycja']
            for p in propo:
                it=Q.QListWidgetItem(wid[p.widok].Label+' — '+wpisy[p][2]); it.setFlags(it.flags()|QtCore.Qt.ItemIsUserCheckable); it.setCheckState(QtCore.Qt.Checked); lista.addItem(it)
            ed=Q.QPlainTextEdit(raport_plan(inw,wyb,uw,kand)); ed.setReadOnly(True); lay.addWidget(ed)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.button(Q.QDialogButtonBox.Ok).setEnabled(bool(propo)); b.accepted.connect(dialog.accept); b.rejected.connect(dialog.reject); lay.addWidget(b)
            if not dialog.exec_(): return
            if App.ActiveDocument is None or App.ActiveDocument.Name!=page.Document.Name: raise ValueError('Zmieniono dokument.')
            wid2,_,_,wyb2,wpisy2,_=przygotuj_arkusz(page,v,baza)
            if podpis_plan(wyb,wpisy)!=podpis_plan(wyb2,wpisy2): raise ValueError('Zmieniono geometrię lub wymiary. Ponów plan.')
            wybrane=[wyb2[p.klucz] for i,p in enumerate(propo) if lista.item(i).checkState()==QtCore.Qt.Checked]
            wyniki=zastosuj_grupy(wid2,wybrane,wpisy2)
            Q.QMessageBox.information(Gui.getMainWindow(),'Plan wymiarów', '\n'.join(wyniki) or 'Nie wybrano wymiarów.')
        except Exception as e: komunikat('Plan wymiarów całego arkusza',e)
