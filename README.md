<p align="center"><img src="docs/assets/banner.jpg" alt="TechDraw Studio 1.0 — promotional artwork" width="100%"></p>

# TechDraw Studio 1.0

**From a 3D model to a workshop drawing.**  
Automatic engineering drawings, historical plates and technical posters for FreeCAD.

[English](#english) · [Polski](#polski) · [Gallery](#gallery--galeria) · [Downloads](#download--pobieranie) · [Installation](#installation--instalacja) · [Issues](https://github.com/SQ2KRR/TechDrawStudio/issues)

**MIT · offline · PL / EN · 8 drawing styles**

> *The title banner is promotional artwork. The gallery below contains real application exports.*

## Download / Pobieranie

**TechDraw Studio 1.0.10 preview** · [Download ZIP / Pobierz ZIP](https://github.com/SQ2KRR/TechDrawStudio/raw/refs/heads/main/docs/downloads/TechDrawStudio_1.0.10_MOD.zip) · [Changes and installation / Zmiany i instalacja](RELEASE_NOTES_1.0.10.md)

**First public edition 1.0 (1.0.0)** — based on the author-approved internal build 1.0.3.

### [Download TechDraw Studio 1.0.0 ZIP / Pobierz ZIP](https://github.com/SQ2KRR/TechDrawStudio/releases/download/v1.0.0/TechDrawStudio_1.0.0_MOD.zip)

[Release notes and official release](https://github.com/SQ2KRR/TechDrawStudio/releases/tag/v1.0.0) · 4.18 MiB · ready to install.
- [Verified package instructions](docs/DOWNLOAD.md) — reconstruct the complete ZIP from the repository as an offline verification alternative.
- [Website files](docs/index.html) · [Polska wersja](docs/pl.html) — GitHub Pages site sources. The public website can be activated in Settings → Pages (`main` / `docs`).
- SHA-256: `a48d0d9a427e6208d8f646d076fffe767dbcc084a1d5c6aac34a20af9d3ac1dc`.

The [RysunekTechniczny](RysunekTechniczny) source tree matches the 1.0.10 preview package. Earlier 0.9.0 source-preview files remain available in Git history.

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

## Polski

TechDraw Studio to hobbystyczny dodatek do FreeCAD, którego głównym celem jest ułatwienie przejścia od modelu przestrzennego do edytowalnego rysunku technicznego. Automat proponuje rzuty, przekroje, izometrię, wymiary i opisy cech; użytkownik może dalej poprawiać dokumentację w TechDraw.

- Współczesny arkusz ISO, warsztatowy, szkoła lwowska 1931 i GOST PL; osobne plansze Leonarda, Edisona, Tesli i plakaty.
- Rozpoznawanie otworów, gwintów z operacji Hole oraz moletowania z metadanych Surface Studio.
- Kolor modelu na plakacie, regulacja kroju i proporcji liternictwa, eksport SVG/PDF/PNG 300 dpi.
- Numeracja rysunków, zapamiętywanie ostatniego katalogu eksportu, lokalna praca offline. Interfejs PL/EN; część raportów specjalistycznych pozostaje po polsku.

Instalacja: zamknij FreeCAD, przenieś poprzednią kopię poza `Mod`, rozpakuj ZIP, sprawdź obecność `Mod/RysunekTechniczny/InitGui.py`, uruchom program i wybierz **TechDraw Studio**. Po opracowaniu rysunku zweryfikuj wymiary i dane technologiczne.

## Project philosophy / Filozofia projektu

I develop TechDraw Studio for myself and the FreeCAD community. It is my hobby, not a business. Feel free to use, modify, improve, or commercialize it under MIT. If someone builds something better or succeeds in business thanks to this work, I am happy for them.

Tworzę TechDraw Studio dla siebie i dla społeczności FreeCAD. To moje hobby, nie działalność zarobkowa. Jeżeli ktoś dzięki tej pracy stworzy coś lepszego, rozwinie własny biznes albo zarobi pieniądze, cieszę się jego sukcesem.

**Free is a fair price. / Za darmo to uczciwa cena.**

## License / Licencja

[MIT](LICENSE) for original code and project materials released under it. Third-party fonts and software adaptations retain their own notices. See [Third-party notices](THIRD_PARTY.md).

FreeCAD is a separate project. TechDraw Studio is independent and is not an official FreeCAD add-on or a standards certification tool. Contributions and reproducible bug reports are welcome.

---
<p align="center"><a href="docs/GALLERY.md"><img src="docs/assets/real-output-gallery.jpg" alt="Six actual TechDraw Studio drawing examples" width="100%"></a></p>
