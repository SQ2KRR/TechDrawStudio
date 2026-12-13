# Historia zmian

## 1.0.10 · wersja testowa

Wyśrodkowanie zwymiarowanych rzutów i przekrojów, rozmieszczenie izometrii i dobór formatu przy ręcznej podziałce. Wersja obejmuje też poprawki orientacji płyt, cięć przez otwory i odnośników faz z 1.0.9. [Opis zmian i testów](RELEASE_NOTES_1.0.10.md).

## 1.0.8 · wersja testowa

Układ trzech rzutów, eksport PNG i usprawnienia wymiarowania. [Opis zmian](RELEASE_NOTES_1.0.8.md).

## 1.0.0 · pierwsze publiczne wydanie

Wydanie publiczne 1.0 (wersja techniczna 1.0.0) powstało z zatwierdzonego pakietu wewnętrznego 1.0.3. Zachowano wszystkie funkcje, silnik geometryczny, zasoby i ustawienia. Poniżej oryginalna historia etapów wewnętrznych. Numeracja etapów nie oznacza wcześniejszych wydań publicznych.

## Etap wewnętrzny 1.0.3 · 12 grudnia 2026 · Eksport we wszystkich stylach

- Pasek zapisu SVG, PDF i PNG 300 dpi nad arkuszem ISO, warsztatowym, GOST PL i Lwów 1931. Te same przyciski na planszach Leonarda, Edisona, Tesli i plakacie.
- Wspólny folder zapisu w profilu FreeCAD, zapamiętywany po udanym eksporcie. Anulowanie i nieudany zapis nie zmieniają folderu.
- Automatyczna propozycja wolnej nazwy i kontrola pliku przed zastąpieniem wcześniejszej kopii.
- Eksport bieżącego arkusza z zachowaniem rozmiaru papieru. Korekta pustych ścieżek w PDF powstających z wcięć tekstu tabliczki w Qt 5.
- Wersja bazowa 1.0.2. Zachowano obliczenia geometrii, numerację, opcje koloru i pisma oraz sposób instalacji.

## Etap wewnętrzny 1.0.2 · 12 grudnia 2026 · Kolor modelu i pismo plansz

- Wybór barwy modelu w podstawowych ustawieniach plakatu. Powrót do palety jednym przyciskiem, bez zmiany powierzchni w dokumencie CAD.
- Dziewięć krojów do wyboru, w tym oba pisma używane na planszy Tesli. Niezależne ustawienia dla poszczególnych grup napisów oraz stylów.
- Próbka z własnym tekstem, regulacja szerokości, wielkości, pochylenia i pogrubienia. Eksport korzysta z tych samych konturów co plansza.
- Dopasowanie zmodyfikowanych napisów do ozdobników i pasów podpisów. Gdy brakuje miejsca, karta danych próbuje zmniejszyć pismo przed pominięciem pozycji.
- Bez zmian w sposobie rejestracji środowiska, geometrii modeli i domyślnych ustawieniach wydania 1.0.1.

## Etap wewnętrzny 1.0.1 · 12 grudnia 2026 · Poprawki plakatu

**Kolorowy model na plakacie także dla zespołów.** Ramię koparki (przykład AssemblyExample z FreeCAD) wychodziło jako sam rysunek konturowy, choć wybrano „Kolorowy model”. Przyczyna: OCCT zwracał pustą siatkę dla płaskich ścian ogniwa łyżki złożonych z samych łuków, a jedna pusta ściana odrzucała siatkę całego widoku. Teselacja ponawia teraz próbę z drobniejszą odchyłką, a potem przez MeshPart; pomijalnie mała ściana nie blokuje reszty. Dotyczy też cieniowania rzutów, kreskowania przekrojów i tworzących walców.

**Większe rzuty wokół widoku ogólnego.** Układ centralny dobiera szerokość kolumn bocznych, podział rzutów na strony i ułożenie w jednej lub dwóch podkolumnach tak, by podziałka rzutów była największa, a widok ogólny pozostał wyraźnie największy. Pokrętło Ø40 z pięcioma rzutami: 1:1 zamiast 1:4; ramię koparki: 1:10 zamiast 1:20. Krótkie wymiary mają groty na zewnątrz („103,4” nie ginie pod strzałkami), a litery odnośników omijają pasy wymiarów.

