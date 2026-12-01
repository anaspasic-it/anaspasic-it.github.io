#!/usr/bin/env python3
"""Proverava da svaki unutrašnji link, slika i fajl u napravljenom sajtu (public) zaista postoji.

    hugo --gc --minify && python alati/proveri_linkove.py
"""
import argparse
import collections
import glob
import os
import re
from urllib.parse import unquote, urlparse

ATRIBUT = re.compile(r'''(?:href|src|poster)=(?:"([^"]*)"|'([^']*)'|([^\s>]+))''')
SKUP = re.compile(r'''srcset=(?:"([^"]*)"|'([^']*)'|([^\s>]+))''')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--izlaz", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="koren Hugo projekta (podrazumevano ovaj repo)")
    a = ap.parse_args()
    javno = os.path.join(os.path.expanduser(a.izlaz), "public")
    fali = collections.defaultdict(set)
    spoljni = collections.Counter()
    ukupno = 0
    for fajl in glob.glob(os.path.join(javno, "**", "*.html"), recursive=True):
        tekst = open(fajl, errors="ignore").read()
        adrese = [next(g for g in m.groups() if g is not None) for m in ATRIBUT.finditer(tekst)]
        for m in SKUP.finditer(tekst):
            adrese += [deo.strip().split(" ")[0] for deo in next(g for g in m.groups() if g is not None).split(",")]
        for adresa in adrese:
            adresa = adresa.replace("&amp;", "&")
            if not adresa or adresa.startswith(("#", "mailto:", "tel:", "data:", "javascript:")):
                continue
            deo = urlparse(adresa)
            if deo.scheme in ("http", "https") or adresa.startswith("//"):
                spoljni[deo.netloc] += 1
                continue
            ukupno += 1
            putanja = unquote(deo.path)
            cilj = os.path.join(javno, putanja.lstrip("/")) if putanja.startswith("/") else os.path.join(os.path.dirname(fajl), putanja)
            if not (os.path.isfile(cilj) or os.path.isfile(os.path.join(cilj, "index.html"))):
                fali[adresa].add(os.path.relpath(fajl, javno))
    print(f"unutrašnjih adresa: {ukupno} | ne postoji: {len(fali)}")
    for adresa, gde in sorted(fali.items()):
        print(f"  {adresa}  <- {sorted(gde)[:3]}{' ...' if len(gde) > 3 else ''}")
    print("spoljni sajtovi:", ", ".join(f"{d} ({n})" for d, n in spoljni.most_common(12)))


if __name__ == "__main__":
    main()
