#!/usr/bin/env python3
"""Otvara svaku stranicu u starom sajtu (kopija) i u novom (Hugo public) i poredi visinu
stranice i slike. Snima i slike ekrana za stranice koje se navedu.

    KOPIJA_SAJTA=/putanja/do/kopije python alati/uporedi_izgled.py [--sirina 1440] [--snimi DIR] [strana ...]

Traži paket playwright i instaliran Chrome. Novi sajt mora prethodno da se napravi (hugo).
"""
import argparse
import asyncio
import json
import mimetypes
import os
import sys
import urllib.parse

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konvertuj import KOPIJA, PROJEKAT, potrebna_kopija, sve_strane  # noqa: E402

NOVI = "http://novi.test"
MERE = """async () => {
  document.querySelectorAll('section.cb').forEach(e => e.style.display = 'none');
  for (let y = 0; y < document.body.scrollHeight; y += 700) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); }
  window.scrollTo(0, 0);
  await new Promise(r => setTimeout(r, 500));
  const slike = [...document.images];
  const glavno = document.querySelector('main');
  return { visina: document.body.scrollHeight, sirina: document.documentElement.scrollWidth,
    slika: slike.length, ucitano: slike.filter(i => i.naturalWidth > 0).length,
    pokvareno: slike.filter(i => i.complete && i.naturalWidth === 0).map(i => (i.currentSrc || i.src).slice(-60)),
    okvira: document.querySelectorAll('main iframe').length, tekst: glavno ? glavno.innerText.replace(/\\s+/g, ' ').length : 0 };
}"""


async def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--izlaz", default=PROJEKAT, help="koren Hugo projekta (podrazumevano ovaj repo)")
    ap.add_argument("--sirina", type=int, default=1440)
    ap.add_argument("--snimi", help="folder za slike ekrana")
    ap.add_argument("--json", help="fajl za sve mere")
    ap.add_argument("strane", nargs="*")
    a = ap.parse_args()
    potrebna_kopija()
    javno = os.path.join(os.path.expanduser(a.izlaz), "public")
    strane = [s.strip("/") for s in a.strane] if a.strane else sve_strane()
    telefon = a.sirina <= 600

    async def posluzi(ruta):
        p = os.path.join(javno, urllib.parse.unquote(urllib.parse.urlparse(ruta.request.url).path).lstrip("/"))
        if os.path.isdir(p):
            p = os.path.join(p, "index.html")
        if os.path.isfile(p):
            vrsta = "audio/mp4" if p.endswith(".m4a") else (mimetypes.guess_type(p)[0] or "application/octet-stream")
            return await ruta.fulfill(path=p, content_type=vrsta)
        await ruta.fulfill(status=404, body="404")

    sve = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)
        kon = await b.new_context(viewport={"width": a.sirina, "height": 844 if telefon else 900},
                                  device_scale_factor=2 if telefon and a.snimi else 1, is_mobile=telefon, has_touch=telefon)
        await kon.route(NOVI + "/**", posluzi)
        strana = await kon.new_page()
        greske = []
        strana.on("pageerror", lambda e: greske.append(str(e)[:100]))
        for rel in strane:
            ime = rel.replace("/", "_") or "home"
            red = {}
            for koji, adresa in (("stari", "file://" + urllib.parse.quote(os.path.join(KOPIJA, rel, "index.html"))),
                                 ("novi", NOVI + "/" + urllib.parse.quote(rel) + ("/" if rel else ""))):
                greske.clear()
                await strana.goto(adresa, wait_until="load")
                await strana.wait_for_timeout(500 if koji == "novi" else 900)
                red[koji] = await strana.evaluate(MERE)
                red[koji]["js"] = list(greske)
                if a.snimi:
                    os.makedirs(a.snimi, exist_ok=True)
                    await strana.screenshot(path=os.path.join(a.snimi, f"{ime}_{a.sirina}_{koji}.jpg"), full_page=True, type="jpeg", quality=55)
            sve[rel] = red
        await b.close()
    if a.json:
        json.dump(sve, open(a.json, "w"), ensure_ascii=False, indent=1)
    lose = 0
    for rel, r in sve.items():
        s, n = r["stari"], r["novi"]
        odnos = n["visina"] / max(1, s["visina"])
        zamerke = []
        if n["pokvareno"]:
            zamerke.append(f"pokvarene slike: {n['pokvareno'][:3]}")
        if n["sirina"] > a.sirina + 2:
            zamerke.append(f"šira od ekrana ({n['sirina']})")
        if n["js"]:
            zamerke.append(f"JS greška: {n['js'][:2]}")
        if not 0.85 <= odnos <= 1.18:
            zamerke.append(f"visina {s['visina']} -> {n['visina']} ({odnos:.2f}x)")
        if n["okvira"] != s["okvira"]:
            zamerke.append(f"okvira {s['okvira']} -> {n['okvira']}")
        if abs(n["tekst"] - s["tekst"]) > max(60, 0.1 * s["tekst"]):
            zamerke.append(f"dužina teksta {s['tekst']} -> {n['tekst']}")
        if zamerke:
            lose += 1
            print(f"{rel or '(početna)'}: " + "; ".join(zamerke))
    print(f"\nstranica: {len(sve)} | bez zamerki: {len(sve) - lose} | sa zamerkama: {lose}")


if __name__ == "__main__":
    asyncio.run(main())
