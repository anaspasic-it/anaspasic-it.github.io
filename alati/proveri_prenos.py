#!/usr/bin/env python3
"""Poredi kopiju starog sajta sa konvertovanim Hugo sadržajem, stranicu po stranicu.

Za svaku stranicu broji reči teksta, slike, video/audio, okvire (iframe), dugmad i linkove
u originalu i u konvertovanom fajlu, i ispisuje stranice na kojima se brojevi razlikuju.

    KOPIJA_SAJTA=/putanja/do/kopije python alati/proveri_prenos.py
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konvertuj import KOPIJA, PROJEKAT, potrebna_kopija, sve_strane  # noqa: E402

RECI = re.compile(r"[^\W_]+", re.UNICODE)


def reci(tekst):
    return [r.lower() for r in RECI.findall(tekst)]


def original(rel):
    supa = BeautifulSoup(open(os.path.join(KOPIJA, rel, "index.html"), errors="ignore").read(), "lxml")
    glavno = supa.find("main")
    liste = len(glavno.select(".blog"))
    for el in glavno.select("script, style, .s-bdf, form, article.item, .pager-container, .b-img-t ~ script"):
        el.decompose()
    galerije = 0
    for g in glavno.select(".gal-app"):
        try:
            galerije += len(json.loads(g["data-content"]).get("items", []))
        except (KeyError, ValueError):
            pass
        g.decompose()
    brojevi = {
        "slike": len(glavno.select(".b-img img, .b-img embed")) + galerije,
        "liste": liste,
        "pozadine": len(glavno.select(".s-bg-l img")),
        "okviri": len(glavno.select("iframe")),
        "video": len(glavno.select("video")),
        "audio": len(glavno.select("audio")),
        "dugmad": len(glavno.select(".b-btn a")),
        "linkovi": len([a for a in glavno.select(".b-text a") if a.get("href")]),
    }
    return reci(glavno.get_text(" ")), brojevi


def konvertovano(izlaz, rel):
    folder = os.path.join(izlaz, "content", rel)
    fajl = next((os.path.join(folder, n) for n in ("index.html", "_index.html") if os.path.exists(os.path.join(folder, n))), None)
    if fajl is None:
        return None, None
    sirovo = open(fajl).read()
    meta, _, telo = sirovo.partition("\n\n")
    meta = json.loads(meta) if meta.lstrip().startswith("{") else {}
    if meta.get("rucno"):
        return "rucno", None
    u_galerijama = 0
    for m in re.finditer(r'\{\{< galerija prefiks="([^"]+)"', telo):
        u_galerijama += len(glob.glob(os.path.join(glob.escape(folder), m.group(1) + "*")))
    brojevi = {
        "slike": len(re.findall(r"\{\{< slika ", telo)) + len(re.findall(r'\{\{< kartica [^>]*src="', telo)) + u_galerijama,
        "liste": len(re.findall(r"\{\{< vesti-izbor ", telo)) + (1 if meta.get("lista") else 0),
        "pozadine": len(re.findall(r'pozadina="', telo)) + (1 if meta.get("zag_pozadina") else 0),
        "okviri": len(re.findall(r"<iframe", telo)),
        "video": len(re.findall(r"<video", telo)) + len(re.findall(r'video="', telo)),
        "audio": len(re.findall(r"<audio", telo)),
        "dugmad": len(re.findall(r'<p class="dugme', telo)),
    }
    opisi = " ".join(re.findall(r'opis="((?:[^"\\]|\\.)*)"', telo))
    bez_kodova = re.sub(r"\{\{<[^>]*>\}\}", " ", telo)
    supa = BeautifulSoup(bez_kodova, "lxml")
    brojevi["linkovi"] = len([a for a in supa.select(".tekst a") if a.get("href")])
    tekst = supa.get_text(" ") + " " + opisi
    if meta.get("type") == "vest":
        tekst = meta.get("title", "") + " " + ".".join(reversed(meta.get("date", "").split("-"))) + " " + tekst
    return reci(tekst), brojevi


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--izlaz", default=PROJEKAT, help="koren Hugo projekta (podrazumevano ovaj repo)")
    ap.add_argument("--sve", action="store_true", help="ispiši i stranice bez razlika")
    a = ap.parse_args()
    potrebna_kopija()
    izlaz = os.path.expanduser(a.izlaz)
    dobre = lose = nema = 0
    for rel in sve_strane():
        o_reci, o_br = original(rel)
        k_reci, k_br = konvertovano(izlaz, rel)
        ime = rel or "(početna)"
        if k_reci is None:
            nema += 1
            print(f"NEMA   {ime}")
            continue
        if k_reci == "rucno":
            print(f"ručno  {ime}  (uređuje se u Hugo projektu, ne poredi se)")
            continue
        fali = collections.Counter(o_reci) - collections.Counter(k_reci)
        visak = collections.Counter(k_reci) - collections.Counter(o_reci)
        razlike = [f"{k}: {o_br[k]}->{k_br[k]}" for k in o_br if o_br[k] != k_br[k]]
        if fali:
            razlike.append(f"fali reči {sum(fali.values())}: {' '.join(list(fali)[:12])}")
        if sum(visak.values()) > 0:
            razlike.append(f"višak reči {sum(visak.values())}: {' '.join(list(visak)[:8])}")
        if razlike:
            lose += 1
            print(f"RAZLIKA {ime[:60]}\n        " + "\n        ".join(razlike))
        else:
            dobre += 1
            if a.sve:
                print(f"ok     {ime}  ({len(o_reci)} reči, {o_br})")
    print(f"\nisto: {dobre} | sa razlikama: {lose} | nije preneto: {nema}")


if __name__ == "__main__":
    main()
