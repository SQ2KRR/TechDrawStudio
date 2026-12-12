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
