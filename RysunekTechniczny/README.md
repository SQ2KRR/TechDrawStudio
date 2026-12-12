# Source preview / Podgląd źródeł

**Not installable as-is / Nie jest gotowy do instalacji.** See `../README_SOURCE.md`. The instructions below describe a complete installation package. / Instrukcja poniżej dotyczy kompletnego pakietu instalacyjnego.

# TechDraw Studio 0.9.0

Zmiany i przebieg próby opisano w [TESTY_WYDANIA.md](TESTY_WYDANIA.md).
**Precision 02 — Kaliber · Autor / Author: SQ2KRR, 2026**

Hobbystyczny dodatek do FreeCAD, umożliwiający przygotowanie rysunków technicznych, ilustracji historycznych i plakatów z własnych modeli 3D. Działa lokalnie. Podczas zwykłego użytkowania nie wymaga osobnego instalatora ani połączenia z Internetem.

## Instalacja (PL)

1. Zamknij FreeCAD. Jeżeli aktualizujesz dodatek, przenieś stary folder `RysunekTechniczny` poza katalog `Mod` jako kopię zapasową.
2. Rozpakuj ZIP. Skopiuj cały folder `RysunekTechniczny` do katalogu `Mod` użytkownika. Jeśli nie znasz jego położenia, uruchom FreeCAD i wpisz w konsoli Pythona `import os; print(os.path.join(App.getUserAppDataDir(), 'Mod'))`. Zamknij FreeCAD przed kopiowaniem. Utwórz katalog `Mod`, jeśli go nie ma.
3. Uruchom FreeCAD i wybierz środowisko **Rysunek techniczny**. Panel TechDraw Studio otworzy się automatycznie.

Nie instaluj równocześnie dwóch kopii dodatku. Wykonaj kopię ważnych dokumentów przed aktualizacją.

## Szybki start (PL)

- Plansze historyczne odczytują jawne dane gwintów Hole i metadane Surface Studio. Jeżeli nie da się potwierdzić położenia ściany, pełny opis pozostaje w raporcie.

- Numer następnego rysunku jest automatycznie zwiększany i zapisywany po utworzeniu natywnego arkusza. Numer można zmienić przed utworzeniem; plansze poglądowe nie zużywają numeru.
- W przypadku złożonej geometrii plansza może ograniczyć światłocień, zachowując obliczone kontury. Szczegóły w raporcie operacji.

- Zaznacz część lub zespół, wybierz styl i uzupełnij dane. Naciśnij główny przycisk opracowania rysunku lub generowania planszy.
- **Współczesny ISO / Warsztatowy:** natywne arkusze TechDraw, automatyczny dobór rzutów, podziałki i przekrojów, wymiarowanie rozpoznanych cech, ramki, pierwszy/trzeci kąt rzutowania, siatki i tabliczki.
- **Leonardo / Edison / Tesla:** stylizowane plansze na podstawie geometrii modelu, edytowalne opisy, regulacja papieru. Dostępne także profile Szkoła lwowska i GOST.
- **Plakat techniczny:** wybierz pióro, kolor jednolity lub osobne kolory części; ustaw kompozycję, orientację i format A4/A3/A2. Wygeneruj plakat i w razie potrzeby wybierz „Edytuj teksty”.
- W sekcji „Arkusz wykonawczy” można wybrać ramkę, metodę rzutowania i siatkę. Metoda rzutowania dotyczy nowych arkuszy. Siatka na arkuszu włącza jej obecność na wydruku; zwykły podgląd jej nie drukuje. Kolorowe odbitki wykonawcze mają osobny eksport PNG.
- **?** w nagłówku włącza lub wyłącza podpowiedzi głównego panelu. Strzałki przy polach danych otwierają przykłady, a własne wpisy pozostają możliwe. Motyw i dodatkowe narzędzia znajdują się w nagłówku. W menu dodatkowych poleceń wybierz „O programie / About”, aby sprawdzić wersję i autora.
- Plansze można zapisać jako SVG, PDF i PNG. W kolorowym plakacie wypełnienie jest bitmapą, kontury i rzuty pozostają wektorowe w SVG.

### Języki i stan wydania

