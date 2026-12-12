"""Kreskowanie ilustracyjne z widocznych trójkątów modelu, bez zmian B-Rep.
Nie jest kreskowaniem przekroju ani dowodem materiału.
"""
from math import ceil, floor, sqrt, isfinite, hypot


def kreski_cienia(trojkaty, granice, rozdzielczosc=160, styl='leonardo', tylko_forma=False):
    """XYZ w osiach rzutu, większe Z bliżej obserwatora. Wynik w XY rzutu."""
    if styl not in ('leonardo','tesla','edison'): raise ValueError('Nieznany profil cienia.')
    x0,x1,y0,y1=granice
    if not all(isfinite(q) for q in granice) or min(x1-x0,y1-y0)<=0 or not 32<=rozdzielczosc<=240:
        raise ValueError('Nieprawidłowa obwiednia ilustracji.')
    if len(trojkaty)>30000: raise ValueError('Za złożona geometria cieniowania.')
    krok=max(x1-x0,y1-y0)/rozdzielczosc
    nx=ceil((x1-x0)/krok); ny=ceil((y1-y0)/krok)
    glebia=[float('-inf')]*(nx*ny); cien=[0.]*(nx*ny); normalne=[None]*(nx*ny)
    for t in trojkaty:
        if len(t)!=3 or any(len(p)!=3 or not all(isfinite(q) for q in p) for p in t): raise ValueError('Nieprawidłowy trójkąt.')
        a,b,c=t; u=tuple(b[i]-a[i] for i in range(3)); v=tuple(c[i]-a[i] for i in range(3))
        normalna=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]); nz=normalna[2]
        dl=sqrt(sum(q*q for q in normalna))
        if abs(nz)<1e-12 or dl<1e-12: continue
        # Wybieramy normalną skierowaną do obserwatora. Światło od lewej z góry.
        znak=1 if nz>0 else -1
        jasnosc=max(0.,min(1.,znak*(-.48*normalna[0]+.62*normalna[1]+.62*nz)/dl))
        sila=.15+.85*(1-jasnosc)
        xa=max(0,floor((min(p[0] for p in t)-x0)/krok)); xb=min(nx-1,floor((max(p[0] for p in t)-x0)/krok))
        ya=max(0,floor((min(p[1] for p in t)-y0)/krok)); yb=min(ny-1,floor((max(p[1] for p in t)-y0)/krok))
        for j in range(ya,yb+1):
            dy=y0+(j+.5)*krok-a[1]
            for i in range(xa,xb+1):
                dx=x0+(i+.5)*krok-a[0]
                l=(dx*v[1]-dy*v[0])/nz; m=(u[0]*dy-u[1]*dx)/nz
                if l<0 or m<0 or l+m>1: continue
                z=a[2]+l*u[2]+m*v[2]; k=j*nx+i
                if z>glebia[k]:
                    glebia[k]=z; cien[k]=sila
                    normalne[k]=tuple(znak*q/dl for q in normalna)
    granice_cienia=maskuj_granice(normalne, glebia, nx, ny, krok)
    for k, bezpieczna in enumerate(granice_cienia):
        if not bezpieczna: cien[k]=0.
    def punkt(i,j): return (x0+(i+.5)*krok,y0+(j+.5)*krok)
    wynik=[]
    krzywe, obszar = krzywizna_kreski(normalne, cien, nx, ny, limit_krokow=36 if styl=='leonardo' else min(96,2*max(nx,ny)))
    if tylko_forma: return tuple((punkt(*a),punkt(*b)) for a,b in krzywe)
    # Warstwy o rosnącej gęstości w cieniu. Odcinki tylko wewnątrz
    # widocznej powierzchni; sąsiedztwo chroni granice i otwory.
    # W Leonardo druga, przeciwna rodzina kresek pogłębia najciemniejsze partie.
    def warstwa(kierunek, odstep, faza, prog, pomin_krzywe=False):
        dolna=-ny+1 if kierunek==1 else 0
        gorna=nx if kierunek==1 else nx+ny-1
        for stala in range(dolna+faza,gorna,odstep):
            pocz=None; kon=None
            for j in range(ny):
                i=kierunek*j+stala
                dobry=0<i<nx-1 and 0<j<ny-1 and all(cien[(j+dj)*nx+i+di]>=prog for di,dj in ((0,0),(-1,0),(1,0),(0,-1),(0,1)))
                if dobry and pomin_krzywe and (i,j) in obszar: dobry=False
                # Nie łącz sąsiadów po przekątnej przez wąską szczelinę.
                if dobry and pocz is not None and not all(cien[v*nx+u]>=prog for u,v in ((i-kierunek,j),(i,j-1))):
                    if pocz!=kon: wynik.append((pocz,kon))
                    pocz=None
                if dobry:
                    if pocz is None: pocz=punkt(i,j)
                    kon=punkt(i,j)
                elif pocz is not None:
                    if pocz!=kon: wynik.append((pocz,kon))
                    pocz=None
            if pocz is not None and pocz!=kon: wynik.append((pocz,kon))
    if styl=='leonardo':
        warstwa(1,8,0,.26,True)
        wynik.extend((punkt(*a),punkt(*b)) for a,b in krzywe)
        warstwa(1,8,4,.45,True)
        warstwa(1,8,2,.66,True)
        warstwa(1,8,6,.76,True)
        warstwa(-1,7,0,.83)
    else:
        wynik.extend((punkt(*a),punkt(*b)) for a,b in krzywe)
        if styl=='tesla':
            warstwa(1,12,0,.42,True)
            warstwa(1,12,6,.72,True)
        else:
            warstwa(1,16,0,.58,True)
    return tuple(wynik)


