# TechDraw Studio

**From a 3D model to a workshop drawing. From a workshop drawing to a piece of engineering history.**

[English](#english) · [Polski](#polski) · [Gallery / Galeria](#gallery--galeria) · [Release status / Stan wydania](#release-status--stan-wydania)

![Technical poster in a copper colour palette](docs/gallery/copper-poster.jpg)

*FreeCAD · Precision 02 — Kaliber · 0.9.0 development preview · Offline · PL / EN*

## Project philosophy / Filozofia projektu

I develop TechDraw Studio for myself and the FreeCAD community. It is my hobby, not a business. Feel free to use, modify, improve or commercialize it under the MIT license. If someone builds something better or succeeds in business thanks to this work, I am happy for them. Free is a fair price.

Tworzę TechDraw Studio dla siebie i dla społeczności FreeCAD. To moje hobby, nie działalność zarobkowa. Możesz korzystać z programu, rozwijać go i wykorzystywać komercyjnie na warunkach licencji MIT. Jeżeli ktoś dzięki tej pracy stworzy coś lepszego albo odniesie sukces w biznesie, cieszę się jego sukcesem. Za darmo to uczciwa cena.

## English

TechDraw Studio is an independent hobby workbench for FreeCAD. It started with a practical question: why should turning a finished 3D model into a readable drawing take so much manual work? It brings together two complementary approaches: modern engineering documentation and presentation plates inspired by the history of technical drawing.

A machinist needs clear dimensions and views. A presentation needs a different kind of drawing: expressive lines, careful typography and an attractive composition. Both can start from the same model, without altering its source geometry.

### What it offers

| Engineering drawings | Historical illustrations and posters |
| --- | --- |
| Native TechDraw sheets, automatic view selection, sections and scale | Leonardo da Vinci, Edison and Tesla-inspired plates |
| ISO/workshop profiles, A4/A3, landscape or portrait | Historical lettering, paper textures and shading |
| First-angle and third-angle projection, title blocks and grids | Technical posters: pen, colour, watercolour, cutaway, exploded and minimalist variants |
| Sequential drawing numbers saved locally | Editable captions, SVG, PDF and PNG export |
| Hole and thread metadata; Surface Studio relief metadata when available | Separate presentation and manufacturing workflows |

The main interface is available in Polish and English, with an independent choice of language for modern title blocks. Some specialist reports and automatically generated notes are still Polish. Ordinary use is designed to work offline, without a separate installer or an online service.

### Installation (preview)

The current repository is a **source preview**, not an installation package. See [source preview notes](README_SOURCE.md) and [resource inventory](BRAKUJACE_ZASOBY.json). Once a complete installation ZIP is published, close FreeCAD, extract the archive and copy the `RysunekTechniczny` folder into your personal `Mod` directory. Back up any previous copy outside `Mod`. To locate the directory, run in the FreeCAD Python console:

```python
import os
print(os.path.join(App.getUserAppDataDir(), 'Mod'))
```

Restart FreeCAD, select the **Technical drawing / Rysunek techniczny** workbench, choose a model and a drawing style. The main panel contains tooltips; the header menu selects the interface language (restart required). The project does not claim compatibility with every FreeCAD version or complete standards compliance.

## Polski

TechDraw Studio powstało z praktycznej potrzeby. Skoro już mam gotowy model 3D, dlaczego przygotowanie czytelnego rysunku ma wymagać tylu ręcznych czynności?

To niezależny, hobbystyczny dodatek do FreeCAD, łączący współczesny rysunek techniczny z dawną sztuką kreślenia. Z jednej strony ma pomagać w przygotowaniu dokumentacji dla warsztatu, z drugiej pozwala zobaczyć własny projekt w stylu dawnych wynalazców i konstruktorów. Nie zastępuje technologa ani konstruktora, lecz ogranicza powtarzalną pracę.

### Możliwości

- Natywne arkusze TechDraw, automatyczny dobór rzutów, przekrojów i podziałki, rozpoznawanie cech oraz wymiarowanie.
- Rysunki ISO i warsztatowe, formaty A4/A3, orientacja, ramki, tabliczki, rzutowanie europejskie i amerykańskie, papier gładki, kratka lub papier milimetrowy.
- Automatyczna numeracja rysunków, zapamiętywana po ponownym uruchomieniu FreeCAD.
- Plansze inspirowane Leonardem da Vinci, Edisonem i Teslą, profile szkoły lwowskiej i GOST oraz plakaty techniczne z własnymi kompozycjami.
- Odczyt danych gwintów z historii modelowania i parametrów moletowania zapisanych przez Surface Studio, jeżeli są dostępne i powiązane z modelem.
- Polski i angielski panel główny, osobny język tabliczek, edytowalne opisy i eksport plansz SVG/PDF/PNG. Część zaawansowanej diagnostyki i opisów nadal jest po polsku.

### Instalacja (wersja testowa)

Obecne repozytorium jest **podglądem źródeł**, a nie pakietem instalacyjnym. Zobacz [informacje o źródłach](README_SOURCE.md) i [wykaz brakujących zasobów](BRAKUJACE_ZASOBY.json). Po udostępnieniu zatwierdzonego pakietu ZIP zamknij FreeCAD, rozpakuj archiwum i skopiuj folder `RysunekTechniczny` do katalogu `Mod` użytkownika. Poprzednią wersję zachowaj poza `Mod`. Położenie katalogu można odczytać z konsoli Pythona poleceniem podanym w instrukcji angielskiej powyżej. Uruchom program i wybierz środowisko **Rysunek techniczny**. W menu nagłówka wybierzesz język interfejsu; zmiana wymaga restartu.

## Gallery / Galeria

### Leonardo da Vinci — a drawing from the notebook / szkic z notatnika

![Leonardo-style knob illustration](docs/gallery/leonardo-knob.jpg)

*Earlier development screenshot, detail of the main illustration / wcześniejszy zrzut z prac rozwojowych, fragment głównej ilustracji.*

### Technical poster / Plakat techniczny

![Copper-coloured knob poster with orthographic views](docs/gallery/copper-poster.jpg)

*Earlier exported SVG, copper palette / wcześniejsza plansza SVG, paleta miedzi.*

### Drawing styles / Style rysunku

The following are the actual style selector thumbnails from the 0.9.0 package, not acceptance-test renders. / Poniżej oryginalne miniatury wyboru stylu z pakietu 0.9.0, a nie wyniki testów odbiorczych.

| Leonardo | Edison 1880 | Tesla 1888 |
| :---: | :---: | :---: |
| ![Leonardo](docs/gallery/style-leonardo.png) | ![Edison](docs/gallery/style-edison.png) | ![Tesla](docs/gallery/style-tesla.png) |
| **Lviv school 1931** | **GOST PL** | **Technical poster** |
| ![Lviv](docs/gallery/style-lwow1931.png) | ![GOST](docs/gallery/style-gost.png) | ![Poster](docs/gallery/style-plakat.png) |
| **Modern ISO** | **Workshop** | |
| ![ISO](docs/gallery/style-iso.png) | ![Workshop](docs/gallery/style-warsztat.png) | |

## Release status / Stan wydania

**0.9.0 — development preview, not 1.0.** The original code is published under MIT in [RysunekTechniczny](RysunekTechniczny). The complete installation archive remains pending asset review and GUI acceptance. The source preview deliberately omits fonts, glyph atlases and historical texture resources. See [changelog](CHANGELOG.md) and [acceptance tests](RysunekTechniczny/TESTY_WYDANIA.md). Automated non-CAD tests cover layout, paper, numbering, text rendering and language resources; actual drawing quality must still be reviewed in FreeCAD. Always verify dimensions, threads, tolerances, material and completeness before manufacturing. No certification is claimed.

**0.9.0 — wydanie testowe, nie 1.0.** Kod własny opublikowano na licencji MIT w katalogu [RysunekTechniczny](RysunekTechniczny). Kompletny pakiet instalacyjny wymaga przeglądu zasobów i odbioru w FreeCAD. Podgląd źródeł celowo nie zawiera czcionek, atlasów glifów i tekstur historycznych. Zobacz [historię zmian](CHANGELOG.md) oraz [testy odbiorcze](RysunekTechniczny/TESTY_WYDANIA.md). Testy automatyczne bez CAD obejmują m.in. układ, papier, numerację, renderowanie tekstu i zasoby językowe. Przed produkcją konieczna jest kontrola dokumentacji. Nie deklarujemy certyfikacji ani pełnej zgodności normowej.

## License / Licencja

[MIT](LICENSE) for original project materials released under it. Third-party assets retain their own licenses; see [THIRD_PARTY.md](THIRD_PARTY.md).

[MIT](LICENSE) dla własnych materiałów projektu udostępnionych na tych warunkach. Zasoby zewnętrzne zachowują własne licencje; patrz [THIRD_PARTY.md](THIRD_PARTY.md).

## Feedback / Uwagi

Please include your FreeCAD version, operating system, TechDraw Studio version, drawing style, and steps to reproduce the issue. Attach only models and screenshots you are allowed to share. / Podaj wersję FreeCAD, system, wersję dodatku, styl oraz kroki odtworzenia błędu. Załączaj wyłącznie materiały, które wolno Ci udostępnić.

## Related project / Powiązany projekt

[Surface Studio](https://github.com/SQ2KRR/SurfaceStudio) — surface patterns and reliefs for FreeCAD / wzory i reliefy powierzchni.

---

Independent hobby project, not affiliated with FreeCAD. / Niezależny projekt hobbystyczny, nie jest oficjalnym dodatkiem zespołu FreeCAD.