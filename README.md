# Sajt Ane Spasić

Sajt je napravljen u [Hugu](https://gohugo.io/), po uzoru na raniji Webnode sajt, i objavljuje se preko GitHub Pages.

## Kako radi

- `content/`: stranice. Svaka stranica je folder sa `index.html` (tekst i raspored) i fotografijama pored njega. Vesti su u `content/l/`.
- `layouts/`: šabloni. `_shortcodes/` crta sekcije, slike i galerije.
- `assets/`: stil (`css/site.css`), skripta za meni i uvećani prikaz (`js/site.js`) i logo.
- `data/meni.json`: meni sajta.
- `.github/workflows/hugo.yml`: pri svakom pushu na `main` GitHub napravi sajt i objavi ga.
- `alati/`: skripte za proveru sajta i za prenos sa starog sajta (`alati/README.md`).
- `AGENTS.md`: pravila za rad na sajtu (čita ih i Claude, preko `CLAUDE.md`).

Originalne fotografije stoje u `content/`, a na sajt idu samo smanjene verzije koje Hugo napravi.

## Kako se menja sadržaj

- **Tekst stranice:** izmeni `index.html` u folderu te stranice.
- **Nova vest:** nov folder u `content/l/` po uzoru na postojeće (zaglavlje sa `"type": "vest"`, datumom, `slika` i `izvod`). Na strani News se sama pojavi na vrhu, po datumu.
- **Nova fotografija u galeriji:** dodaj sliku u folder stranice sa imenom koje počinje prefiksom te galerije (npr. `g1-13-ime.jpg`). Redosled je po imenu fajla.
- **Kontakt:** `content/contatto/index.html` se uređuje ručno.
- **Meni:** `data/meni.json`.

Posle izmene dovoljan je push na `main`; sajt se sam napravi i objavi za dva-tri minuta.

## Lokalno

```
brew install hugo
hugo server
```
