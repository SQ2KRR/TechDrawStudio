# TechDraw Studio 1.0.10

**Wydanie · SQ2KRR · FreeCAD · PL / EN**

Z modelu 3D do edytowalnego arkusza TechDraw. Dodatek dobiera i rozmieszcza rzuty, proponuje przekroje, tworzy izometrię, dodaje wymiary i rozpoznaje cechy bryły: otwory, gwinty, moletowanie, wielowypusty, wybrania, fazy i wzory otworów. Gwint i moletowanie dostają na arkuszu linie odniesienia z oznaczeniem (np. „M3 – 6H”, „Moletowanie RGE 1,0 DIN 82”). Obok arkuszy wykonawczych powstają plansze w stylu Leonarda, Tesli i Edisona oraz plakat. Wszystko działa lokalnie.

## Instalacja

Wymagany jest FreeCAD z TechDraw (sprawdzono 26.3.0), z dołączonym Pythonem i PySide. Nie instaluj dodatkowego Pythona ani czcionek — zasoby są w paczce.

1. W menu **Widok → Panele → Konsola Pythona** wklej poniższy wiersz i naciśnij Enter. Otrzymasz katalog dodatków bieżącego profilu.

   ```python
   import os, FreeCAD as App; print(os.path.join(App.getUserAppDataDir(), "Mod"))
   ```

2. Zamknij FreeCAD. Przenieś poprzednią wersję dodatku **poza** katalog `Mod` (samo przemianowanie wewnątrz `Mod` zostawia drugą kopię programu).
3. Rozpakuj **TechDrawStudio_1.0.10_MOD.zip** do `Mod`. Musi istnieć plik `Mod/RysunekTechniczny/InitGui.py`.
4. Uruchom FreeCAD i wybierz środowisko **TechDraw Studio**. Panel otworzysz też z menu **Rysunek techniczny → Panel TechDraw Studio**.

## Pierwszy rysunek

1. Otwórz model, zaznacz w drzewie końcową bryłę lub Body.
2. **Styl rysunku** — kafelek: arkusz (ISO, warsztatowy, GOST PL, Lwów 1931) albo plansza (Leonardo, Edison, Tesla, plakat).
3. **Najważniejsze ustawienia** — nazwa, numer, materiał, autor oraz, zależnie od stylu: format, orientacja, podziałka, przekrój i izometria (arkusz) albo pismo, papier, pismo lustrzane i format (plansza). Wszystko inne jest w zwiniętej karcie **Więcej ustawień**, a narzędzia specjalne w **Zaawansowane**.
4. Kliknij główny przycisk. Po zakończeniu przeczytaj **Szczegóły ostatniej operacji**: lista rozpoznanych cech, dodane odnośniki i to, czego automat nie rozstrzygnął.
5. Przed wysłaniem do wykonania sprawdź rysunek z modelem: tolerancje, chropowatość i materiał nie są zgadywane.

## Rozpoznawanie cech bryły

Analiza działa na ścianach bryły (B-Rep), a nie na krawędziach rzutu, więc nie zależy od kierunku patrzenia:

- **otwory** przelotowe i nieprzelotowe, otwory osiowe, wytoczenia, **wybrania pierścieniowe** wokół piasty;
- **gwinty** z operacji PartDesign::Hole (także otwory z kilku okręgów szkicu i powielone szykiem). Na arkuszu: odnośnik „M3 – 6H” (głębokość przy otworze nieprzelotowym; jednakowe otwory razem, np. „2× M5 – 6H, gł. 8”), cienkie linie średnicy nominalnej w przekroju i łuk 3/4 w widoku od czoła. Automatyczny wymiar Ø wiertła pod gwint jest zastępowany oznaczeniem gwintu. Otwór o średnicy wiertła pod gwint bez danych gwintu trafia tylko do raportu jako podpowiedź;
- **moletowanie** z danych Surface Studio: oznaczenie wg DIN 82 (RAA, RBL, RBR, RGE, RGV, RKE, RKV + podziałka), fragment wzoru na tworzącej i odnośnik. Podziałka spoza szeregu DIN 82 jest opisana wprost;
- **wielowypusty i uzębienia** (liczba zębów, średnice), **wzory otworów** na okręgu podziałowym (n× Ø na Ø PCD), czopy i stożki;
- **fazy** krawędzi płaskich i stożkowe: odnośnik „5 × 45°” na linii fazy zamiast dwóch wymiarów nóg.

## Arkusz wykonawczy

- **Dobór rzutów**: płyta z wyciągnięcia dostaje rzut główny i przekrój przez otwory (bez otworów — jeden rzut boczny) zamiast trzech rzutów; grubość jest na przekroju.
- **Wymiary ze szkicu**: więzy odległości ze szkiców operacji Pad, Pocket i Hole trafiają na rzut równoległy do szkicu — położenie otworu od krawędzi, którą wybrał konstruktor. Wymiar obecny już na arkuszu nie jest powtarzany. Otwór bez więzów: od osi części obrotowej albo od najbliższej prostej krawędzi płyty.
- **Osie**: krzyż osi otworu i walca w rzucie od czoła, oś wzdłuż otworu w przekroju.
- **Linie niewidoczne**: przełącznik włącza je we wszystkich rzutach. Wyłączone — automat sam dodaje je w rzutach bocznych, gdy głębokości otworu albo kieszeni nie pokazuje przekrój.

## Plansze i plakat

- **Pismo**: „Pióro historyczne” (domyślne) — litery rysowane piórem, jak na oryginalnych arkuszach; „Druk klasyczny” — kroje Old Standard i Fondamento. Próbka pisma jest widoczna pod przełącznikiem. „Fig.” Tesli zawsze kaligrafią.
- Widok ogólny (izometria) pokazuje **czoło** części, a nie jej tył — także wtedy, gdy kamera 3D patrzyła od strony kieszeni.
- Tytuł, podpisy figur i notatki wpisane dla jednego modelu nie przechodzą na następny model.

## Pomoc i zgłoszenie błędu

- **⋯ → O programie** — wersja, instrukcja, licencje; **Kopiuj wersje** kopiuje dane środowiska do schowka.
- **⋯ → Język interfejsu** — PL / EN po ponownym uruchomieniu. Część raportów technicznych pozostaje po polsku.
- Gdy brakuje środowiska, sprawdź poziom rozpakowania i duplikaty w `Mod`. Włącz **Widok → Panele → Widok raportu** i sprawdź pierwszy błąd po starcie.
- Powrót do poprzedniej wersji: zamknij FreeCAD, przenieś ten katalog poza `Mod`, przywróć poprzednią kopię.

## English quick start

**TechDraw Studio 1.0.10** creates editable TechDraw sheets from 3D models in FreeCAD: views, sections, isometric views, dimensions and B-Rep feature recognition (holes, threads from PartDesign::Hole, knurling from Surface Studio metadata, splines, hole patterns) with leader callouts. It also renders Leonardo, Tesla and Edison style plates and a poster. It works offline.

1. Close FreeCAD, move any previous copy outside `Mod`, extract **TechDrawStudio_1.0.10_MOD.zip** so that `Mod/RysunekTechniczny/InitGui.py` exists.
2. Start FreeCAD, choose **TechDraw Studio**, select the finished solid or Body.
3. Pick a style, fill **Essential settings**, press the main button. Everything else is under **More settings** and **Advanced**.
4. Read the operation details and check the drawing before manufacturing.

Original project code is licensed under MIT. See LICENSE, LICENCJE.md, LICENCJE_INSPIRACJI.md and the bundled font notices.