W menu **⋯ → Język interfejsu / Interface language** wybierz **Polski**, **English** albo język systemu. Uruchom ponownie FreeCAD. Język nagłówków tabliczki ISO/warsztatowej wybierzesz niezależnie w sekcji „Arkusz wykonawczy → Język tabliczki”. Etykiety plansz patentowych również mają osobny wybór PL/EN. Dane modelu i własne wpisy pozostają bez zmian. Główny interfejs ma katalog angielski; część specjalistycznych poleceń, komunikatów i automatycznych opisów nadal jest po polsku. Wydanie testowe 0.9.0 wymaga odbioru GUI przed publikacją 1.0. Zobacz `TESTY_WYDANIA.md`.

Automat pomaga opracować dokumentację, ale nie zna wszystkich wymagań funkcjonalnych i technologicznych części. Przed przekazaniem rysunku do produkcji sprawdź kompletność wymiarów, gwinty, tolerancje i materiał. Nie deklaruje się pełnej zgodności normowej ani certyfikacji. Wersja 0.8.0 została zaakceptowana przez autora w jego próbach użytkowych. Wydanie 0.8.2 oddziela plansze od dokumentacji wykonawczej i dodaje cztery warianty plakatu. Patrz `TESTY_WYDANIA.md`.

---

## English

TechDraw Studio is a hobby FreeCAD workbench for technical drawings, historical-style illustrations and technical posters generated from your own 3D models. It is designed to work locally, without a separate installer or an Internet connection during ordinary use.

### Installation

1. Close FreeCAD. When upgrading, move your existing `RysunekTechniczny` folder outside `Mod` as a backup.
2. Extract the ZIP and copy the complete `RysunekTechniczny` folder to your user `Mod` directory. To locate it, enter `import os; print(os.path.join(App.getUserAppDataDir(), 'Mod'))` in the FreeCAD Python console. Close FreeCAD before copying. Create the `Mod` directory if necessary.
3. Start FreeCAD and select **Rysunek techniczny** (Technical drawing) in the workbench selector. The TechDraw Studio panel opens automatically.

Keep only one installed copy. Back up important documents before updating.

### Quick start and menu guide

- Select a part or assembly, choose a style (**Styl rysunku**), fill in the drawing data and click **Opracuj rysunek** (Generate drawing) or **Generuj plakat** (Generate poster).
- **Współczesny ISO** (Modern ISO) and **Warsztatowy** (Workshop): native TechDraw sheets, automatic view/scale selection, sections, feature dimensions, borders and title blocks. **Arkusz wykonawczy** (Engineering sheet) includes **Rzutowanie** (Projection), **Ramka** (Border) and **Siatka** (Grid). First-angle and third-angle projection apply to new sheets.
- Leonardo, Edison and Tesla generate historical-style illustrations. The patent plate labels can be switched between Polish and English under **Opisy** (Labels).
- **Plakat techniczny** (Technical poster): choose pen drawing, a single model colour or colours per part. **Wygląd planszy** (Plate appearance) controls composition, orientation and A4/A3/A2 size. **Edytuj teksty** (Edit text) changes the captions.
- The **?** button toggles main-panel tooltips. Drop-down examples next to editable title-block fields do not prevent custom text. The header includes theme and tool menus, including **O programie / About**.
- Presentation plates can be exported to SVG, PDF or PNG. Coloured engineering-sheet copies have a separate PNG export. Coloured poster fill is raster-based, while outlines and orthographic views are vector elements in SVG.

### Language and release status

In **⋯ → Interface language**, select **Polski**, **English** or **System language**, then restart FreeCAD. For new ISO/workshop sheets, select **Engineering sheet → Title block language** independently. Patent plate labels also have a separate Polish/English setting. Model data and user-entered values are not translated. The main UI has an English catalogue; some specialist commands, messages and generated technical notes remain in Polish. This is a 0.9.0 test release, pending GUI acceptance before 1.0. See `TESTY_WYDANIA.md`.

Automatic dimensions assist drafting but cannot determine every manufacturing requirement. Review dimensions, tolerances, threads, material and completeness before using a drawing for production. No claim of full standards compliance or certification is made. Version 0.8.0 received positive user feedback; 0.8.2 separates illustration generation from engineering drawing automation and adds four poster variants. See `TESTY_WYDANIA.md` for test status.

