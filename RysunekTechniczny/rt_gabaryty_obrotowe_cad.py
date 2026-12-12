"""Ograniczona korekta nowych gabarytów, po rzeczywistym odczycie średnic."""
from rt_gabaryty_obrotowe import srednice_zewnetrzne,gabaryt_srednicy


def uporzadkuj(strony,obs,nowe):
    from rt_bryla import ksztalt_globalny,ten_sam,osie_widoku
    from rt_cechy_cad import analizuj_ksztalty,analizuj_zespoly_ksztaltow
    from rt_plan_dokumentacji_cad import przygotuj
    from rt_proces import sprawdzone_wybrane
    from rt_proces_cad import gotowy
    from rt_wymiary import nieprzesuniety
    from rt_przekroje import format_pomiaru
    from rt_format_wymiaru import zgodny_napis
    from rt_punkt_kontrolny_cad import podpis_stron
    from rt_warsztat import widoki_strony
    if len(obs)!=1 or not strony: return 0
    doc=obs[0].Document; shape=ksztalt_globalny(obs[0]); n=obs[0].Name
    cechy,_=analizuj_ksztalty([(n,shape)])
    # Nie wymagamy bryły czysto obrotowej: wałek ze spłaszczeniem też ma średnice,
    # które zastępują gabaryt. Warunek skrajnych położeń sprawdza gabaryt_srednicy.
    if not shape.isValid() or len(shape.Solids)!=1: return 0
    zespoly=analizuj_zespoly_ksztaltow({n:shape},cechy)
    podpis=podpis_stron(strony)
    def sprawdz():
        for p in strony: gotowy(p)
        plan=przygotuj(strony)
        return srednice_zewnetrzne(zespoly,{k:w.wartosc for k,w in sprawdzone_wybrane(plan).items() if k in plan[1] and w.stan=='potwierdzony'})
    dowod=sprawdz()
    if not dowod or podpis_stron(strony)!=podpis: return 0
    from rt_bryla import obwiednia_rzutu
    from rt_geometria import skalarny
    wid={v.Name:v for p in strony for v in widoki_strony(p)}; usuwane=[]
    for nazwa in sorted(nowe):
        d=doc.getObject(nazwa)
        if d is None or d.TypeId!='TechDraw::DrawViewDimExtent': continue
        try:
            vname,k=getattr(d,'RTGabaryt','').rsplit(':',1); k=int(k); v=wid[vname]
            if k not in (0,1) or int(d.DirExtent)!=k or not nieprzesuniety(d): continue
            if len(v.Source)!=1 or not ten_sam(v.Source[0],obs[0]): continue
            rr=list(d.References2D or [])
            if len(rr)!=1 or not ten_sam(rr[0][0],v) or any(rr[0][1]): continue
            if str(d.MeasureType)!='Projected' or any(t in d.State for t in ('Error','Invalid','Touched')): continue
            if any(bool(getattr(d,t,False)) for t in ('Arbitrary','ArbitraryTolerances','TheoreticalExact','ShowSupplementary','Inverted','RTGwint','RTGwintPomiar')): continue
            if any(abs(float(getattr(d,t,0)))>1e-12 for t in ('OverTolerance','UnderTolerance')): continue
            typ=('DistanceX','DistanceY')[k]; wartosc=abs(float(d.getRawValue()))
            if not format_pomiaru(str(d.FormatSpec),typ) or not zgodny_napis(d.getText(),typ,wartosc): continue
            osie=osie_widoku(v.Direction,v.XDirection); u=tuple(osie[k])
            rozm,srodek=obwiednia_rzutu([shape],v.Direction,v.XDirection)
            c=skalarny(tuple(srodek),u); zakres=(c-rozm[k]/2,c+rozm[k]/2)
            if gabaryt_srednicy(dowod,u,wartosc,zakres): usuwane.append(d.Name)
        except (ValueError,TypeError,AttributeError,RuntimeError,KeyError): continue
    if not usuwane: return 0
    doc.openTransaction('Uporządkowanie gabarytów obrotowych')
    try:
        if podpis_stron(strony)!=podpis: raise ValueError('Model zmienił się przed korektą.')
        for nazwa in usuwane: doc.removeObject(nazwa)
        doc.recompute()
        if sprawdz()!=dowod or podpis_stron(strony)!=podpis: raise ValueError('Nie potwierdzono zachowania średnicy po korekcie.')
        doc.commitTransaction(); return len(usuwane)
    except Exception:
        doc.abortTransaction(); raise
