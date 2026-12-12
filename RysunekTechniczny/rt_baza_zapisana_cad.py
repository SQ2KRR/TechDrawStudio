"""Trwała baza geometryczna arkusza; żadnego automatycznego remapowania."""
from rt_zgodnosc import arkusz_widoku
from rt_zgodnosc import krawedzie_rzutu
from hashlib import sha256
from rt_baza_zapisana import Baza, POLE, punkt_bazowy


def migawka(page,v,ref):
    from rt_bryla import ten_sam
    from rt_powiazania_cad import kontekst
    from rt_powiazania import rzutuj
    from rt_cechy_cad import xyz
    from rt_warsztat import punkty_widoku, widoki_strony
    if not any(ten_sam(v,w) for w in widoki_strony(page)) or not ten_sam(arkusz_widoku(v),page):
        raise ValueError('Widok nie należy do arkusza.')
    shape,_,_,_,_,c,n,x,_=kontekst(v)
    s=float(v.getScale())
    konce=[(q.Point.x/s,q.Point.y/s) for e in krawedzie_rzutu(v.getVisibleEdges) for q in e.Vertexes]
    w3=[rzutuj(xyz(q.Point),c,n,x) for q in shape.Vertexes]
    p=punkt_bazowy(ref,punkty_widoku(v),konce,w3)
    b=shape.exportBrepToString()
    if isinstance(b,str): b=b.encode('utf-8')
    if not isinstance(b,bytes) or not b: raise ValueError('Nie potwierdzono BREP bazy.')
    return Baza(v.Name,v.Source[0].Name,sha256(b).hexdigest(),ref,p,tuple(n),tuple(x))


def odczytaj(page):
    tekst=getattr(page,POLE,'')
    if tekst=='': return None
    try:
        stara=Baza.odczyt(tekst)
        v=page.Document.getObject(stara.widok)
        if v is None or not stara.zgodna(migawka(page,v,stara.ref)):
            raise ValueError('Zmienił się widok, źródło lub wierzchołek.')
        return v,stara.ref
    except Exception as e:
        raise ValueError('Zapisana baza jest nieaktualna. Wskaż ją ponownie lub usuń poleceniem Baza wymiarowa. '+str(e)) from e


def utrwal(page,v,ref,oczekiwana):
    if migawka(page,v,ref)!=oczekiwana: raise ValueError('Geometria zmieniła się przed zapisem bazy.')
    doc=page.Document; tekst=oczekiwana.zapis()
    doc.openTransaction('Zapis bazy wymiarowej')
    try:
        if POLE not in page.PropertiesList:
            page.addProperty('App::PropertyString',POLE,'Rysunek techniczny','Potwierdzony wierzchołek geometrycznej bazy położeń (JSON)')
        setattr(page,POLE,tekst); doc.recompute()
        if getattr(page,POLE)!=tekst or not oczekiwana.zgodna(migawka(page,v,ref)):
            raise ValueError('Nie potwierdzono zapisu bazy.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise


def usun(page):
    if not getattr(page,POLE,''): return
    doc=page.Document; doc.openTransaction('Usuń bazę wymiarową')
    try:
        setattr(page,POLE,''); doc.recompute()
        if getattr(page,POLE)!='': raise ValueError('Nie usunięto bazy.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise


class BazaPolozenia:
    def GetResources(self):
        return {'MenuText':'Baza wymiarowa cech','ToolTip':'Zaznacz wierzchołek zwykłego rzutu, aby zapisać bazę, lub arkusz, aby ją odczytać/usunąć.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCAD as App
        import FreeCADGui as Gui
        from rt_warsztat import Q
        from rt_bryla import ten_sam
        from rt_wymiary import komunikat
        try:
            zaz=Gui.Selection.getSelectionEx()
            if len(zaz)!=1: raise ValueError('Wybierz jeden arkusz lub jeden wierzchołek rzutu.')
            o=zaz[0].Object; rr=list(zaz[0].SubElementNames); rodzic=Gui.getMainWindow()
            if o.TypeId=='TechDraw::DrawPage' and not rr:
                page=o
                if not getattr(page,POLE,''): Q.QMessageBox.information(rodzic,'Baza wymiarowa','Nie zapisano bazy. Wskaż wierzchołek na rzucie.'); return
                try:
                    v,ref=odczytaj(page); opis=f'Aktualna baza: {v.Label} / {ref}.'
                except ValueError as e: opis=str(e)
                if Q.QMessageBox.question(rodzic,'Baza wymiarowa',opis+'\nUsunąć zapis bazy? Istniejące wymiary pozostaną bez zmian.',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)==Q.QMessageBox.Yes:
                    if not ten_sam(App.ActiveDocument.getObject(page.Name),page): raise ValueError('Zmieniono dokument.')
                    usun(page)
                return
            if len(rr)!=1 or not rr[0].startswith('Vertex') or not o.isDerivedFrom('TechDraw::DrawViewPart'):
                raise ValueError('Wskaż jeden rzeczywisty wierzchołek rzutu.')
            page=arkusz_widoku(o); przed=migawka(page,o,rr[0])
            if Q.QMessageBox.question(rodzic,'Baza wymiarowa',f'Zapisać {o.Label} / {rr[0]} jako bazę geometryczną położeń?\nNie jest to automatycznie baza funkcjonalna. Poprzedni zapis zostanie zastąpiony, istniejące wymiary nie zmienią się.',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)==Q.QMessageBox.Yes:
                if not ten_sam(App.ActiveDocument.getObject(page.Name),page): raise ValueError('Zmieniono dokument.')
                utrwal(page,o,rr[0],przed)
        except Exception as e: komunikat('Baza wymiarowa',e)
