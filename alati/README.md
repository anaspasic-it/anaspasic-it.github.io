# Alati

Skripte u Pythonu. Paketi su u `requirements.txt`; `uporedi_izgled.py` traži i instaliran Chrome.

```
python -m venv .venv && .venv/bin/pip install -r alati/requirements.txt
```

## Stalna provera

- **`proveri_linkove.py`**: posle `hugo --gc --minify` proverava da svaki unutrašnji link, slika i fajl u `public/` postoji. Dobar ishod je `ne postoji: 0`.

## Prenos sa starog sajta

Ova tri alata čitaju kopiju starog Webnode sajta. Kopija nije u repou (oko 700 MB), pa joj se putanja zadaje promenljivom `KOPIJA_SAJTA`.

- **`konvertuj.py`**: pravi Hugo sadržaj iz kopije. Njime je sajt prvi put prenet. Postojeće stranice preskače; `--prepisi` ih pravi iznova i briše ručne izmene na njima. Stranicu koja u zaglavlju ima `"rucno": true` ne dira nikad.
- **`proveri_prenos.py`**: za svaku stranicu poredi tekst, slike, video i linkove između kopije i Hugo sadržaja i ispisuje razlike.
- **`uporedi_izgled.py`**: otvara svaku stranicu u starom i novom sajtu i poredi visinu, slike i tekst; sa `--snimi DIR` čuva slike ekrana oba sajta.

Ispravke grešaka starog sajta koje važe za sve stranice (mrtvi linkovi, formati fajlova) upisane su u `konvertuj.py`, u tabeli `POPRAVKE_LINKOVA` i u klasi `Paket`.
