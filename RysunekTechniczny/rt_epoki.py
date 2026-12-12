"""Autorska stylistyka oprawy arkusza, bez zmiany wymiarów i obszaru roboczego.
Wszystkie ozdobniki szablonu pozostają poza ramką. Zero przywraca prostą oprawę.
"""
from xml.sax.saxutils import escape

OPISY = {
    'leonardo': ('Szkic renesansowy', 'podwójna rama, ślady pióra i papier'),
    'tesla': ('Rysunek patentowy', 'numeracja, krótka kreska techniczna'),
    'lwow': ('Szkoła kreślarska', 'podział ramy, znaki narożne'),
    '1955': ('Biuro konstrukcyjne', 'symetryczne znaczniki ramy'),
    '1980': ('Dokumentacja przemysłowa', 'znaczniki podziału arkusza'),
    'iso': ('Rysunek współczesny', 'prosta rama'),
    'warsztat': ('Rysunek warsztatowy', 'prosta rama'),
}


def oprawa(w,h,marginesy,styl,atrament,sila):
    """Wyłącznie obszar zewnętrzny. Bez tekstu w obszarze rzutów i tabliczki."""
    if not sila or styl in ('iso','warsztat','gost','lwow1931'): return ''
    l,r,t,b=marginesy; a=w-r; d=h-b; przez=sila/100
    linie=[]
    def linia(x1,y1,x2,y2,gr=.18):
        linie.append(f'<path d="M{x1:.3f} {y1:.3f}L{x2:.3f} {y2:.3f}" stroke-width="{gr:.2f}"/>')
    if styl=='leonardo':
        # Druga cienka rama oraz nieregularne równoległe ślady pióra w narożach.
        linie.append(f'<rect x="{l-1.6}" y="{t-1.6}" width="{a-l+3.2}" height="{d-t+3.2}" stroke-width=".22"/>')
        for x,sx in ((l,-1),(a,1)):
            for y,sy in ((t,-1),(d,1)):
                for i in range(5):
                    linia(x+sx*(.5+i*.35),y+sy*2.7,x+sx*2.7,y+sy*(.5+i*.35),.12)
    elif styl=='tesla':
        for x in (l,a):
            linia(x,t-.6,x,t-3.1,.28); linia(x,d+.6,x,d+3.1,.28)
        linie.append(f'<text x="{w/2}" y="{t-1.2}" fill="{atrament}" stroke="none" font-family="serif" font-size="2.6" letter-spacing="1" text-anchor="middle">FIGURAE · {escape("RYSUNEK")}</text>')
    else:
        for i in range(1,8):
            x=l+(a-l)*i/8; linia(x,t,x,t-(2.0 if i%2==0 else 1.1)); linia(x,d,x,d+(2.0 if i%2==0 else 1.1))
        for i in range(1,6):
            y=t+(d-t)*i/6; linia(l,y,l-1.5,y); linia(a,y,a+1.5,y)
        if styl=='lwow':
            linia(l-2,t-2,a+2,t-2,.22); linia(l-2,d+2,a+2,d+2,.22)
        elif styl=='1955':
            for x in (l,a):
                linia(x-2,t-2,x+2,t-2,.35); linia(x-2,d+2,x+2,d+2,.35)
    return f'<g id="oprawa_epoki" fill="none" stroke="{atrament}" opacity="{przez:.3f}">'+''.join(linie)+'</g>'