### Credits and distribution

Author / Autor: **SQ2KRR, 2026**. Existing third-party notices and licences remain in their respective resource directories. Original project code is provided under the MIT license (see `LICENSE`). Third-party assets retain their own licenses. This source snapshot does not contain all runtime resources.

## Nowości 0.8.2 / New in 0.8.2

- Plansze historyczne i plakaty powstają bez automatycznego tworzenia arkusza wykonawczego. Przycisk **Utwórz arkusz wykonawczy…** tworzy go na żądanie. Automat wykonawczy domyślnie tworzy jeden arkusz; **Dodatkowe arkusze i szczegóły** włącza rozbudowę.
- W plakacie wybierz akwarelę, przekrój przestrzenny (rodzaj i położenie cięcia w Rzutach i przekrojach), widok rozstrzelony (2–20 brył, automatyczne rozsunięcie wzdłuż osi obrazu) lub minimalistyczny. Oryginał modelu pozostaje niezmieniony.
- Przerwij zatrzymuje generowanie między etapami i w trakcie obliczeń widoczności. Pojedyncze operacje jądra CAD mogą nadal blokować interfejs do chwili ich zakończenia. Pamięć ostatnich rzutów jest unieważniana po zmianie geometrii lub ustawień rzutów.
- Historical plates and posters no longer automatically create engineering sheets. Create one separately if needed. The engineering drawing workflow defaults to one sheet; enable additional sheets and details explicitly.
- Poster variants: watercolour, actual 3D cutaway (set cutting direction and position), exploded view (2–20 solids, separated along the image axis), minimalist. Source geometry remains unchanged.
- Cancel works between operations and during visibility-buffer computation. Individual CAD kernel calls may still block the UI until they return. The last projection cache is invalidated on geometry or projection changes.

## Integracja 0.8.3 / Integration 0.8.3

Wersja rozwojowa: dokładniejsza preselekcja kierunków wlotów, współdzielona pamięć BREP w przebiegu opracowania, rejestr dowodów i zapis JSON z okna wyniku. Nie wykonano odbioru natywnego FreeCAD. Pochodzenie: `LICENCJE_INSPIRACJI.md`.

Development release: signed entrance coverage, per-run BREP cache, and evidence ledger JSON export. Native FreeCAD acceptance testing is pending.

## Integracja 0.8.4 / Integration 0.8.4

Menu **Dane wykonawcze i kontrola** zawiera cztery nowe jawnie uruchamiane narzędzia: audyt minimalnego zestawu istniejących rzutów, rozpoznanie dodatkowych cech (BREP i siatki), sprawdzenie ostatniego zapisu FCStd na kopii oraz uproszczoną ilustrację SVG. Nie usuwają rzutów, nie zmieniają źródła i nie zatwierdzają technologii. Automat nadal domyślnie tworzy jeden arkusz i zachowuje preferencję trzech rzutów. Szczegóły: `TESTY_WYDANIA.md`.

The advanced review menu includes minimum-view audit, additional feature recognition, saved-file integrity check on a temporary copy and explicitly simplified SVG illustration. Mesh estimates and proxy geometry are never used as production dimensions. Existing drawing and presentation workflows are unchanged.

## Stabilizacja 0.8.5 / Stabilisation 0.8.5

Bezpieczniejszy audyt rzutów i zapisu, obrócone obrysy siatek oraz ochrona obwiedni uproszczonej ilustracji. Nadal wydanie rozwojowe; natywny odbiór FreeCAD wymagany. / Safer view and save audits, rotated mesh contour diagnostics, and bounding-envelope validation of simplified illustrations. Development release pending native acceptance.

## Stabilizacja 0.8.6 / Stabilisation 0.8.6

PL: Domyślny tytuł nowych rysunków, plansz i plakatów pochodzi z etykiety dokumentu FreeCAD (korzeń drzewa). Pole Nazwa umożliwia własny tytuł. Puste pole przywraca automat. Istniejące tabliczki nie są samoczynnie zmieniane. Zabezpieczono budżet HLR oraz pamięć niekompletnych rzutów.

EN: New drawings and plates use the FreeCAD document label by default. Enter a custom name to override it. The package is complete: no updater is needed.
