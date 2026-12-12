# Odbiór wydania / Release acceptance — 0.9.0

Status: testy bez CAD zaliczone; odbiór w FreeCAD pozostaje otwarty. / Non-CAD tests passed; FreeCAD acceptance is pending.

## Próby w FreeCAD / FreeCAD checks

Wykonuj na kopiach własnych modeli. / Use copies of your models.

- [ ] Instalacja do Mod, ponowne uruchomienie i aktywacja środowiska; brak wyjątków w raporcie. / Install in Mod, restart and activate the workbench; no exceptions in the report view.
- [ ] Polski i angielski interfejs po restarcie, zapamiętanie opcji, brak uciętych etykiet. / Polish and English UI after restart; persisted settings and no clipped labels.
- [ ] Niezależny język tabliczki ISO/warsztatowej, A4/A3 w obu orientacjach; edytowalne pola. / Independent ISO/workshop title block language, A4/A3 in both orientations; editable fields.
- [ ] Pokrętło: rzuty, przekrój, nacięcie czołowe, gwint M3, opis i poprawny odnośnik RGE. / Knob: views, section, front slot, M3 thread, RGE note and correct leader.
- [ ] Brak kolizji rzutów, wymiarów i tabliczki. Sprawdź również długie nazwy. / No overlapping views, dimensions or title block. Check long names as well.
- [ ] Przejście Leonardo → Edison → Tesla i powrót. / Switch Leonardo → Edison → Tesla and back.
- [ ] Złożony model z gwintami: zachowanie konturów i raport ewentualnego pominięcia cieniowania. / Complex threaded model: preserve outlines and report omitted shading if applicable.
- [ ] Kolejne numery arkuszy po restarcie, ręczne nadanie numeru, anulowanie bez przyrostu. / Sequential drawing numbers across restart, manual numbering, cancellation without increment.
- [ ] SVG/PDF/PNG, ponowne otwarcie FCStd, poprawność wymiarów i opisów. / SVG/PDF/PNG, reopen FCStd, verify dimensions and annotations.
- [ ] Odbiór polskiego osobnego arkusza PN-EN, bez deklaracji certyfikacji. / Review the separate Polish PN-EN sheet; no certification claim.

Zapisz wersję FreeCAD, system, język, model, czas operacji i raport błędów. / Record FreeCAD version, OS, language, model, operation time and error report.

## Testy bez CAD / Non-CAD tests

Uruchom w katalogu dodatku / Run from the add-on directory:

```sh
python -m compileall -q .
python testy/jezyki_0900.py
python testy/numeracja_0815.py
python testy/siatka_0815.py
python testy/uklad_0814.py
python testy/papier_0812.py
python testy/plansze_0816.py
```

Opcjonalny test metadanych konkretnego pokrętła: `python testy/model_zapis_0900.py ścieżka.FCStd`. Plik modelu nie jest częścią pakietu. / Optional saved metadata check for the reference knob: `python testy/model_zapis_0900.py path.FCStd`. The model is not distributed.

Przed kompletnym publicznym wydaniem instalacyjnym: zweryfikować licencje zasobów, uzupełnić tłumaczenia raportów i przejść powyższe próby. / Before a complete public installation release: review resource licences, complete report translations and pass these checks.

Publiczny podgląd źródeł nie zawiera wszystkich zasobów; w nim wykonywane są testy `jezyki_0900`, `numeracja_0815`, `uklad_0814` i `papier_0812`. / The public source preview omits some resources; run those four tests on it.
