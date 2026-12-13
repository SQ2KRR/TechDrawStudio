# TechDraw Studio 1.0.10 — wersja testowa / preview

[Pobierz dodatek do FreeCAD / Download the FreeCAD add-on](https://github.com/SQ2KRR/TechDrawStudio/raw/refs/heads/main/docs/downloads/TechDrawStudio_1.0.10_MOD.zip)

## Zmiany od publicznej wersji 1.0.8

- Generator rozmieszcza rzuty, przekroje i izometrię jako grupę. Po dodaniu wymiarów i odnośników sprawdza ich obwiednie i może wyśrodkować cały układ nad tabliczką.
- Na współczesnym arkuszu automatycznym izometria powstaje po wymiarowaniu. Jej wielkość zależy od rzutu głównego, a położenie uwzględnia wolne miejsce obok niego.
- Przy ręcznej podziałce i formacie „Auto” generator wybiera najmniejszy arkusz, na którym mieści się wyrównany układ. Aby automatycznie wykorzystać wybrany format, wybierz **Podziałka → Wypełnij**. Na sprawdzonym rysunku klocka 30 × 25 × 10 mm uzyskano na A3 podziałkę 5,2:1. Dla innych części wynik zależy od geometrii, zestawu rzutów i rezerw na wymiary.
- Dobór orientacji płyt uwzględnia obwiednię rzutu. Na modelu `holebox` krawędzie są równoległe do boków arkusza. Rysunek pokazuje położenie osi otworu (20 i 15 mm), średnicę Ø8 i fazę 5 × 45°.
- W układzie trzech rzutów domyślne cięcie przy 50% może przejść przez oś rozpoznanego otworu. Opis fazy przejmuje miejsce dwóch wymiarów liniowych dopiero po utworzeniu odnośnika.

**Sprawdzenie.** Testy w FreeCAD 1.0 na Linuksie objęły model `holebox` w dwóch układach oraz model kontrolny tulei z kołnierzem. Przy trzech rzutach FreeCAD zgłosił niepotwierdzoną geometrię dwóch rzutów pomocniczych. Zgłoszenie dotyczące flanszy z modelowanym gwintem w FreeCAD 26.3.0 na Windows pozostaje otwarte.

**Instalacja.** Zamknij FreeCAD, przenieś poprzednią kopię dodatku poza katalog `Mod`, a folder `RysunekTechniczny` z ZIP-a rozpakuj do `Mod`.

## English

Since the public 1.0.8 preview, the generator can centre views and sections together with their dimensions and place the isometric view beside the dimensioned drawing. The automatic paper choice accounts for projection alignment at a fixed scale. Choose **Fill** to fit the drawing to the sheet. Plate orientation, hole-centre sections in three-view mode and 45° chamfer callouts have also been improved. Tests covered the forum block and a separate flanged sleeve. The reported Windows issue with a fully modelled threaded flange remains open.

Close FreeCAD, move the previous copy outside the active profile’s `Mod` directory and extract the enclosed `RysunekTechniczny` folder into `Mod`.

SHA-256 · `b1c4c749fbce0645959c4d1d3f7dd6f47ea178acf4a46123816b6e052e670f78`
