# TechDraw Studio

**From a 3D model to an engineering drawing. / Od modelu 3D do rysunku technicznego.**

An independent FreeCAD add-on for editable workshop drawings, historical illustration and technical posters.

Niezależny dodatek do FreeCAD: edytowalne arkusze warsztatowe, plansze historyczne i plakaty techniczne.

**MIT · Offline · PL / EN · 8 styles / 8 stylów · SVG / PDF / PNG 300 dpi**

[Download / Pobierz](#download--pobieranie) · [Install / Instalacja](#installation--instalacja) · [English](#english) · [Polski](#polski) · [Gallery / Galeria](#gallery--galeria) · [Help / Pomoc](#help--pomoc)

## Download / Pobieranie

### Latest version / Najnowsza wersja — 1.0.10

## [Download TechDraw Studio 1.0.10 ZIP / Pobierz ZIP](https://github.com/SQ2KRR/TechDrawStudio/raw/refs/heads/main/docs/downloads/TechDrawStudio_1.0.10_MOD.zip)

**Preview / Wersja testowa** · 4.20 MiB · Full Mod folder / Kompletny folder do Mod

No installer or incremental updates. / Bez instalatora i nakładek aktualizacyjnych.

[What's new / Co nowego](RELEASE_NOTES_1.0.10.md) · [Installation guide / Instrukcja](docs/INSTALL.md) · [All versions / Wszystkie wydania](docs/DOWNLOAD.md)

#### What changed in 1.0.10 / Co poprawiono w 1.0.10

- Better centring of dimensioned views and sections. / Lepsze wyśrodkowanie zwymiarowanych rzutów i przekrojów.
- Automatic isometric placement and improved use of the sheet. / Automatyczne rozmieszczanie izometrii i lepsze wykorzystanie arkusza.
- **Fill / Wypełnij** scale option to fit the selected paper format.
- Improved plate orientation, hole-centre sections and chamfer callouts. / Usprawniony dobór orientacji płyt, przekroje przez osie otworów i opisy faz.

Tested on selected models in FreeCAD 1.0 on Linux. A reported Windows issue involving a fully modelled threaded flange remains open. / Sprawdzono na wybranych modelach w FreeCAD 1.0 pod Linuksem. Zgłoszenie dotyczące flanszy z modelowanym gwintem w Windows pozostaje otwarte.

<details>
<summary>Previous public release 1.0.0 / Poprzednie wydanie publiczne 1.0.0</summary>

[Download 1.0.0 ZIP / Pobierz 1.0.0 ZIP](https://github.com/SQ2KRR/TechDrawStudio/releases/download/v1.0.0/TechDrawStudio_1.0.0_MOD.zip) · 4.18 MiB

[Official release / Oficjalne wydanie](https://github.com/SQ2KRR/TechDrawStudio/releases/tag/v1.0.0) · [Offline package verification / Weryfikacja offline](docs/DOWNLOAD.md)

First public edition, based on the author-approved internal build 1.0.3. / Pierwsze wydanie publiczne, oparte na zaakceptowanej wersji wewnętrznej 1.0.3.

</details>

<details>
<summary>Checksums and source code / Sumy kontrolne i kod źródłowy</summary>

- 1.0.10 SHA-256: `b1c4c749fbce0645959c4d1d3f7dd6f47ea178acf4a46123816b6e052e670f78`
- 1.0.0 SHA-256: `a48d0d9a427e6208d8f646d076fffe767dbcc084a1d5c6aac34a20af9d3ac1dc`

The [RysunekTechniczny](RysunekTechniczny) source tree matches the 1.0.10 preview package. Earlier releases remain in Git history.

</details>

<p align="center"><img src="docs/assets/banner.jpg" alt="TechDraw Studio — promotional engineering illustration" width="100%"></p>

*Promotional artwork; real application exports are in the gallery. / Grafika promocyjna; rzeczywiste eksporty programu znajdują się w galerii.*

## Start here / Od czego zacząć

| I want to… / Chcę… | Go to / Przejdź do |
| --- | --- |
| Install the add-on / Zainstalować dodatek | [Installation / Instalacja](#installation--instalacja) |
| Create my first drawing / Utworzyć pierwszy rysunek | [User guide / Instrukcja](docs/INSTALL.md) |
| Explore the eight styles / Poznać osiem stylów | [Gallery / Galeria](#gallery--galeria) |
| See the latest changes / Sprawdzić nowości | [1.0.10](RELEASE_NOTES_1.0.10.md) · [History / Historia](CHANGELOG.md) |
| Report a problem / Zgłosić problem | [Issues](https://github.com/SQ2KRR/TechDrawStudio/issues) |
| Develop the add-on / Rozwijać dodatek | [Source code / Kod](RysunekTechniczny) · [Contributing](CONTRIBUTING.md) |

## Installation / Instalacja

1. Close FreeCAD. Move any previous copy of the add-on **outside** the `Mod` directory.
2. Extract the `RysunekTechniczny` folder from the selected release into the active profile's `Mod` directory.
3. Ensure `Mod/RysunekTechniczny/InitGui.py` exists. Start FreeCAD and select **TechDraw Studio**.
4. Open a model, select a solid or Body, choose a style and generate the drawing. Review the report.

Find the active `Mod` directory in the FreeCAD Python console:

```python
import os, FreeCAD as App
print(os.path.join(App.getUserAppDataDir(), "Mod"))
```

[Detailed installation and troubleshooting / Instalacja i pomoc](docs/INSTALL.md)

### First drawing / Pierwszy rysunek

Open a model → select the final solid or Body → choose a style → generate the drawing → review the dimensions and operation report.

Otwórz model → zaznacz końcową bryłę lub Body → wybierz styl → wygeneruj rysunek → sprawdź wymiary i raport operacji.

For a drawing that fills the selected sheet, choose **Fill / Wypełnij** in the scale settings. Keep the FCStd document if you want to edit the drawing later.

## English

TechDraw Studio is an independent FreeCAD add-on that helps automate the routine steps of creating an editable technical drawing from a 3D model. Choose a solid or assembly, select a style, review the proposed views and dimensions, and refine the result in FreeCAD.

### Workshop documentation

- Automatic selection and arrangement of orthographic views, isometric views and sections.
- Proposed dimensions, B-Rep feature recognition and leader callouts for holes, threads from PartDesign::Hole, and knurling from Surface Studio metadata.
- ISO-style and workshop sheets, Lwów 1931 and GOST PL styles, paper grid options, title blocks and persistent drawing numbering.
- Export to SVG, PDF and PNG (300 dpi), with the last successful export folder remembered.

### Presentation and historical illustration

- Leonardo da Vinci, Edison 1880 and Nikola Tesla 1888 styles.
- Technical posters with adjustable model colours and separate lettering controls (size, width, slant and weight).
- Offline operation, Polish/English interface and built-in resources; some specialist reports remain in Polish.

### Eight styles, three purposes

| Purpose | Styles |
| --- | --- |
| Engineering documentation | ISO-style, workshop, Lwów 1931, GOST PL |
| Historical illustration | Leonardo da Vinci, Edison 1880, Tesla 1888 |
| Presentation | Technical poster |

All styles are based on the selected model geometry. Historical plates are contemporary interpretations, not original historical or official patent documents.

## Polski

TechDraw Studio to hobbystyczny dodatek do FreeCAD, którego głównym celem jest ułatwienie przejścia od modelu przestrzennego do edytowalnego rysunku technicznego. Automat proponuje rzuty, przekroje, izometrię, wymiary i opisy cech; użytkownik może dalej poprawiać dokumentację w TechDraw.

- Współczesny arkusz ISO, warsztatowy, szkoła lwowska 1931 i GOST PL; osobne plansze Leonarda, Edisona, Tesli i plakaty.
- Rozpoznawanie otworów, gwintów z operacji Hole oraz moletowania z metadanych Surface Studio.
- Kolor modelu na plakacie, regulacja kroju i proporcji liternictwa, eksport SVG/PDF/PNG 300 dpi.
- Numeracja rysunków, zapamiętywanie ostatniego katalogu eksportu, lokalna praca offline. Interfejs PL/EN; część raportów specjalistycznych pozostaje po polsku.

Instalacja: zamknij FreeCAD, przenieś poprzednią kopię poza `Mod`, rozpakuj ZIP, sprawdź obecność `Mod/RysunekTechniczny/InitGui.py`, uruchom program i wybierz **TechDraw Studio**. Po opracowaniu rysunku zweryfikuj wymiary i dane technologiczne.

### Osiem stylów, trzy zastosowania

| Zastosowanie | Style |
| --- | --- |
| Dokumentacja techniczna | ISO, warsztatowy, Lwów 1931, GOST PL |
| Ilustracja historyczna | Leonardo, Edison 1880, Tesla 1888 |
| Prezentacja projektu | Plakat techniczny |

Arkusze techniczne można dalej edytować w TechDraw. Plansze i plakaty pozwalają przedstawić tę samą geometrię w odmiennym języku graficznym. Własne liternictwo, kolory modelu i format papieru można dopasować do projektu.

## Gallery / Galeria

<p align="center"><a href="docs/gallery-v1/knob-workshop-final.jpg"><img src="docs/gallery-v1/knob-workshop-final.jpg" width="94%" alt="Editable workshop drawing — knurled knob"></a></p>

| Leonardo — custom lettering | Technical poster — excavator arm |
|:---:|:---:|
| [![Leonardo](docs/gallery-v1/knob-leonardo-calligraphy.jpg)](docs/gallery-v1/knob-leonardo-calligraphy.jpg) | [![Excavator](docs/gallery-v1/excavator-poster-blue.jpg)](docs/gallery-v1/excavator-poster-blue.jpg) |

| Edison 1880 | Tesla 1888 | Tesla — assembly |
|:---:|:---:|:---:|
| [![Edison](docs/gallery-v1/knob-edison-1880.jpg)](docs/gallery-v1/knob-edison-1880.jpg) | [![Tesla](docs/gallery-v1/knob-tesla-1888.jpg)](docs/gallery-v1/knob-tesla-1888.jpg) | [![Assembly](docs/gallery-v1/excavator-tesla-1888.jpg)](docs/gallery-v1/excavator-tesla-1888.jpg) |

| Copper | Blue | Green |
|:---:|:---:|:---:|
| [![Copper](docs/gallery-v1/knob-poster-copper.jpg)](docs/gallery-v1/knob-poster-copper.jpg) | [![Blue](docs/gallery-v1/knob-poster-blue-front.jpg)](docs/gallery-v1/knob-poster-blue-front.jpg) | [![Green](docs/gallery-v1/knob-poster-green.jpg)](docs/gallery-v1/knob-poster-green.jpg) |

| Lwów 1931 | GOST PL | ISO-style grid |
|:---:|:---:|:---:|
| [![Lwów](docs/gallery-v1/knob-lwow-1931.jpg)](docs/gallery-v1/knob-lwow-1931.jpg) | [![GOST](docs/gallery-v1/knob-gost-pl.jpg)](docs/gallery-v1/knob-gost-pl.jpg) | [![ISO](docs/gallery-v1/knob-iso-grid.jpg)](docs/gallery-v1/knob-iso-grid.jpg) |

[All 18 examples / Wszystkie 18 przykładów](docs/GALLERY.md) · [Full image directory](docs/gallery-v1)

*Actual development exports, resized and with sample author names anonymized. Patent-style plates are illustrative, not official patent documents. The excavator example uses FreeCAD’s AssemblyExample model. Always verify technical dimensions and completeness before manufacturing.*

## Help / Pomoc

**FreeCAD requirements / Wymagania:** FreeCAD with TechDraw, Python and PySide supplied by FreeCAD. No separate font installation is required. / FreeCAD z TechDraw oraz dołączonym Pythonem i PySide. Nie trzeba osobno instalować czcionek.

- Workbench missing? / Brak środowiska pracy? [Installation and troubleshooting / Instalacja i rozwiązywanie problemów](docs/INSTALL.md).
- Report bugs with the add-on version, FreeCAD version, operating system, settings, operation report and a model that can be shared. / Przy zgłoszeniu podaj wersję dodatku, FreeCADa, system, ustawienia, raport i model, który można udostępnić.
- [Open an issue / Zgłoś błąd](https://github.com/SQ2KRR/TechDrawStudio/issues) · [Contributing / Współpraca](CONTRIBUTING.md)

Before manufacturing, verify the views, dimensions, tolerances, material and other technological requirements. / Przed wykonaniem części sprawdź rzuty, wymiary, tolerancje, materiał i pozostałe wymagania technologiczne.

## Project philosophy / Filozofia projektu

I develop TechDraw Studio for myself and the FreeCAD community. It is my hobby, not a business. Feel free to use, modify, improve, or commercialize it under MIT. If someone builds something better or succeeds in business thanks to this work, I am happy for them.

Tworzę TechDraw Studio dla siebie i dla społeczności FreeCAD. To moje hobby, nie działalność zarobkowa. Jeżeli ktoś dzięki tej pracy stworzy coś lepszego, rozwinie własny biznes albo zarobi pieniądze, cieszę się jego sukcesem.

**Free is a fair price. / Za darmo to uczciwa cena.**

## License / Licencja

[MIT](LICENSE) for original code and project materials released under it. Third-party fonts and software adaptations retain their own notices. See [Third-party notices](THIRD_PARTY.md).

FreeCAD is a separate project. TechDraw Studio is independent and is not an official FreeCAD add-on or a standards certification tool. Contributions and reproducible bug reports are welcome.

---
<p align="center"><a href="docs/GALLERY.md"><img src="docs/assets/real-output-gallery.jpg" alt="Six actual TechDraw Studio drawing examples" width="100%"></a></p>
