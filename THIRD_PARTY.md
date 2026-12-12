# TechDraw Studio 1.0.0 · Licencje / Licenses

Autorskie moduły i szablony projektu TechDraw Studio są udostępniane na licencji MIT. Pełny tekst znajduje się w pliku LICENSE. Zawiadomienia dotyczące inspiracji i adaptacji znajdują się w LICENCJE_INSPIRACJI.md.

Original project code and templates are distributed under MIT. Preserve the copyright and license notices in LICENSE and LICENCJE_INSPIRACJI.md. The following third-party fonts have their own copyright and SIL Open Font License 1.1 notices.

## Czcionki zewnętrzne / Third-party fonts

- IBM Plex Sans i IBM Plex Mono — `czcionki/OFL-IBM-Plex.txt`
- Fondamento — `fonty_historyczne/fondamento-OFL.txt`
- Herr Von Muellerhoff — `fonty_historyczne/herrvonmuellerhoff-OFL.txt`
- Noto Sans Math — `fonty_historyczne/notosansmath-OFL.txt`
- Old Standard — `fonty_historyczne/oldstandardtt-OFL.txt`
- Pinyon Script — `fonty_historyczne/pinyonscript-OFL.txt`

## Zasoby projektu / Project assets

Pisma z prefiksem STUDIO i atlasy znaków pochodzą z prac projektu STUDIO. Informacje o geometrii pisma kreślarskiego zawiera `fonty_historyczne/STUDIO-Kreslarskie-POCHODZENIE.txt`. Własne zasoby STUDIO w tym wydaniu są objęte licencją MIT. Materiały innych twórców zachowują własne warunki.

Tła i przetarcia wytwarza skrypt `testy/papiery_091.py`. Miniatury powstały z modelu kołnierza generowanego w `testy/miniatury_091.py`. Skrypty są dostępne w wydaniu źródłowym. FreeCAD i jego biblioteki stanowią oddzielną instalację.

The STUDIO lettering, glyph atlases and generated backgrounds and previews are project assets under MIT. FreeCAD is installed separately.

## MIT

MIT License

Copyright (c) 2026 SQ2KRR (TechDraw Studio)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## Software adaptations / Adaptacje

# Pochodzenie rozwiązań — integracja 0.8.3

- **free-drawing**, Tobias Koehler: https://github.com/TobiasKoehlerETH/free-drawing — `fd_drawing/builder.py`, funkcje `choose_layout`, `_proj_score`. Adaptacja idei hierarchicznego wyboru kierunków i oceny ekspozycji powierzchni. Zachowano własną geometrię, plan wymiarowania, oznaczenia i preferencję trzech rzutów. Nie przeniesiono aplikacji ani całej biblioteki.
- **X1 Feature Recognition Macro**, Mathias Clarke (Clarke-Projects): https://github.com/Clarke-Projects/X1-Feature-Recognition-Macro-for-FreeCAD — inspiracja rejestrem obserwacji, decyzji i przyczyn odrzucenia. Własna implementacja rejestru używa natywnych dowodów BREP/HLR. Nie przejęto punktacji ani tolerancji dopasowania siatek.
- **TechDraw-MCP-Agent**, XDP-Opt: https://github.com/XDP-Opt/TechDraw-MCP-Agent — inspiracja kontrolą wyniku i poprawkami ograniczonymi warunkami. Istniejąca własna pętla korekty TechDraw Studio pozostaje aktywna. Nie włączono agenta, MCP, modeli językowych ani zależności sieciowych.

Źródła udostępnione na licencji MIT (pliki LICENSE w repozytoriach). Poniższe zawiadomienia i warunki zachowano dla adaptacji. Nie zmieniają one licencji pozostałego kodu ani czcionek TechDraw Studio.

MIT License

Copyright (c) 2026 Tobias Koehler
Copyright (c) 2026 Clarke-Projects
Copyright (c) 2026 XDP-Opt

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Integracja 0.8.4
Własna implementacja pokrycia wymagań na podstawie istniejących kandydatów, diagnostyki obrysów, weryfikacji kopii i jawnej uproszczonej reprezentacji; inspiracje free-drawing oraz X1 pozostają wskazane powyżej. Nie dołączono obcych silników ani dodatkowych zależności wykonawczych.


The release ZIP preserves the bundled license notices. Promotional website artwork is an illustration, not FreeCAD output.
