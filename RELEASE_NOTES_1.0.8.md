# TechDraw Studio 1.0.8 — wydanie testowe / preview

Zmiany od publicznego wydania 1.0.0:

- Układ „3 rzuty i maks. 1 przekrój” oraz automatyczne dopasowanie podziałki do arkusza. Przy rozpoznanym dominującym kanale przekrój na domyślnych 50% przechodzi przez jego oś.
- Bezpośredni zapis PNG (300 DPI) oraz eksport PNG, JPG, PDF i SVG z gotowego arkusza.
- Natywne wymiary wybranych więzów szkicu, oznaczenia osi i położenia otworów, zwarte opisy faz 45° i wymiarowanie potwierdzonej głębokości kieszeni z linii niewidocznych.
- Pusty rzut jest odnotowywany w raporcie i nie blokuje wymiarowania pozostałych gotowych widoków w sprawdzonym przypadku. Planer może przenieść wybrane wymiary na inny rzut, a raport uwzględnia wymiary dodane w późniejszym etapie.
- Kreator przelicza oczekujące operacje modelu przed analizą i dokładniej wskazuje źródło błędu.

**Ograniczenia.** Złożony model z fizycznym gwintem może wymagać długiego przeliczenia. Zgłoszenie pustego rzutu i niepełnego wymiarowania flanszy w FreeCAD 26.3.0 na Windows pozostaje otwarte. Przypadek pustego rzutu sprawdzono na odrębnym modelu kontrolnym we FreeCAD 1.0 na Linuksie.

**Instalacja.** Przy zamkniętym FreeCAD zastąp stary folder `Mod/RysunekTechniczny` folderem `RysunekTechniczny` z pakietu.

### English

Changes since public release 1.0.0 include a three-view layout with up to one section and automatic sheet fitting, direct 300 DPI PNG output, PDF/SVG/JPG export, sketch-based dimensions and hole positions, compact chamfer callouts, and pocket depth dimensions when hidden geometry supports the measurement. Missing projection geometry is reported separately so usable views can still receive dimensions. Native projections of complex modeled threads can still be slow or incomplete, including the reported flange case on FreeCAD 26.3.0 for Windows.
