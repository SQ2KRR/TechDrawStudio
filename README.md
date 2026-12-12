# TechDraw Studio

**From a 3D model to a workshop drawing. From a workshop drawing to a piece of engineering history.**

[English](#english) · [Polski](#polski) · [Gallery / Galeria](#gallery--galeria) · [Release status / Stan wydania](#release-status--stan-wydania)

![Technical poster in a copper colour palette](docs/gallery/copper-poster.svg)

*FreeCAD · Precision 02 — Kaliber · 0.9.0 development preview · Offline · PL / EN*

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

Once an authorised installation ZIP is published, close FreeCAD, extract the archive and copy the `RysunekTechniczny` folder into your personal `Mod` directory. Back up any previous copy outside `Mod`. To locate the directory, run in the FreeCAD Python console:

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

Po udostępnieniu zatwierdzonego pakietu ZIP zamknij FreeCAD, rozpakuj archiwum i skopiuj folder `RysunekTechniczny` do katalogu `Mod` użytkownika. Poprzednią wersję zachowaj poza `Mod`. Położenie katalogu można odczytać z konsoli Pythona poleceniem podanym w instrukcji angielskiej powyżej. Uruchom program i wybierz środowisko **Rysunek techniczny**. W menu nagłówka wybierzesz język interfejsu; zmiana wymaga restartu.

## Gallery / Galeria

### Technical poster / Plakat techniczny

![Copper-coloured knob poster with orthographic views](docs/gallery/copper-poster.svg)

*Earlier exported SVG, copper palette / wcześniejsza plansza SVG, paleta miedzi. Development example, not a verified manufacturing drawing / przykład rozwojowy, nie zatwierdzony rysunek wykonawczy.*

### Drawing styles / Style rysunku

Leonardo da Vinci · Edison 1880 · Tesla 1888 · Lviv school 1931 / Szkoła lwowska · GOST PL · Technical poster / Plakat techniczny · Modern ISO / Współczesny ISO · Workshop / Warsztatowy.

## Release status / Stan wydania

**0.9.0 — development preview, not 1.0.** The project’s own code is intended for distribution under the MIT license. The installation package is pending third-party asset review and GUI acceptance. Automated non-CAD tests cover layout, paper, numbering, text rendering and language resources; actual drawing quality must still be reviewed in FreeCAD. Always verify dimensions, threads, tolerances, material and completeness before manufacturing. No certification is claimed.

**0.9.0 — wydanie testowe, nie 1.0.** Kod własny projektu przeznaczono do dystrybucji na licencji MIT. Pakiet instalacyjny czeka na weryfikację zasobów zewnętrznych oraz odbiór w FreeCAD. Testy automatyczne bez CAD obejmują m.in. układ, papier, numerację, renderowanie tekstu i zasoby językowe. Przed produkcją konieczna jest kontrola dokumentacji. Nie deklarujemy certyfikacji ani pełnej zgodności normowej.

## License / Licencja

The project's own documentation and original software are intended to be available under the [MIT License](LICENSE). Third-party fonts and other assets are not relicensed under MIT; their respective terms apply. See [Third-party notices](THIRD_PARTY.md). The software is not yet included in this repository.

Dokumentacja i własny kod projektu są przeznaczone do udostępnienia na [licencji MIT](LICENSE). Zewnętrzne czcionki i pozostałe zasoby zachowują własne warunki licencyjne. Patrz [informacje o zasobach zewnętrznych](THIRD_PARTY.md). Kod programu nie został jeszcze dołączony do repozytorium.

## Feedback / Uwagi

Please include your FreeCAD version, operating system, TechDraw Studio version, drawing style, and steps to reproduce the issue. Attach only models and screenshots you are allowed to share. / Podaj wersję FreeCAD, system, wersję dodatku, styl oraz kroki odtworzenia błędu. Załączaj wyłącznie materiały, które wolno Ci udostępnić.

## Related project / Powiązany projekt

[Surface Studio](https://github.com/SQ2KRR/SurfaceStudio) — surface patterns and reliefs for FreeCAD / wzory i reliefy powierzchni.

---

Independent hobby project, not affiliated with FreeCAD. / Niezależny projekt hobbystyczny, nie jest oficjalnym dodatkiem zespołu FreeCAD.