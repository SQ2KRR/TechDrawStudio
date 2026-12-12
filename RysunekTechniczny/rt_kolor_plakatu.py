"""Kolor widocznych powierzchni plakatu, bez zmiany modelu CAD.
Przezroczysty PNG osadzony w SVG; kontury i rzuty pozostają wektorowe.
"""
from base64 import b64encode
from math import sqrt
from struct import pack
from zlib import compress, crc32

KOLORY = ((66, 122, 161), (187, 111, 58), (112, 145, 130),
          (157, 151, 174), (189, 163, 91), (118, 139, 158))


def png_rgba(szer, wys, wiersze):
    def blok(typ, dane):
        return pack('>I', len(dane)) + typ + dane + pack('>I', crc32(typ + dane) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + blok(b'IHDR', pack('>IIBBBBB', szer, wys, 8, 6, 0, 0, 0))
            + blok(b'IDAT', compress(b''.join(b'\0' + w for w in wiersze), 6)) + blok(b'IEND', b''))


def kolor_sciany(sciana, tryb, kolory=KOLORY):
    k=kolory[(sciana.bryla if sciana else 0) % len(kolory)] if tryb in ('czesci','przekroj','rozstrzelony','akwarela') else kolory[0]
    if tryb=='przekroj' and sciana and sciana.cieta:
        return tuple(round(.5*c+.5*t) for c,t in zip(k,(245,192,103)))
    return k


def raster(figura, bufor, tryb, swiatlocien=True, stylizacja=None):
    """Maska z istniejącego bufora głębokości, także dla otworów i zasłonięć."""
    from rt_scena_epoki import np, SWIATLO
    paleta=KOLORY
    cien,polysk,jasnosc,krycie_modelu=.52,.19,1.,1.
    nowe=stylizacja and stylizacja['tryb'] in ('Ręczny','Automatyczny')
    if nowe:
        from rt_styl_plakatu import oswietlenie
        SWIATLO,paleta=oswietlenie(stylizacja)
        cien,polysk,jasnosc,krycie_modelu=(stylizacja[q]/100 for q in ('cien','polysk','jasnosc','krycie'))
        if not swiatlocien:
            cien=polysk=0
    # Nadpisujemy jedynie pierwszy kolor. Pozostałe części nadal rozróżnia paleta.
    if stylizacja and stylizacja.get('wlasna_barwa'):
        paleta = (tuple(bytes.fromhex(stylizacja['barwa_modelu'][1:])),) + paleta[1:]
    if np is not None:
        ident = np.asarray(bufor.ident); maska = ident >= 0
        rgba = np.zeros((*ident.shape, 4), dtype=np.uint8)
        z = np.where(maska, bufor.glebia, 0.)
        # Różniczkuj wyłącznie w obrębie tej samej ściany, bez skoków na krawędziach.
        dx = np.zeros_like(z); dy = np.zeros_like(z)
        for os, d in ((1, dx), (0, dy)):
            sas = np.roll(ident, -1, axis=os); pop = np.roll(ident, 1, axis=os)
            za = np.roll(z, -1, axis=os); zp = np.roll(z, 1, axis=os)
            a = (sas == ident) & maska; p = (pop == ident) & maska
            if os == 1: a[:, -1] = False; p[:, 0] = False
            else: a[-1, :] = False; p[0, :] = False
            d[:] = np.where(a & p, (za-zp)/2, np.where(a, za-z, np.where(p,z-zp,0))) * bufor.k
        dl = np.sqrt(dx*dx+dy*dy+1)
        jas = np.clip((-dx*SWIATLO[0]+dy*SWIATLO[1]+SWIATLO[2])/dl, 0, 1)
        # Tablica indeksów zamiast ponownego skanowania bufora dla każdej ściany.
        ids,indeksy=np.unique(ident[maska],return_inverse=True)
        sciany=[figura.sciany.get(int(i)) for i in ids]
        kolory=np.array([kolor_sciany(sc,tryb,paleta) for sc in sciany],dtype=float).reshape(-1,3)
        normalne=np.array([max(0.,min(1.,sum(a*b for a,b in zip(sc.normalna, SWIATLO)))) if sc and sc.normalna is not None else -1. for sc in sciany])
        n=normalne[indeksy]; j=np.where(n>=0,n,jas[maska]) if swiatlocien else np.full(n.shape,.65)
        rgba[maska,:3]=np.clip(jasnosc*(kolory[indeksy]*(1-cien+cien*j[:,None])+255*polysk*j[:,None]**3),0,255).astype(np.uint8)
        rgba[maska,3]=255
        if tryb=='akwarela':
            # Deterministyczne plamy pigmentu i drobne ziarno, ograniczone do maski bryły.
            yy,xx=np.ogrid[:bufor.ny,:bufor.nx]
            plama=.5+.23*np.sin(xx*.047+yy*.061)+.17*np.sin(xx*.019-yy*.036)
            ziarno=np.random.default_rng(2026).random(ident.shape)*.12
            krycie=np.clip(.54+.24*plama+ziarno,0,1)
            rgba[maska,3]=(255*krycie[maska]).astype(np.uint8)
            kolor=rgba[maska,:3].astype(float)
            rgba[maska,:3]=np.clip(kolor*.78+255*.22,0,255).astype(np.uint8)
        if krycie_modelu!=1:
            rgba[maska,3]=(rgba[maska,3]*krycie_modelu).astype(np.uint8)
        wiersze = (r.tobytes() for r in rgba)
    else:
        def wiersz(r, y):
            from math import sin
            wynik = bytearray()
            for x,i in enumerate(r):
                if i < 0: wynik.extend((0,0,0,0)); continue
                sc = figura.sciany.get(i); n = sc.normalna if sc else None
                j = max(0., min(1., sum(a*b for a,b in zip(n, SWIATLO)))) if n and swiatlocien else .65
                rgb=[min(255,round(jasnosc*(c*(1-cien+cien*j)+255*polysk*j**3))) for c in kolor_sciany(sc,tryb,paleta)]
                alfa=255
                if tryb=='akwarela':
                    rgb=[round(.78*c+255*.22) for c in rgb]
                    alfa=round(255*(.70+.06*sin(x*.047+y*.061)+.04*sin(x*.019-y*.036)))
                wynik.extend((*rgb,round(alfa*krycie_modelu)))
            return bytes(wynik)
        wiersze = (wiersz(r,y) for y,r in enumerate(bufor.ident))
    return png_rgba(bufor.nx, bufor.ny, wiersze)


def obraz_svg(figura, bufor, tryb, swiatlocien=True, stylizacja=None):
    dane = b64encode(raster(figura, bufor, tryb, swiatlocien, stylizacja)).decode('ascii')
    return (f'<image x="{bufor.ox:.5f}" y="{bufor.oy:.5f}" width="{bufor.nx/bufor.k:.5f}" '
            f'height="{bufor.ny/bufor.k:.5f}" preserveAspectRatio="none" '
            f'xlink:href="data:image/png;base64,{dane}"/>')
