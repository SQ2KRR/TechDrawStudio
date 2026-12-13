"""Eksport gotowego arkusza TechDraw z zachowaniem rozmiaru papieru."""
from pathlib import Path
from tempfile import TemporaryDirectory

FORMATY = {'png': 'Obraz PNG (300 DPI)', 'pdf': 'Dokument PDF', 'svg': 'Rysunek SVG', 'jpg': 'Obraz JPEG (300 DPI)'}


def _raster(path_svg, format):
    from PySide import QtCore, QtGui, QtSvg
    from rt_odbitka_epoki import rozmiar_svg

    dpi = 300
    svg = path_svg.read_text(encoding='utf-8')
    szer, wys = rozmiar_svg(svg, dpi)
    renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode('utf-8')))
    if not renderer.isValid():
        raise ValueError('Nie można odczytać obrazu arkusza.')
    obraz = QtGui.QImage(szer, wys, QtGui.QImage.Format_RGB32)
    if obraz.isNull():
        raise MemoryError('Brak pamięci na obraz arkusza.')
    obraz.fill(QtGui.QColor('white'))
    malarz = QtGui.QPainter(obraz)
    try:
        renderer.render(malarz, QtCore.QRectF(0, 0, szer, wys))
    finally:
        malarz.end()
    obraz.setDotsPerMeterX(round(dpi / 0.0254))
    obraz.setDotsPerMeterY(round(dpi / 0.0254))
    cel = path_svg.with_suffix('.' + format)
    if not obraz.save(str(cel), 'JPEG' if format == 'jpg' else 'PNG'):
        raise IOError('Qt nie zapisało obrazu arkusza.')
    return cel


def eksportuj(page, cel):
    from PySide import QtCore
    import TechDrawGui
    from rt_dodatkowe_cad import otworz

    if page.TypeId != 'TechDraw::DrawPage':
        raise ValueError('Wybierz arkusz TechDraw.')
    cel = Path(cel)
    format = cel.suffix.lower().lstrip('.')
    if format == 'jpeg':
        format = 'jpg'
    if format not in FORMATY:
        raise ValueError('Wybierz rozszerzenie PNG, PDF, SVG albo JPG.')

    otworz(page)
    with TemporaryDirectory() as katalog:
        path = Path(katalog) / ('arkusz.pdf' if format == 'pdf' else 'arkusz.svg')
        if format == 'pdf':
            TechDrawGui.exportPageAsPdf(page, str(path))
        else:
            TechDrawGui.exportPageAsSvg(page, str(path))
        if not path.is_file() or not path.stat().st_size:
            raise IOError('TechDraw nie utworzył pliku arkusza.')
        if format in ('png', 'jpg'):
            path = _raster(path, format)
        dane = path.read_bytes()

    zapis = QtCore.QSaveFile(str(cel))
    if not zapis.open(QtCore.QIODevice.WriteOnly):
        raise IOError(zapis.errorString())
    if zapis.write(dane) != len(dane):
        zapis.cancelWriting()
        raise IOError(zapis.errorString())
    if not zapis.commit():
        raise IOError(zapis.errorString())
    return cel