**Dane i legenda plakatu.**
- Zespół: najpierw liczba części, gabaryt, materiał i masa, potem cechy wykonawcze z nazwą części („Bucket: gwint …”). Zwykłe otwory poszczególnych części nie zajmują już karty — podsumowuje je wiersz „Otwory: …”. Długie wyliczenia średnic skrócone wielokropkiem (pełne w raporcie).
- Legenda objaśnia tylko litery widoczne na plakacie; gdy brakuje miejsca, najpierw mniejsze pismo i więcej kolumn.
- Nazwy części bez przyrostków łączy FreeCAD („Boom001” → „Boom”), gdy skrót jest jednoznaczny.
- „Widok od +Z” z arkusza podpisany względem znanych rzutów („widok z tyłu”).
- Litery na dużym widoku ogólnym znajdują miejsce dalej od kotwicy (wcześniej pokrętło nie miało ani jednej).

**Przekroje na planszach** dostają opisy cech jak pozostałe figury (gwintowany otwór w przekroju to „Gwint M3 – 6H”, a nie „otwór Ø2,5”). Ściany przekroju są wiązane ze ścianami modelu geometrycznie, nie po numerze. Jedna ściana należąca do kilku cech dostaje opis najważniejszej (gwint przed otworem pod gwint).

**Notatki Leonarda** dzielone między pola na granicy zdań — gabaryt nie urywa się w pół liczby.

**Sprawdzono** w FreeCAD 26.3.0 (Linux, GUI pod Xvfb): plakat AssemblyExample (13 części) w trybach jeden kolor, kolory części i pióro; plakat pokrętła z modelu (5 rzutów) i z arkusza; plansze Leonardo, Tesla, Edison; arkusze ISO i warsztatowy.

## Etap wewnętrzny 1.0.0 · 12 grudnia 2026 · Wydanie

**Rozpoznawanie cech bryły (nowy moduł rt_rozpoznanie_cech).** Analiza ścian B-Rep zamiast krawędzi rzutu: otwory przelotowe i nieprzelotowe, wytoczenia, wybrania pierścieniowe wokół piasty, gwinty z PartDesign::Hole (także kilka okręgów w jednym szkicu i operacje powielone szykiem), wielowypusty i uzębienia z liczbą zębów, wzory otworów na okręgu podziałowym, czopy, fazy, stożki oraz moletowanie z danych Surface Studio. Wynik w raporcie („Rozpoznane cechy”), w opisach plansz i w odnośnikach arkusza. W zespole każda bryła jest rozpoznawana osobno.

**Gwint i moletowanie na każdym arkuszu wykonawczym** (ISO, warsztatowy, GOST PL, Lwów 1931 — wcześniej tylko ISO i warsztat, a opis moletowania nie powstawał wcale):
- odnośnik z półką „M3 – 6H” wskazujący otwór (w widoku od czoła — łuk 3/4 średnicy nominalnej, w przekroju — cienkie linie gwintu); jednakowe otwory jednym odnośnikiem „2× M5 – 6H, gł. 8”;
- automatyczny wymiar Ø wiertła pod gwint (np. Ø2,5) zastąpiony oznaczeniem gwintu;
- „Moletowanie RGE 1,0 DIN 82” z fragmentem wzoru moletu na tworzącej walca (kąty wg DIN 82, linie cienkie ciągłe).
- Przyczyna braku opisu moletowania: podpis geometrii liczony z eksportu BREP zmieniał się po dobudowaniu siatki wyświetlania, więc kontrola odrzucała każdy opis. Podpis liczony jest teraz z niezmienników geometrii.

