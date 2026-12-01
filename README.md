# Sajt Ane Spasić

Sajt je napravljen u [Hugu](https://gohugo.io/), po uzoru na raniji Webnode sajt, i objavljuje se preko GitHub Pages.

## Kako radi

- `content/`: stranice. Svaka stranica je folder sa `index.html` (tekst i raspored) i fotografijama pored njega.
- `layouts/`: šabloni. `_shortcodes/` crta sekcije, slike i galerije.
- `assets/`: stil (`css/site.css`), skripta za meni i uvećani prikaz (`js/site.js`) i logo.
- `data/meni.json`: meni sajta.
- `.github/workflows/hugo.yml`: pri svakom pushu na `main` GitHub napravi sajt i objavi ga.

Originalne fotografije stoje u `content/`, a na sajt idu samo smanjene verzije koje Hugo napravi.

## Lokalno

```
brew install hugo
hugo server
```