def maskuj_granice(normalne, glebia, nx, ny, krok):
    """Przerwa przy uskoku Z i ostrej zmianie normalnej, nie przy łagodnym pochyleniu.
    Test płaszczyzn stycznych z obu stron jest niezależny od skali modelu.
    W pobliżu sylwety lub przy niepewnej teselacji wolimy pominąć cień.
    """
    wynik=[False]*(nx*ny)
    for j in range(1,ny-1):
        for i in range(1,nx-1):
            k=j*nx+i; a=normalne[k]
            if a is None: continue
            dobry=True
            for di,dj in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
                l=(j+dj)*nx+i+di; b=normalne[l]
                if b is None or sum(x*y for x,y in zip(a,b))<.88:
                    dobry=False; break
                dz=(glebia[l]-glebia[k])/krok
                if max(abs(n[0]*di+n[1]*dj+n[2]*dz) for n in (a,b))>.65:
                    dobry=False; break
            wynik[k]=dobry
    return wynik


def krzywizna_kreski(normalne, cien, nx, ny, limit_krokow=36):
    """Kreski wzdłuż poziomic głębokości widocznej powierzchni.
    Normalne pochodzą z trójkątów wygrywających test zasłonięcia. Zmiany
    normalnych wykrywamy tylko wewnątrz gładkiego obszaru, nie na ostrej
    krawędzi ani w otworze. Wynik to odcinki kratownicy pikseli i ich obszar.
    """
    def n(i,j): return normalne[j*nx+i]
    def roznica(a,b): return sqrt(sum((x-y)**2 for x,y in zip(a,b)))
    def bezpieczny(i,j):
        if not (2<=i<nx-2 and 2<=j<ny-2): return False
        a=n(i,j)
        if a is None or hypot(a[0],a[1])<.17: return False
        return all(n(i+di,j+dj) is not None and cien[(j+dj)*nx+i+di]>=.26
                   and roznica(a,n(i+di,j+dj))<.32
                   for di,dj in ((0,0),(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)))
    # Dylatacja o maksymalnie trzy komórki pozwala objąć wnętrze sąsiednich
    # faset teselacji, ale nie przejść na niepowiązaną powierzchnię.
    ziarna=[]
    for j in range(2,ny-2):
        for i in range(2,nx-2):
            if not bezpieczny(i,j): continue
            a=n(i,j); b=[n(i+di,j+dj) for di,dj in ((-2,0),(2,0),(0,-2),(0,2))]
            if all(q is not None for q in b):
                d=max(roznica(a,q) for q in b)
                if .025<=d<.32: ziarna.append((i,j))
    obszar=set()
    for i,j in ziarna:
        a=n(i,j)
        for dj in range(-3,4):
            for di in range(-3,4):
                u,v=i+di,j+dj
                if bezpieczny(u,v) and roznica(a,n(u,v))<.32: obszar.add((u,v))
    if not obszar: return (),set()
    zajete=set(); wynik=[]; pokrycie=set()
    def okolica(i,j,r):
        return ((i+di,j+dj) for di in range(-r,r+1) for dj in range(-r,r+1))
    def normalna_gladka(x,y):
        i,j=floor(x),floor(y); u,v=x-i,y-j
        if not (0<=i<nx-1 and 0<=j<ny-1): return None
        skladniki=[(n(i,j),(1-u)*(1-v)),(n(i+1,j),u*(1-v)),(n(i,j+1),(1-u)*v),(n(i+1,j+1),u*v)]
        if any(a is None for a,_ in skladniki): return None
        return tuple(sum(a[k]*w for a,w in skladniki) for k in range(3))
    def slad(start, znak):
        x,y=map(float,start); punkty=[(x,y)]; odwiedzone={start}
        komorka=start; poprzedni=None
        for _ in range(limit_krokow):
            a=normalna_gladka(x,y)
            if a is None: break
            dx,dy=-a[1],a[0]; d=hypot(dx,dy)
            if d<.17: break
            dx,dy=dx/d*znak,dy/d*znak
            if poprzedni is not None:
                if dx*poprzedni[0]+dy*poprzedni[1]<0: dx,dy=-dx,-dy
                dx=.65*dx+.35*poprzedni[0]; dy=.65*dy+.35*poprzedni[1]
                d=hypot(dx,dy); dx,dy=dx/d,dy/d
            nowe=(x+dx,y+dy); p=(round(nowe[0]),round(nowe[1]))
            if p not in obszar or p in zajete: break
            if p!=komorka and p in odwiedzone: break
            # Sprawdzenie odcinka co 1/4 piksela zapobiega skrótom przez
            # granicę widocznego fragmentu. Punkty zachowują współrzędne
            # zmiennoprzecinkowe, więc kreska nie ma schodków siatki.
            if any((round(x+dx*t),round(y+dy*t)) not in obszar for t in (.25,.5,.75,1.)): break
            if p!=komorka:
                u,v=komorka
                if p[0]!=u and p[1]!=v and not ((p[0],v) in obszar and (u,p[1]) in obszar): break
                odwiedzone.add(p); komorka=p
            x,y=nowe; poprzedni=(dx,dy); punkty.append(nowe)
        return punkty
    # Najpierw ciemne partie, w nich mniejszy odstęp. Zamiast nakładać
    # proste ukośne linie na krzywiznę, zagęszczamy rodzinę kresek formy.
    nasiona=[(i,j) for j in range(2,ny-2,4)
             for i in range(2+(j//4%2)*2,nx-2,4) if (i,j) in obszar]
    nasiona.sort(key=lambda p:(-cien[p[1]*nx+p[0]],p[1],p[0]))
    for p in nasiona:
        if p in zajete: continue
        a=slad(p,-1); b=slad(p,1); linia=a[:0:-1]+b
        if len(linia)<4: continue
        wynik.extend(zip(linia,linia[1:]))
        for u,v in linia:
            i,j=round(u),round(v)
            sila=cien[j*nx+i]
            r=2 if sila>=.68 else 3 if sila>=.45 else 4
            zajete.update(okolica(i,j,r)); pokrycie.update(okolica(i,j,r+1))
    # Zastępujemy ukośną warstwę tylko tam, gdzie naprawdę powstała kreska.
    return tuple(wynik), obszar & pokrycie


def z_widoku(v, kreski, styl='leonardo'):
    """Zwykły rzut bez obrotu i perspektywy; w ortogonalnym tylko kreski formy.
    Zgodność obwiedni jest warunkiem koniecznym, nie pełnym dowodem widoczności.
    """
    izometria = bool(getattr(v,'RTIzometria',False))
    if getattr(v,'TypeId','') not in ('TechDraw::DrawViewPart','TechDraw::DrawProjGroupItem'): return ()
    if getattr(v,'Perspective',False) or getattr(v,'XSource',()) or abs(float(getattr(v,'Rotation',0)))>1e-8: return ()
    if not izometria and styl=='leonardo': return ()
    from rt_bryla import ksztalt_globalny, obwiednia_rzutu, osie_widoku
    ksztalty=[ksztalt_globalny(o) for o in v.Source]
    if not ksztalty: return ()
    _,sr=obwiednia_rzutu(ksztalty,v.Direction,v.XDirection)
    x,y,n=osie_widoku(v.Direction,v.XDirection); s=float(v.getScale())
    pts=[p for k in kreski for p in k]; granice=(min(p[0] for p in pts),max(p[0] for p in pts),min(p[1] for p in pts),max(p[1] for p in pts))
    t=[]
    for shape in ksztalty:
        punkty,siatka=shape.tessellate(.15)
        if len(siatka)+len(t)>30000: raise ValueError('Za złożona geometria cieniowania.')
        p=[((q-sr).dot(x)*s,(q-sr).dot(y)*s,(q-sr).dot(n)*s) for q in punkty]
        t.extend(tuple(p[i] for i in f) for f in siatka)
    p=[q for f in t for q in f]
    if not p: return ()
    b=(min(q[0] for q in p),max(q[0] for q in p),min(q[1] for q in p),max(q[1] for q in p))
    if any(abs(a-b)>max(.3,.015*max(granice[1]-granice[0],granice[3]-granice[2])) for a,b in zip(b,granice)):
        raise ValueError('Cieniowanie niezgodne z obwiednią rzutu.')
    if styl in ('tesla','edison'):
        from rt_kreska_analityczna import z_scian_freecad
        def rzutuj(q): return ((q-sr).dot(x)*s,(q-sr).dot(y)*s,(q-sr).dot(n)*s)
        def rzutuj_normalna(q): return (q.dot(x),q.dot(y),q.dot(n))
        wynik=z_scian_freecad(ksztalty,rzutuj,rzutuj_normalna,granice,s,styl)
        if wynik is not None: return wynik
    return kreski_cienia(t,granice,styl=styl,tylko_forma=not izometria)
