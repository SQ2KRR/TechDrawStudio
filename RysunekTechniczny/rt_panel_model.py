"""Niezależna od Qt logika wspólnego panelu i obliczeniowego podglądu układu."""
from rt_uklad import FORMATY, uklad_zwarty, opis_skali
from rt_szablony import svg

GRUPY = (
    ('Arkusz i układ', (('RT_Nowy','Nowy — okno klasyczne'),('RT_RozmiescArkusz','Skala i rozmieszczenie'),('RT_RozmiescUzupelnienia','Rozmieść przekroje i szczegóły'))),
    ('Rzuty, przekroje i szczegóły', (('TechDraw_SectionView','Przekrój'),('RT_Szczegol','Szczegół powiększony (od 2:1)'),('RT_AutoSzczegoly','Zaproponuj szczegóły'),('RT_AutoPrzekroje','Zaproponuj dodatkowe przekroje'),('TechDraw_DetailView','Szczegół — klasyczny'))),
    ('Wymiarowanie', (('RT_PlanArkusza','Plan wymiarów całego arkusza'),('RT_PlanDokumentacji','Plan wymiarów kilku arkuszy'),('RT_OpracujArkusze','Opracuj istniejące arkusze'),('RT_ZwarteRozstawy','Zwarte rozstawy otworów'),('RT_BazaPolozenia','Baza wymiarowa cech'),('RT_ZwarteFazy','Zwarte fazy 45°'),('RT_Wymiary3D','Wymiaruj z modelu 3D'),('RT_Gabaryty','Gabaryty'),('RT_Cechy','Wymiaruj cechy'),('RT_Katy','Wymiaruj kąty'),('RT_Okregi','Średnica / promień wskazaniem'),('RT_Wskaznik','Wymiar wskazaniem'),('TechDraw_DiameterDimension','Średnica'),('TechDraw_RadiusDimension','Promień'),('TechDraw_HorizontalDimension','Poziomy'),('TechDraw_VerticalDimension','Pionowy'),('TechDraw_HorizontalExtentDimension','Gabaryt poziomy'),('TechDraw_VerticalExtentDimension','Gabaryt pionowy'),('TechDraw_LengthDimension','Długość'),('TechDraw_Dimension','Wymiar natywny'),('RT_UkladWymiarow','Uporządkuj wymiary'),('RT_KorektaKolizji','Korekta kolizji arkusza'),('RT_Czulosc','Czułość wskazywania'))),
    ('Gwinty i osie', (('RT_Gwint','Oznacz gwint'),('RT_Osie','Osie i środki'),('TechDraw_ExtensionThreadHoleSide','Gwint wewnętrzny — bok'),('TechDraw_ExtensionThreadHoleBottom','Gwint wewnętrzny — czoło'),('TechDraw_ExtensionThreadBoltSide','Gwint zewnętrzny — bok'),('TechDraw_ExtensionThreadBoltBottom','Gwint zewnętrzny — czoło'))),
    ('Dane wykonawcze i kontrola', (('RT_Wymagania','Wymagania wykonawcze'),('RT_DecyzjeTechnologiczne','Decyzje technologiczne'),('RT_Kontrola','Kontrola rysunku'),('RT_PunktKontrolny','Zapisz punkt kontrolny rewizji'),('RT_OdbiorWykonawczy','Odbiór dokumentacji'),('RT_MinimumRzutow','Minimalny zestaw rzutów (audyt)'),('RT_RozpoznanieDodatkowe','Rozpoznanie dodatkowych cech'),('RT_AudytZapisu','Sprawdź zapis FCStd na kopii'),('RT_ProxyIlustracja','Uproszczona ilustracja SVG'))),
    ('Eksport', (('TechDraw_ExportPageSVG','Eksport SVG'),('TechDraw_ExportPageDXF','Eksport DXF'))),
)


NATYWNE_WYMIARY = tuple((i,n) for _, grupa in GRUPY for i,n in grupa
                        if i.startswith("TechDraw_") and i.endswith("Dimension"))
GRUPY = tuple((n, tuple(("RT_Bezpieczny_"+i if (i,t) in NATYWNE_WYMIARY else i,t)
                       for i,t in grupa)) for n,grupa in GRUPY)

def planuj(rozmiary, parametry):
    p=parametry
    plan=uklad_zwarty(*rozmiary,p['lewy'],p['gora'],p['przekroj'],p['format_arkusza'],
        p['styl'],p['pion'],p['skala'],p['wypelnij'],p['rezerwa'],p['odstep_min'],p.get('preferuj_mniejszy',True) and not p['wypelnij'])
    plan['tabliczka']=p.get('tabliczka','standard')
    return plan


def podglad(rozmiary, parametry, plan=None, wyglad=None):
    """Prawdziwy szablon i obwiednie z tego samego planu, nie render geometrii CAD."""
    p=parametry
    plan=plan or planuj(rozmiary,p)
    W,H=FORMATY[plan['format']]; W,H=(H,W) if p['pion'] else (W,H)
    from rt_rzutowanie import plan_metody
    metoda=wyglad.metoda if wyglad else 'E'; plan=plan_metody(plan,metoda)
    w,h,d=rozmiary; s=plan['skala']; x,y=plan['x'],plan['y']
    ob=[(x,y,w*s,h*s,'Przód')]
    from rt_uklad import polozenia_rzutow
    xy=polozenia_rzutow(plan,rozmiary,metoda)
    if p['lewy']: ob.append((x+xy['Left'][0],y+xy['Left'][1],d*s,h*s,'Lewy'))
    if p['gora']: ob.append((x+xy['Top'][0],y+xy['Top'][1],w*s,d*s,'Góra'))
    if p['przekroj']:
        ob.append((plan['sx'],plan['sy'],(d if p['przekroj']=='Pionowy' else w)*s,(h if p['przekroj']=='Pionowy' else d)*s,'Przekrój'))
    elementy=[]
    for X,Y,a,b,n in ob:
        elementy.append(f'<rect x="{X-a/2}" y="{H-Y-b/2}" width="{a}" height="{b}" fill="none" stroke="#334b60" stroke-width="0.6"/>')
        # Nie wyprowadzaj etykiety poza obwiednię mikroskopijnego rzutu.
        etykieta=n if a>=len(n)*1.8+2 and b>=6 else ''
        elementy.append(f'<text x="{X}" y="{H-Y+1}" font-size="3" text-anchor="middle" fill="#334b60">{etykieta}</text>')
    if wyglad is not None:
        from rt_wyglad import szablon_wlasny
        if wyglad.styl!=p['styl']: raise ValueError('Niezgodny styl podglądu.')
        szablon=szablon_wlasny(plan['format'],p['pion'],p.get('tabliczka','standard'),wyglad,podglad=True)
    else: szablon=svg(plan['format'],p['styl'],p['pion'],tabliczka=p.get('tabliczka','standard'))
    return szablon.replace('</svg>','\n'.join(elementy)+'</svg>')
