# TechDraw Studio — instalacja i instrukcja / Installation and guide

**Najnowsza wersja testowa: 1.0.10 · SQ2KRR · FreeCAD · PL / EN**

[**Pobierz 1.0.10 ZIP / Download 1.0.10 ZIP**](https://github.com/SQ2KRR/TechDrawStudio/raw/refs/heads/main/docs/downloads/TechDrawStudio_1.0.10_MOD.zip) · [Opis zmian / Release notes](../RELEASE_NOTES_1.0.10.md) · [Wszystkie wydania / All versions](DOWNLOAD.md)

Wybierz jeden kompletny pakiet. Starsza wersja 1.0.0 jest nadal dostępna w archiwum. / Choose one complete package. The first public release 1.0.0 remains available in the archive.

Z modelu 3D do edytowalnego arkusza TechDraw. Dodatek dobiera i rozmieszcza rzuty, proponuje przekroje, tworzy izometrię, dodaje wymiary i rozpoznaje cechy bryły: otwory, gwinty, moletowanie, wielowypusty, wybrania, fazy i wzory otworów. Gwint i moletowanie dostają na arkuszu linie odniesienia z oznaczeniem (np. „M3 – 6H”, „Moletowanie RGE 1,0 DIN 82”). Obok arkuszy wykonawczych powstają plansze w stylu Leonarda, Tesli i Edisona oraz plakat. Wszystko działa lokalnie.

## Instalacja

Wymagany jest FreeCAD z TechDraw oraz dołączonymi Pythonem i PySide. Wszystkie kroje pisma są w paczce. Nie trzeba instalować dodatkowych bibliotek.

1. W systemie Windows z FreeCAD 26.3 otwórz w Eksploratorze plików `%APPDATA%\FreeCAD\v26-3\Mod`. Jeśli katalog `Mod` nie istnieje, utwórz go. W innej wersji FreeCAD użyj katalogu `Mod` aktywnego profilu. Jego ścieżkę można sprawdzić w konsoli Pythona FreeCAD poleceniem `import os, FreeCAD as App; print(os.path.join(App.getUserAppDataDir(), "Mod"))`.
2. Zamknij FreeCAD. Przenieś poprzednią wersję dodatku **poza** katalog `Mod` (samo przemianowanie wewnątrz `Mod` zostawia drugą kopię programu).
3. Rozpakuj **ZIP wybranego wydania / the selected release ZIP** do `Mod`. Musi istnieć plik `Mod/RysunekTechniczny/InitGui.py`.
4. Uruchom FreeCAD i wybierz środowisko **TechDraw Studio**. Panel otworzysz też z menu **Rysunek techniczny → Panel TechDraw Studio**.

## Pierwszy rysunek

1. Otwórz model, zaznacz w drzewie końcową bryłę lub Body.
2. **Styl rysunku** — kafelek: arkusz (ISO, warsztatowy, GOST PL, Lwów 1931) albo plansza (Leonardo, Edison, Tesla, plakat).
3. **Najważniejsze ustawienia** — nazwa, numer, materiał, autor oraz, zależnie od stylu: format, orientacja, podziałka, przekrój i izometria (arkusz) albo pismo, papier, pismo lustrzane i format (plansza). Wszystko inne jest w zwiniętej karcie **Więcej ustawień**, a narzędzia specjalne w **Zaawansowane**.
4. Kliknij główny przycisk. Po zakończeniu przeczytaj **Szczegóły ostatniej operacji**: lista rozpoznanych cech, dodane odnośniki i to, czego automat nie rozstrzygnął.
5. Przed wysłaniem do wykonania sprawdź rysunek z modelem: tolerancje, chropowatość i materiał nie są zgadywane.

## Zapis arkusza i planszy

W środowisku **TechDraw Studio** otwórz kartę rysunku. Na górze po prawej wybierz **Zapisz SVG…**, **PDF…** lub **PNG 300 dpi…**. Pasek działa we wszystkich ośmiu stylach, także na otwartym ponownie arkuszu ISO. Jeżeli FreeCAD nie pozwala dodać paska do okna arkusza, przyciski znajdziesz w panelu. Zapis obejmuje bieżący arkusz wraz z ręcznymi poprawkami. Powiększenie widoku na ekranie nie wpływa na rozmiar wydruku.

Dodatek pamięta ostatni folder udanego zapisu w bieżącym profilu FreeCAD. Po zapisaniu PNG kolejny PDF lub SVG otworzy się w tym samym folderze, również po restarcie i zmianie stylu. Anulowanie lub błąd nie zmieniają tego ustawienia. Gdy folderu brakuje, dodatek proponuje Dokumenty lub katalog domowy. Jeśli nazwa jest zajęta, proponuje kolejną z numerem w nawiasie.

Wymiary papieru określają wielkość PDF i PNG. Przykładowo poziomy arkusz A3 w 300 dpi ma 4961 × 3508 pikseli. Odbitki z fakturą papieru zachowują obraz rastrowy także wewnątrz SVG i PDF. Aby dalej poprawiać widoki i wymiary, zachowaj też dokument FreeCAD w formacie FCStd.

## Rozpoznawanie cech bryły

Analiza działa na ścianach bryły (B-Rep), a nie na krawędziach rzutu, więc nie zależy od kierunku patrzenia:

- **otwory** przelotowe i nieprzelotowe, otwory osiowe, wytoczenia, **wybrania pierścieniowe** wokół piasty;
- **gwinty** z operacji PartDesign::Hole (także otwory z kilku okręgów szkicu i powielone szykiem). Na arkuszu: odnośnik „M3 – 6H” (głębokość przy otworze nieprzelotowym; jednakowe otwory razem, np. „2× M5 – 6H, gł. 8”), cienkie linie średnicy nominalnej w przekroju i łuk 3/4 w widoku od czoła. Automatyczny wymiar Ø wiertła pod gwint jest zastępowany oznaczeniem gwintu. Otwór o średnicy wiertła pod gwint bez danych gwintu trafia tylko do raportu jako podpowiedź;
- **moletowanie** z danych Surface Studio: oznaczenie wg DIN 82 (RAA, RBL, RBR, RGE, RGV, RKE, RKV + podziałka), fragment wzoru na tworzącej i odnośnik. Podziałka spoza szeregu DIN 82 jest opisana wprost;
- **wielowypusty i uzębienia** (liczba zębów, średnice), **wzory otworów** na okręgu podziałowym (n× Ø na Ø PCD), czopy, fazy i stożki.

## Plansze i plakat

### Kolor modelu

Wybierz **Plakat techniczny → Najważniejsze ustawienia → Kolor modelu → Wybierz…**. Wskaż barwę lub wpisz kod, np. `#B86130` dla miedzi. Zatwierdź i wygeneruj plakat ponownie. Przycisk **Z palety** przywraca dotychczasowe źródło koloru.

- W trybie jednolitym zmienia się cała kolorowa bryła. Przy osobnych kolorach części zmienia się pierwsza barwa palety. Pozostałe kolory, oświetlenie, tusz i papier pozostają bez zmian.
- Próbka przedstawia barwę bazową. Połysk i cień rozjaśniają lub przyciemniają powierzchnie na planszy. Kolory zapisane w modelu FreeCAD pozostają bez zmian.
- Gdy przycisk jest nieaktywny, w ustawieniach plakatu wybierz **Wygląd modelu → Kolorowy model — jeden kolor**. W oknie **Kolory, papier, oprawa i tekst… → Model** ustaw tryb inny niż **Wyłączony**.

### Pismo planszy

Wybierz styl Leonardo, Edison, Tesla lub plakat. W **Najważniejszych ustawieniach** wybierz **Pióro historyczne** albo **Druk klasyczny**. W oknie **Krój i kształt liter…** ustaw niezależnie dostępne pola, np. opisy, tytuł, podpisy widoków lub podpisy odręczne.

1. W polu **Zmień** wybierz **Opisy i notatki**.
2. Wybierz **Podpis Tesli · Herr Von Muellerhoff** dla pisma podobnego do podpisów albo **Figury Tesli · Pinyon Script** dla kaligrafii stosowanej w oznaczeniach „Fig.”. Do wyboru jest dziewięć krojów oraz ustawienie **Jak w szablonie**.
3. Dobierz wielkość (70–130%), szerokość (55–160%), dodatkowe pochylenie (od −30° do +30°) i pogrubienie (0–100%). Kąt ujemny prostuje pismo pochylone w prawo. Wpisz własny tekst próbny pod podglądem, by sprawdzić znaki i proporcje.
4. Możesz zmienić kilka pól przed kliknięciem **Zastosuj**. Ponownie wygeneruj planszę. **Anuluj** odrzuca zmiany, **Przywróć pole** cofa jedno ustawienie pisma, a **Przywróć wszystko** przywraca pismo bieżącego stylu. Zatwierdź przywracanie tak samo jak inne zmiany.

Ustawienia pisma są pamiętane osobno dla każdego stylu w profilu FreeCAD. Wybór własnego kroju ma pierwszeństwo przed przełącznikiem pióro/druk. Pola o stałej wielkości ograniczają rozmiar napisu. Przy bardzo obszernych danych sprawdź raport, zmniejsz szerokość lub wielkość liter albo wybierz większy format. Krój wymiarów i oznaczeń technicznych pozostaje bez zmian.

### Widoki i dane

- Widok ogólny (izometria) pokazuje **czoło** części, a nie jej tył — także wtedy, gdy kamera 3D patrzyła od strony kieszeni.
- Tytuł, podpisy figur i notatki wpisane dla jednego modelu nie przechodzą na następny model.

## Pomoc i zgłoszenie błędu

- **⋯ → O programie** — wersja, instrukcja, licencje; **Kopiuj wersje** kopiuje dane środowiska do schowka.
- **⋯ → Język interfejsu** — PL / EN po ponownym uruchomieniu. Część raportów technicznych pozostaje po polsku.
- Gdy brakuje środowiska, sprawdź poziom rozpakowania i duplikaty w `Mod`. Włącz **Widok → Panele → Widok raportu** i sprawdź pierwszy błąd po starcie.
- Powrót do poprzedniej wersji: zamknij FreeCAD, przenieś ten katalog poza `Mod`, przywróć poprzednią kopię.

## English quick start

**TechDraw Studio** creates editable TechDraw sheets from 3D models in FreeCAD: views, sections, isometric views, dimensions and B-Rep feature recognition (holes, threads from PartDesign::Hole, knurling from Surface Studio metadata, splines, hole patterns) with leader callouts. It also renders Leonardo, Tesla and Edison style plates and a poster. It works offline.

1. Close FreeCAD, move any previous copy outside `Mod`, extract **ZIP wybranego wydania / the selected release ZIP** so that `Mod/RysunekTechniczny/InitGui.py` exists.
2. Start FreeCAD, choose **TechDraw Studio**, select the finished solid or Body.
3. Pick a style, fill **Essential settings**, press the main button. Everything else is under **More settings** and **Advanced**.
4. Read the operation details and check the drawing before manufacturing.

### Export a sheet or plate

With TechDraw Studio active, open the drawing tab and choose **Save SVG…**, **PDF…** or **PNG 300 dpi…** at the top right. All eight styles share the folder of your last successful export, including after a restart. Cancelling leaves the folder unchanged. If it disappears, the dialog starts in Documents or your home directory. The paper size determines the output size. Textured prints retain their embedded raster image in PDF and SVG. Keep the FCStd file for editing.

### Poster colour and lettering

Under **Essential settings**, use **Model colour → Choose…** to set the base colour of the poster model. **Use palette** restores the palette. In part-colour modes, this overrides the first palette colour. Shading still applies. Select a coloured model and enable the model in the advanced poster editor if the control is disabled.

Use **Typeface and lettering…** to edit each group separately. **Tesla signature** selects Herr Von Muellerhoff and **Tesla figures** selects Pinyon Script. Choose size, width, slant and boldness, enter a sample, then apply and regenerate the plate. The sample text stays in the dialog. **Reset field** resets one group. **Reset all** resets lettering in the current style only. Text shrinks in small fields. Check the report for any omitted data.

Original project code is licensed under MIT. See LICENSE, LICENCJE.md, LICENCJE_INSPIRACJI.md and the bundled font notices.
