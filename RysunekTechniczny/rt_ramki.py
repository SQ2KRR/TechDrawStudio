"""Oprawy SVG. Wszystkie dodatki leżą poza obszarem roboczym i tabliczką."""

RAMKI = {
    'auto':'Domyślna dla stylu', 'prosta':'Pojedyncza', 'gruba':'Pojedyncza gruba',
    'podwojna':'Podwójna', 'strefowa':'Strefowa (litery i cyfry)',
    'techniczna':'Strefowa z centrowaniem i znacznikami cięcia',
    'zebra':'Segmentowa czarno-biała', 'szachownica':'Dwurzędowa czarno-biała',
    'metryczna':'Z podziałką kontrolną 100 mm', 'naroza':'Z narożnikami kreślarskimi',
}

def rodzaj(styl, ramka):
    if ramka not in RAMKI: raise ValueError('Nieznana ramka.')
    return {'iso':'techniczna','warsztat':'podwojna'}.get(styl,'prosta') if ramka=='auto' else ramka


def oprawa(w,h,marginesy,styl,ramka='auto',*,kontrola_pn=False):
    """Zachowuje stały wewnętrzny obrys. Warianty graficzne nie zmieniają skali."""
    k=rodzaj(styl,ramka); l,r,t,b=marginesy; x=w-r; y=h-b
    if k in ('prosta','gruba'): return ''
    a=[]; grub=.25
    def prost(xx,yy,ww,hh,fill='none',s=.25):
        a.append(f'<rect x="{xx:g}" y="{yy:g}" width="{ww:g}" height="{hh:g}" fill="{fill}" stroke="black" stroke-width="{s:g}"/>')
    def lin(x1,y1,x2,y2,s=.25):
        a.append(f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" fill="none" stroke="black" stroke-width="{s:g}"/>')
    def napis(xx,yy,txt):
        a.append(f'<text x="{xx:g}" y="{yy:g}" text-anchor="middle" font-family="sans-serif" font-size="{3.5 if min(marginesy)>=10 else 2.4:g}">{txt}</text>')
    pas=5. if kontrola_pn else min(4., min(marginesy)-1.)
    if k in ('podwojna','strefowa','techniczna','zebra','szachownica'):
        prost(l-pas,t-pas,x-l+2*pas,y-t+2*pas,s=.35 if kontrola_pn else .25)
    if k in ('strefowa','techniczna','zebra','szachownica'):
        nx,ny=(6,4) if max(w,h)<300 else (8,6)
        if h>w: nx,ny=ny,nx
        # Nominalne 50 mm od osi arkusza; pola skrajne przejmują różnicę.
        xs=[l]+[w/2+(i-nx/2)*50 for i in range(1,nx)]+[x]
        ys=[t]+[h/2+(i-ny/2)*50 for i in range(1,ny)]+[y]
        lit='ABCDEFGHJKLMNPQRSTUVWXYZ'
        if k in ('zebra','szachownica'):
            # Segmenty równomierne w dwóch osiach, a nie podziałka modelu.
            xs=[l+(x-l)*i/(nx*2) for i in range(nx*2+1)]
            ys=[t+(y-t)*i/(ny*2) for i in range(ny*2+1)]
            rzedy=2 if k=='szachownica' else 1
            for j in range(rzedy):
                d=pas/rzedy
                for i,(p,q) in enumerate(zip(xs,xs[1:])):
                    f='black' if (i+j)%2==0 else 'white'
                    for yy in (t-pas+j*d,y+j*d): prost(p,yy,q-p,d,f,.12)
                for i,(p,q) in enumerate(zip(ys,ys[1:])):
                    f='black' if (i+j)%2 else 'white'
                    for xx in (l-pas+j*d,x+j*d): prost(xx,p,d,q-p,f,.12)
        else:
            for i,(p,q) in enumerate(zip(xs,xs[1:]),1):
                napis((p+q)/2,t-pas/2+.9,str(i))
                if max(w,h)>300: napis((p+q)/2,y+pas/2+.9,str(i))
                if i<nx:
                    lin(q,t-pas,q,t,.35)
                    if max(w,h)>300: lin(q,y,q,y+pas,.35)
            for i,(p,q) in enumerate(zip(ys,ys[1:])):
                napis(x+pas/2,(p+q)/2+.9,lit[i])
                if max(w,h)>300: napis(l-pas/2,(p+q)/2+.9,lit[i])
                if i<ny-1:
                    lin(x,q,x+pas,q,.35)
                    if max(w,h)>300: lin(l-pas,q,l,q,.35)
    if k=='techniczna':
        for xx,yy,dx,dy in ((w/2,t,0,-1),(w/2,y,0,1),(l,h/2,-1,0),(x,h/2,1,0)):
            if kontrola_pn:
                # Na A4 dolna oś trafia w pola tabliczki. Zakończ ją na ramce.
                zasieg=0 if dy==1 and w/2>=x-180 else 10
                lin(xx+dx*pas,yy+dy*pas,xx-dx*zasieg,yy-dy*zasieg,.7)
                continue
            lin(xx,yy,max(.5,min(w-.5,xx+dx*min(8,pas+2))),max(.5,min(h-.5,yy+dy*min(8,pas+2))),.7)
        for xx,yy,sx,sy in ((1,1,1,1),(w-1,1,-1,1),(1,h-1,1,-1),(w-1,h-1,-1,-1)):
            if min(marginesy)>=10:
                # Dwa prostokąty 10 × 5 mm; na skraju papieru.
                xx=0 if sx==1 else w; yy=0 if sy==1 else h
                prost(xx if sx==1 else xx-10,yy if sy==1 else yy-5,10,5,'black',0)
                prost(xx if sx==1 else xx-5,yy if sy==1 else yy-10,5,10,'black',0)
            else: lin(xx,yy,xx+sx*7,yy,.7); lin(xx,yy,xx,yy+sy*7,.7)
    if k=='metryczna':
        # Podziałka papieru (nie modelu); dokładnie 10 x 10 mm.
        p=w/2-50
        for i in range(10): prost(p+10*i,t-pas,10,pas,'black' if i%2==0 else 'white',.15)
    if k=='naroza':
        for xx,yy,sx,sy in ((l,t,-1,-1),(x,t,1,-1),(l,y,-1,1),(x,y,1,1)):
            lin(xx,yy+sy*pas,xx+sx*pas,yy+sy*pas,.5); lin(xx+sx*pas,yy+sy*pas,xx+sx*pas,yy,.5)
    return '<g id="rt_ramki">'+''.join(a)+'</g>'
