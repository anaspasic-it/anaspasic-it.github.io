# Sajt Ane Spasić

Hugo sajt sopranistkinje Ane Spasić, objavljen na GitHub Pages. To je **nov sajt po uzoru** na njen stari Webnode sajt: izgled i sadržaj prate stari, a njegove greške se ispravljaju odmah (mrtvi linkovi, mejl kao običan tekst, preveliki fajlovi).

Raspored foldera i način izmene sadržaja: `README.md`.

## Pravila

- **Jezik.** Sadržaj sajta je na italijanskom. Kod, komentari, imena klasa i commit poruke su na srpskom, latinicom.
- **Adrese stranica ostaju iste.** `url` u zaglavlju stranice jednak je adresi na starom sajtu, jer na te adrese vode Google i deljeni linkovi.
- **Stranica je HTML sa JSON zaglavljem.** Raspored se slaže shortcode-ovima iz `layouts/_shortcodes/`; svaki u prvom redu opisuje svoje parametre.
- **Vest** je folder u `content/l/` sa `"type": "vest"` i datumom. Na stranu News ulazi sa `"u_listi": true`, poređana po datumu, sa sličicom `slika` i kratkim tekstom `izvod`.
- **Slike idu kroz Hugo.** Original stoji u folderu stranice, a na sajt izlazi samo smanjena WebP verzija. Fotografije su JPG (PNG samo za logo sa providnom pozadinom), zvuk je AAC (`.m4a`).
- **Linkovi.** Unutar sajta počinju sa `/` i otvaraju se u istom tabu. Ka drugim sajtovima imaju `target="_blank" rel="noopener"`.
- **Repo je javan.** U njega ide samo ono što sme da bude javno.
- **Kontakt adresa** je `anaspasic@yahoo.com`.

## Provera pre pusha

1. `hugo --gc --minify` prolazi bez `ERROR` i `WARN`.
2. `python alati/proveri_linkove.py` ispisuje `ne postoji: 0`.
3. Svaka izmenjena stranica je pogledana u browseru na širini 1440 i 390.

Push na `main` pokreće objavu (`.github/workflows/hugo.yml`). Posao je gotov kad taj run prođe i izmena se vidi na živom sajtu.

## Alati

`alati/README.md`: čitaj pre pokretanja bilo čega iz `alati/` i kad treba ponovo preneti stranicu sa starog sajta.
