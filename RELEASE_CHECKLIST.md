# Release checklist / Lista odbiorcza

## Public source preview 0.9.0

- [x] Original project code under MIT; existing MIT adaptation and OFL notices preserved.
- [x] Polish and English README, actual gallery and bug report template.
- [x] Python syntax, localization, numbering, layout and paper tests on the source preview.
- [x] No FCStd models, private archive history or font binaries in the public source preview.
- [ ] Review the provenance and distribution terms of every resource in BRAKUJACE_ZASOBY.json.
- [ ] Restore authorized resources and test a clean installation in FreeCAD.
- [ ] Complete specialist English reports and generated technical notes.
- [ ] Complete GUI checks in RysunekTechniczny/TESTY_WYDANIA.md, including the M3 and RGE knob, drawing orientation and collision checks.
- [ ] Publish a complete installation ZIP as a clearly labelled preview, then a release candidate after acceptance.

Run public source tests from the repository root: `python test_source_preview.py`.

## Polski

Kod źródłowy jest publiczny, jednak nie jest jeszcze pełnym pakietem instalacyjnym. Testy automatyczne nie zastępują odbioru w FreeCAD. Nie ogłaszaj wydania 1.0 przed zamknięciem otwartych punktów. Przed produkcją zawsze zweryfikuj rysunek.