**Plansze epok.**
- Przywrócono pismo historyczne: domyślnie litery rysowane piórem STUDIO (Leonardo, Tesla, Edison). Nowy przełącznik „Pismo”: Pióro historyczne / Druk klasyczny (Old Standard, Fondamento) z próbką w panelu. „Fig.” Tesli zawsze kaligrafią.
- Widok ogólny (izometria) pokazuje czoło części, także gdy kamera 3D patrzyła od tyłu (pokrętło od strony wskaźnika, nie kieszeni). Dotyczy plansz, plakatu i izometrii arkusza.
- Plakat z arkusza: większe rzuty boczne (koniec podziałek 1:10 dla małych części) i podpisy rzutów bez przyrostków FreeCAD („przód001” → „widok z przodu”).
- Opisy techniczne zwięzłe i warsztatowe („Gwint M3 – 6H”, „Moletowanie RGE 1,0 DIN 82 na Ø40”, „Wielowypust wewnętrzny z = 18”) zamiast wpisów diagnostycznych Surface Studio.
- Tytuł, podpisy figur i notatki planszy należą do modelu: po wybraniu innego modelu wracają do domyślnych (wcześniej np. „Ramię koparki” trafiało na planszę pokrętła).

**Panel.** Karta „Najważniejsze ustawienia” zaraz pod stylem: nazwa, numer, materiał, autor i — zależnie od stylu — format, orientacja, podziałka, przekrój, izometria albo pismo, papier, pismo lustrzane, format planszy. Pozostałe kroki w zwiniętej karcie „Więcej ustawień”, narzędzia specjalne w „Zaawansowane”.

**Arkusze.**
- Wymiary zaokrąglane jak przy ręcznym wymiarowaniu: najwyżej 2 miejsca po przecinku (kąty 1) — 9,93 zamiast 9,925278.
- Podpis przekroju („Przekrój A–A”) jest przeszkodą przy układaniu wymiarów i odnośników; na kolejnych arkuszach tego samego modelu bez przyrostka „001”.
- Zgodność z Pythonem 3.10–3.11: usunięto zapis f-string wymagający Pythona 3.12 (panel nie otwierał się w części instalacji FreeCAD).

**Sprawdzono** w FreeCAD 26.3.0 (conda-forge, Linux, GUI pod Xvfb) na modelu pokrętła z gwintem M3, moletowaniem RGE i wielowypustem, na kołnierzu z gwintami M6 i 2× M5 oraz na zespole obu części: arkusze ISO, warsztatowy, GOST PL i Lwów 1931, plansze Leonardo, Tesla, Edison w obu trybach pisma, plakat z modelu i z arkusza, kamera od przodu i od tyłu. Windows i wydruk fizyczny nie były sprawdzane.

## 0.9.2 · 12 grudnia 2026 · Wydanie testowe

- Rejestracja środowiska poprzedza import tłumaczeń, modułów rysunkowych i czcionek. Zachowano identyfikator RysunekTechnicznyWorkbench.
- Samodzielne makro instalacyjne wybiera profil używany przez uruchomiony FreeCAD, kontroluje integralność plików, rozpoznaje ukrycie środowiska i zachowuje kopie przy aktualizacji.
- Instalacja ręczna używa bezpośrednio InitGui.py. W repozytorium pozostaje package.xml. Silnik rysunkowy jest zgodny z 0.9.1.

## 0.9.1 · 12 grudnia 2026 · Wydanie testowe

- Rejestracja środowiska i menu po dodaniu obsługi języków. Zachowano identyfikator RysunekTechnicznyWorkbench.
- Rozpoznawanie nadrzędnego arkusza w FreeCAD 1.0, także dla elementów grupy rzutów. Kontrola BREP korzysta z niezależnej kopii kształtu.
- Dodatkowe propozycje położenia wymiarów i rezerwa na oznaczenia przekrojów. Kontrola rzeczywistej pozycji adnotacji po przyciągnięciu w TechDraw.
- Widoczne ostrzeżenie o rozbieżności danych gwintu. Odczyt nie zmienia parametrów Hole.
- Czytelny postęp, powrót obsługi zaznaczenia po zamknięciu panelu oraz okno informacji z pomocą offline i kopiowaniem wersji.
- Obsługa układu pisma w Qt 5. Nowe tła i miniatury utworzone lokalnie. Dodano metadane FreeCAD, instrukcję PL/EN i informacje licencyjne.

## 0.9.0

- Polski i angielski interfejs, wybór języka tabliczki, odczyt danych gwintu z zapisanego dokumentu.
- W archiwum do przeglądu źródeł brakowało zasobów potrzebnych do normalnego użycia. Instalację należy wykonać z kompletnego wydania.

## 0.8.x

- Automatyczny układ i wymiarowanie, kontrola arkuszy, dobór rzutów, numeracja i warianty szablonów.
