# Download / Pobieranie

## TechDraw Studio 1.0.0

The full package is the author-approved build 1.0.3 relabelled for the first public release. The repository stores it as 12 small binary parts because a single large upload exceeded the connector limit. The parts are not separate installers.

Pełna paczka 1.0.0 jest zapisana w 12 małych częściach. Nie należy rozpakowywać ich osobno.

1. If a ZIP asset is present in [GitHub Releases](https://github.com/SQ2KRR/TechDrawStudio/releases), download it directly. / Jeśli jest ZIP w Releases, pobierz go bezpośrednio.
2. If GitHub Pages is enabled, its Download button assembles and verifies the archive in the browser. / Strona po włączeniu Pages pozwala złożyć i sprawdzić archiwum w przeglądarce.
3. Alternatively, download the repository ZIP from GitHub (Code → Download ZIP), unpack it and run `python build_release.py` in its root. This uses only the Python standard library, works offline and verifies each part and the final ZIP. / Alternatywnie pobierz ZIP repozytorium, rozpakuj i uruchom `python build_release.py`.

The output is `TechDrawStudio_1.0.0_MOD.zip`. SHA-256: `a48d0d9a427e6208d8f646d076fffe767dbcc084a1d5c6aac34a20af9d3ac1dc`.

[Installation / Instalacja](INSTALL.md).
