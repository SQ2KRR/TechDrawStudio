# Historia zmian

## 1.0.10 · Wersja testowa

- Rzuty i przekroje tworzą zwarty, wyśrodkowany zespół. Po wymiarowaniu generator może przesunąć cały zestaw nad tabliczką z zachowaniem wzajemnego wyrównania.
- Współczesny generator automatyczny planuje izometrię po wymiarach i odnośnikach. Widok poglądowy zajmuje miejsce przy rzucie głównym i jest ograniczony rozmiarem jego obrysu.
- Przy ręcznej podziałce automatyczny dobór formatu preferuje najmniejszy mieszczący wyrównane widoki arkusz.

## 1.0.9 · Wersja testowa

- Dla płyt o takim samym pokryciu otworów i przekrojów planer preferuje mniejszą obwiednię rzutu, a przy remisie szerszy układ. Na modelu „holebox” eliminuje to obrót rzutu o 45° i umożliwia użycie wymiarów ze szkicu.
- W układzie trzech rzutów domyślne położenie przekroju pozwala użyć rozpoznanego cięcia przez oś otworu w wybranym kierunku.
- Odnośniki wybierają grot z dostępnych wartości FreeCAD. Poprawny odnośnik fazy powstaje przed usunięciem zastępowanych wymiarów.

## 1.0.8 · Wersja testowa

- Pusty rzut nie blokuje pomiarów na gotowych widokach. Raport wskazuje pominięty rzut, a jego obwiednia służy wyłącznie do zarezerwowania miejsca.
- Układ trzech rzutów wypełnia arkusz przy podziałce automatycznej, również po wczytaniu wcześniejszych preferencji. Podziałka ręczna jest respektowana.
- Osobny przycisk „PNG…” otwiera zapis arkusza w 300 DPI.

## 1.0.7 · Wersja testowa

- Wybranie układu trzech rzutów przełącza skalę zalecaną na wypełnienie arkusza. Podziałkę można potem zmienić w panelu.
- W tym układzie przekrój ustawiony na 50% przechodzi przez oś kanału, jeśli analiza rozpoznała dominujący kanał. Można wyłączyć cięcie lub ustawić własne położenie.
- Przed wymiarowaniem dodatek czeka na rzuty i ponawia obliczanie brakujących obrysów. Gabaryt może zostać przeniesiony na gotowy rzut tej samej grupy, a brak obrysu trafia do raportu.
- Jeżeli pierwsza z równoważnych projekcji nie mieści wymiaru długości, planer sprawdza następne projekcje.

## 1.0.6 · Wersja testowa

- Przycisk „Zapisz jako…” przy opracowaniu rysunku zapisuje bieżący arkusz jako PNG lub JPG w 300 DPI albo jako natywny PDF lub SVG.
- Ustawienie „3 rzuty i maks. 1 przekrój” we współczesnych stylach ISO i warsztatowym tworzy przód, górę i lewy bok w jednej podziałce. Przekrój wynika z ustawienia panelu. Widoki dodatkowe są dostępne w trybie doboru automatycznego.

## 1.0.5 · Wersja testowa

- Analiza w kreatorze przelicza zaległe operacje modelu przed pobraniem geometrii. Dotyczy również zależności źródła, które FreeCAD oznaczył jako oczekujące na przeliczenie.
- Komunikat podaje nazwę operacji i stan FreeCAD, gdy geometria nadal wymaga przeliczenia lub zawiera błąd. Kontrola po analizie zachowuje porównanie podpisu BREP.

## 1.0.4 · Wersja testowa na bazie 1.0.2 MOD

- Głębokość potwierdzonej zamkniętej kieszeni można wymiarować na bocznym rzucie z liniami niewidocznymi. Automat sprawdza obie krawędzie ścian między wlotem a dnem i tworzy natywny wymiar TechDraw. Przekrój i linie widoczne mają pierwszeństwo, gdy dają ten sam wymiar.
- Dobór widoków zachowuje dodatkowy rzut boczny, jeśli przekrój omija dno kieszeni. Przeliczenie linii niewidocznych odbywa się przed planowaniem wymiarów.
- Raport po dopracowaniu ponownie odczytuje geometrię i zapisane wymiary. Dwie potwierdzone współrzędne środka od krawędzi obrysu na jednym rzucie pokrywają położenie osi w raporcie.

## 1.0.2 · 13 grudnia 2026 · Uwagi z forum FreeCAD (klocek „holebox”)

**Rzuty bez nadmiaru.** Płyta z wyciągnięcia (stały przekrój: dwa poziomy czół, ściany boczne i otwory równoległe do wyciągnięcia) dostaje rzut główny wzdłuż wyciągnięcia i przekrój przez otwory zamiast trzech rzutów. Bez otworów — rzut główny i jeden rzut boczny. Grubość wymiarowana na przekroju. Przekrój stoi w rzucie (pod rzutem przy cięciu poziomym, obok przy pionowym), gdy nie zmniejsza to podziałki; odstęp mieści strzałkę z literą cięcia i pas wymiarów.

**Osie otworów.** Krzyż osi (cienka kreska–kropka, ISO 128-20 typ 04, 3 mm poza obrysem) w rzucie od czoła, oś wzdłuż otworu w przekroju i w rzucie z liniami niewidocznymi. Współosiowe stopnie dzielą jedną oś. Osie części obrotowych także w rzutach bocznych.

**Położenie otworów.** Wymiary ze szkicu konstruktora (więzy odległości punkt–prosta, punkt–punkt, DistanceX/Y) trafiają na rzut równoległy do szkicu jako natywne wymiary TechDraw; wymiar, który już jest na arkuszu (także gabaryt na innym rzucie), nie jest powtarzany. Otwór bez więzów położenia: od osi części obrotowej, a w płycie od najbliższej prostej krawędzi obrysu. Szyki i wzory na okręgu opisuje rozstaw. Wymiar szczegółowy stoi bliżej rzutu, gabaryt dalej; gdy drugi pas wymiarów wychodzi poza ramkę, rzuty przesuwają się w stronę wolnego miejsca.

**Faza zawsze opisana, jednym zapisem.** Rozpoznanie płaskiej fazy krawędzi (dwie płaszczyzny w wypukłym narożniku) i odnośnik „5 × 45°” na linii fazy zamiast dwóch wymiarów nóg; jednakowe fazy — „4× 5 × 45°”. Fazy stożkowe części toczonych też dostają odnośnik. Przyczyna braku opisu: przy włączonych liniach niewidocznych automat nie łączył nóg fazy w parę.

**Linie niewidoczne.** Rzut, który przy włączonych liniach niewidocznych ich nie pokazał (HLR liczone w tle), jest liczony ponownie. Automat sam włącza je w rzutach bocznych, gdy głębokości otworu lub dna kieszeni nie pokazuje żaden przekrój.

**Sprawdzono** w FreeCAD 26.3.0 (Linux, GUI pod Xvfb): holebox.FCStd z forum (ISO, warsztatowy, GOST PL), płyta z kieszenią i dwoma otworami (więzy w szkicach), pokrętło (ISO, warsztatowy, linie niewidoczne włączone i wyłączone), kołnierz z gwintami w szyku, zespół kołnierza i pokrętła; plansze Leonardo, Tesla i plakat bez zmian.

## 1.0.1 · 12 grudnia 2026 · Poprawki plakatu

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

## 1.0.0 · 12 grudnia 2026 · Wydanie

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
