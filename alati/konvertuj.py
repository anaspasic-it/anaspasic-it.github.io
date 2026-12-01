#!/usr/bin/env python3
"""Pretvara kopiju starog Webnode sajta u sadržaj za Hugo. Alat za jednokratan prenos.

    KOPIJA_SAJTA=/putanja/do/kopije python alati/konvertuj.py [--prepisi] [strana ...]

Kopija sajta nije u ovom repou; putanja do nje se zadaje promenljivom KOPIJA_SAJTA.
Bez navedenih strana obrađuje sve. Strana je putanja u kopiji, npr. "arte-torna-arte",
"l/guerra-e-guerra-sia", "news-" ili "" za početnu.

Postojeće stranice se ne diraju bez --prepisi, jer se sadržaj posle prenosa uređuje ručno.
Stranicu sa "rucno": true u zaglavlju alat ne dira ni tada.

Traži pakete iz alati/requirements.txt. Za zvuk koristi afconvert (macOS) i ffprobe.
"""
import argparse
import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import unicodedata
from urllib.parse import unquote

from bs4 import BeautifulSoup, Comment, NavigableString
from PIL import Image

OVDE = os.path.dirname(os.path.abspath(__file__))
PROJEKAT = os.path.dirname(OVDE)
KOPIJA = os.path.abspath(os.path.expanduser(os.environ.get("KOPIJA_SAJTA", "")))
OZNAKA = ".09c7907190"  # sufiks koji je crawler dodao imenima fajlova
STRANICENJE = re.compile(r"^news-/p-[a-z0-9]+/(\d+)$")

DOZVOLJENI = {
    "h1", "h2", "h3", "h4", "h5", "p", "strong", "b", "em", "i", "u", "a", "ul", "ol",
    "li", "br", "blockquote", "span", "sup", "sub", "div", "s",
}
PRELIVI = {"overlay-black": "rgba(0,0,0,.6)", "overlay-black-light": "rgba(0,0,0,.3)",
           "overlay-slate": "rgba(38,42,45,.5)"}
IZGLED_LISTE = {"blog-basic": "redovi", "blog-tiles-large": "plocice", "blog-tiles-text": "mreza"}
STIL_TEKSTA = re.compile(r"^(font-size|color|font-weight|font-style|text-decoration(?:-line)?)$")
MEJL = "anaspasic@yahoo.com"
# Pravimo nov sajt, ne kopiju: očigledne greške starog sajta se ovde ispravljaju.
POPRAVKE_LINKOVA = {
    # Webnode-ov probni link koji je ostao na kontakt strani
    "http://www.facebook.com/pages/example-account/197494372329": "https://www.facebook.com/Ana.Spasic.29",
    # slovna greška u linku na starom sajtu
    "/serre-torriggiani/": "/serre-torrigiani/",
}
# Ručne ispravke teksta po stranici: (staro, novo). Ako se staro ne nađe, konverter upozori.
POPRAVKE_TEKSTA = {}
SVOJI_DOMENI = re.compile(r"^https?://(?:www\.)?(?:anaspasic\.it|anaspasic\.cms\.webnode\.it)(/[^?#]*)?(?:[?#].*)?$")
ADRESA_U_TEKSTU = re.compile(r"(https?://[^\s<>]+|\bwww\.[^\s<>]+\.[a-z]{2,}[^\s<>]*|[\w.+-]+@[\w-]+(?:\.[\w-]+)+)")
upozorenja = []
napomene = []
preskoceno = []


def upozori(strana, poruka):
    upozorenja.append(f"{strana or '(početna)'}: {poruka}")


def cisto_ime(putanja):
    osnova = os.path.basename(putanja).replace(OZNAKA, "")
    ime, ekst = os.path.splitext(osnova)
    ime = unicodedata.normalize("NFKD", ime).encode("ascii", "ignore").decode()
    ime = re.sub(r"[^A-Za-z0-9]+", "-", ime).strip("-").lower() or "fajl"
    return ime[:50].strip("-"), ekst.lower()


def potrebna_kopija():
    """Prekida rad ako kopija starog sajta nije zadata ili ne postoji."""
    if not os.environ.get("KOPIJA_SAJTA") or not os.path.isfile(os.path.join(KOPIJA, "index.html")):
        raise SystemExit("Zadaj putanju do kopije starog sajta: KOPIJA_SAJTA=/putanja/do/kopije (folder sa index.html).")


def spoljni(adresa):
    """Samo linkovi ka drugim sajtovima se otvaraju u novom tabu."""
    return adresa.startswith(("http:", "https:", "//"))


def sc(vrednost):
    """Vrednost parametra shortcode-a."""
    return '"' + str(vrednost).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


class Paket:
    """Folder jedne stranice u Hugu, sa fajlovima koji joj pripadaju."""

    def __init__(self, folder):
        self.folder = folder
        self.mapa = {}
        self.imena = set()
        self.otisci = {}
        os.makedirs(folder, exist_ok=True)

    def dodaj(self, izvor, prefiks=""):
        izvor = os.path.normpath(izvor)
        kljuc = (izvor, prefiks)
        if kljuc in self.mapa:
            return self.mapa[kljuc]
        if not os.path.isfile(izvor):
            raise FileNotFoundError(izvor)
        # Isti fajl se na starom sajtu često nalazi na dve adrese; u paket ide samo jednom.
        otisak = (prefiks, hashlib.sha1(open(izvor, "rb").read()).hexdigest())
        if otisak in self.otisci:
            self.mapa[kljuc] = self.otisci[otisak]
            return self.otisci[otisak]
        ime, ekst = cisto_ime(izvor)
        slika = self.png_bez_providnosti(izvor) if ekst == ".png" else None
        if slika is not None:
            ekst = ".jpg"
        zvuk = ekst == ".mp3" and shutil.which("afconvert") is not None
        if zvuk:
            ekst = ".m4a"
        naziv = f"{prefiks}{ime}{ekst}"
        n = 2
        while naziv in self.imena:
            naziv = f"{prefiks}{ime}-{n}{ekst}"
            n += 1
        self.imena.add(naziv)
        self.mapa[kljuc] = naziv
        self.otisci[otisak] = naziv
        cilj = os.path.join(self.folder, naziv)
        if slika is not None:
            slika.save(cilj, "JPEG", quality=90, optimize=True)
        elif zvuk and self.u_aac(izvor, cilj):
            pass
        elif zvuk:  # konverzija nije uspela: ostaje originalni mp3
            self.imena.discard(naziv)
            naziv = naziv[:-4] + ".mp3"
            self.imena.add(naziv)
            self.mapa[kljuc] = naziv
            self.otisci[otisak] = naziv
            shutil.copy2(izvor, os.path.join(self.folder, naziv))
        else:
            shutil.copy2(izvor, cilj)
        return naziv

    @staticmethod
    def u_aac(izvor, cilj):
        """MP3 u AAC (.m4a), koji na manjoj veličini zvuči isto i radi u svim browserima.
        Kratki snimci (muzika) dobijaju 128 kbps, dugi (emisije) 96 kbps."""
        try:
            trajanje = float(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", izvor],
                capture_output=True, text=True, check=True).stdout.strip())
        except Exception:
            trajanje = 0
        protok = "96000" if trajanje > 300 else "128000"
        ishod = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", protok, "-q", "127", izvor, cilj],
                               capture_output=True)
        return ishod.returncode == 0 and os.path.getsize(cilj) > 0

    @staticmethod
    def png_bez_providnosti(izvor):
        """PNG fotografije i snimci ekrana su nekoliko puta veći nego što treba, pa idu u JPG.
        Logoi sa stvarno providnom pozadinom ostaju PNG (vraća None)."""
        try:
            slika = Image.open(izvor)
            slika.load()
        except Exception:
            return None
        if slika.mode in ("RGBA", "LA", "P") or "transparency" in slika.info:
            rgba = slika.convert("RGBA")
            histogram = rgba.getchannel("A").histogram()
            if sum(histogram[:250]) / sum(histogram) > 0.005:
                return None
            podloga = Image.new("RGB", rgba.size, (255, 255, 255))
            podloga.paste(rgba, mask=rgba.getchannel("A"))
            return podloga
        return slika.convert("RGB")


class Strana:
    def __init__(self, rel, izlaz, ima_decu):
        self.rel = rel
        self.izvor_dir = os.path.join(KOPIJA, rel)
        self.supa = BeautifulSoup(open(os.path.join(self.izvor_dir, "index.html"), errors="ignore").read(), "lxml")
        self.grana = ima_decu or rel in ("", "news-")
        self.paket = Paket(os.path.join(izlaz, "content", rel))
        self.galerija_br = 0
        self.opisi = {}
        self.meta = {}

    # --- putanje -----------------------------------------------------------
    def apsolutno(self, href, osnova=None):
        cist = unquote(href.split("#")[0].split("?")[0])
        return os.path.normpath(os.path.join(osnova or self.izvor_dir, cist))

    def fajl(self, href, prefiks="", osnova=None):
        try:
            return self.paket.dodaj(self.apsolutno(href, osnova), prefiks)
        except FileNotFoundError:
            upozori(self.rel, f"nema fajla {href[-70:]}")
            return None

    def link(self, href, osnova=None):
        href = (href or "").strip()
        href = POPRAVKE_LINKOVA.get(href, href)
        svoj = SVOJI_DOMENI.match(href)
        if svoj:  # link na stari domen ili Webnode-ov editor postaje link unutar sajta
            putanja = svoj.group(1) or "/"
            return POPRAVKE_LINKOVA.get(putanja, putanja)
        if not href or href.startswith(("#", "http:", "https:", "mailto:", "tel:", "//")):
            return href
        sidro = "#" + href.split("#", 1)[1] if "#" in href else ""
        cilj = os.path.relpath(self.apsolutno(href, osnova), KOPIJA)
        if cilj.startswith(".."):
            upozori(self.rel, f"link van sajta {href[:60]}")
            return href
        if cilj.split(os.sep)[0].startswith("_"):
            naziv = self.fajl(href, osnova=osnova)
            return naziv or href
        if cilj.endswith("index.html"):
            cilj = os.path.dirname(cilj)
        elif cilj.endswith(".html"):
            cilj = cilj[:-5]
        cilj = "" if cilj == "." else cilj
        m = STRANICENJE.match(cilj)
        if m:
            return f"/news-/page/{int(m.group(1)) + 1}/{sidro}"
        putanja = "/" + cilj + "/" if cilj else "/"
        return POPRAVKE_LINKOVA.get(putanja, putanja) + sidro

    # --- tekst -------------------------------------------------------------
    @staticmethod
    def klase(lista):
        izlaz = []
        for k in lista or []:
            if k.startswith("wnd-align-"):
                izlaz.append("t" + k[10])
            elif re.fullmatch(r"wnd-font-size-\d+", k):
                izlaz.append("fs-" + k[14:])
            elif re.fullmatch(r"wsw-\d+", k):
                izlaz.append("boja-" + k[4:])
            elif re.fullmatch(r"wnd-offset-\d+", k):
                izlaz.append("uvuci-" + k[11:])
        return izlaz

    @staticmethod
    def povezi(tekst):
        """Običan tekst u HTML; mejl i veb adrese postaju linkovi."""
        delovi = []
        for i, deo in enumerate(ADRESA_U_TEKSTU.split(tekst)):
            cist = html.escape(deo, quote=False).replace("{{", "&#123;&#123;")
            if i % 2 == 0:
                delovi.append(cist)
                continue
            rep = ""
            while deo and deo[-1] in ".,;:)!?»\"'":
                rep, deo = deo[-1] + rep, deo[:-1]
            cist = html.escape(deo, quote=False)
            if deo.startswith("http"):
                cilj, dodatak = deo, ' target="_blank" rel="noopener"'
            elif deo.startswith("www."):
                cilj, dodatak = "https://" + deo, ' target="_blank" rel="noopener"'
            else:
                cilj, dodatak = "mailto:" + deo, ""
            delovi.append(f'<a href="{html.escape(cilj)}"{dodatak}>{cist}</a>{html.escape(rep, quote=False)}')
        return "".join(delovi)

    @staticmethod
    def stil_teksta(stil):
        """Od inline stila ostaju samo veličina, boja i debljina slova."""
        delovi = []
        for deo in (stil or "").split(";"):
            if ":" not in deo:
                continue
            ime, vrednost = (x.strip() for x in deo.split(":", 1))
            if STIL_TEKSTA.match(ime) and vrednost not in ("inherit", "initial", "") and "var(" not in vrednost:
                delovi.append(f"{ime}:{vrednost}")
        return ";".join(delovi)

    def tekst(self, el, osnova=None, u_linku=False, bez_veza=False):
        """HTML teksta. `u_linku`: adrese u tekstu ne postaju linkovi. `bez_veza`: i postojeći
        linkovi se izostavljaju (kad je ceo blok već link, npr. kartica)."""
        delovi = []
        for d in el.children:
            if isinstance(d, Comment):
                continue
            if isinstance(d, NavigableString):
                if u_linku:
                    delovi.append(html.escape(str(d), quote=False).replace("{{", "&#123;&#123;"))
                else:
                    delovi.append(self.povezi(str(d)))
                continue
            ime = "span" if d.name == "font" else d.name
            if ime not in DOZVOLJENI or (ime == "a" and bez_veza):
                delovi.append(self.tekst(d, osnova, u_linku, bez_veza))
                continue
            if ime == "div" and "position" in (d.get("style") or ""):
                continue
            if ime == "br":
                delovi.append("<br>")
                continue
            atributi = ""
            kl = self.klase(d.get("class"))
            if kl:
                atributi += f' class="{" ".join(kl)}"'
            stil = self.stil_teksta(d.get("style"))
            if stil:
                atributi += f' style="{html.escape(stil)}"'
            if ime == "a":
                cilj = self.link(d.get("href", ""), osnova)
                atributi += f' href="{html.escape(cilj)}"'
                if spoljni(cilj):
                    atributi += ' target="_blank" rel="noopener"'
            unutra = self.tekst(d, osnova, u_linku or ime == "a", bez_veza)
            if ime == "span" and not kl and not stil:
                delovi.append(unutra)
            else:
                delovi.append(f"<{ime}{atributi}>{unutra}</{ime}>")
        return "".join(delovi)

    # --- blokovi -----------------------------------------------------------
    def blokovi(self, el, izlaz):
        for d in el.find_all(recursive=False):
            k = set(d.get("class") or [])
            if "cw" in k:
                self.kolone(d, izlaz)
            elif "mt" in k and ("mt-image" in k or "mt-image-top" in k):
                self.kartice(d, izlaz)
            elif "blog" in k and d.select_one("article.item"):
                self.lista_vesti(d, izlaz)
            elif "b-text" in k:
                if "Ordina i nostri servizi" in d.get_text(" ", strip=True)[:60]:
                    napomene.append(f"{self.rel}: Webnode-ov probni tekst uz formu izostavljen")
                    continue
                unutra = self.tekst(d.select_one(".b-text-c") or d).strip()
                if unutra:
                    izlaz.append(f'<div class="tekst">{unutra}</div>')
            elif "gal-app" in k or "b-gal" in k:
                self.galerija(d, izlaz)
            elif "b-img" in k:
                self.slika(d, izlaz)
            elif "b-btn" in k:
                self.dugme(d, izlaz)
            elif "b-video" in k:
                self.video(d, izlaz)
            elif "b-html" in k:
                self.html_blok(d, izlaz)
            elif "b-hr-line" in k:
                izlaz.append('<hr class="linija">')
            elif "b-sp" in k:
                visina = re.search(r"height:\s*([\d.]+)px", str(d))
                izlaz.append(f'<div class="razmak" style="height:{visina.group(1) if visina else 40}px"></div>')
            elif "b-map" in k:
                okvir = d.find("iframe")
                if okvir:
                    odnos = re.search(r"padding-bottom:\s*([\d.]+)%", str(d.select_one(".b-c").get("style") if d.select_one(".b-c") else ""))
                    stil = f' style="padding-bottom:{odnos.group(1)}%"' if odnos else ""
                    izlaz.append(f'<div class="mapa"{stil}><iframe src="{html.escape(okvir.get("src") or okvir.get("data-src") or "")}" loading="lazy" title="Mappa"></iframe></div>')
            elif any(x.startswith("b-form") for x in k):
                self.forma(d, izlaz)
            elif d.name in ("div", "section", "header"):
                nepoznat = [x for x in k if x.startswith("b-") and x not in ("b-s", "b-cs", "b-c", "b-s-l", "b-s-r") and not re.match(r"b-s-[tb]\d+", x)]
                if "b" in k and nepoznat:
                    upozori(self.rel, f"nepoznat blok {' '.join(sorted(k))[:70]}")
                self.blokovi(d, izlaz)

    def kartice(self, el, izlaz):
        """Mreža kartica: slika i naslov ili tekst, najčešće link ka podstranici."""
        k = set(el.get("class") or [])
        oblik = "krug" if "mt-image-top" in k else "traka"
        kolona = next((x[5:] for x in k if re.fullmatch(r"grid-\d", x)), "3")
        izlaz.append(f'<div class="kartice k-{oblik}" style="--n:{kolona}">')
        for stavka in el.select(".mt-item"):
            veza = stavka.select_one("a.mt-link")
            ima_vezu = veza is not None and bool(veza.get("href"))
            slika = stavka.select_one(".b-img img")
            param = [f"oblik={sc(oblik)}"]
            if slika is not None and slika.get("src"):
                naziv = self.fajl(slika["src"], "k-")
                if naziv:
                    param.append(f"src={sc(naziv)}")
            if ima_vezu:
                cilj = self.link(veza["href"])
                param.append(f"href={sc(cilj)}")
                if spoljni(cilj):
                    param.append('novi="1"')
            unutra = ""
            naslov = stavka.select_one(".mt-title")
            if naslov is not None and naslov.get_text(strip=True):
                unutra += f'<div class="k-naslov">{self.tekst(naslov, u_linku=ima_vezu, bez_veza=ima_vezu).strip()}</div>'
            tekst = stavka.select_one(".b-text-c") or stavka.select_one(".b-text")
            if tekst is not None:
                sadrzaj = self.tekst(tekst, u_linku=ima_vezu, bez_veza=ima_vezu).strip()
                if sadrzaj:
                    unutra += f'<div class="tekst">{sadrzaj}</div>'
            izlaz.append("{{< kartica " + " ".join(param) + " >}}" + unutra + "{{< /kartica >}}")
        izlaz.append("</div>")

    def lista_vesti(self, el, izlaz):
        """Lista vesti. Na strani News crta je šablon (sa listanjem), a na ostalim stranama
        se navode tačno one vesti koje su tu bile."""
        if self.rel == "news-":
            self.meta["lista"] = True
            return
        k = set(el.get("class") or [])
        izgled = next((v for kl, v in IZGLED_LISTE.items() if kl in k), "mreza")
        strane = []
        for clanak in el.select("article.item"):
            veza = clanak.select_one("a[href]")
            if veza is None:
                continue
            cilj = self.link(veza["href"]).strip("/")
            if cilj and cilj not in strane:
                strane.append(cilj)
        if strane:
            izlaz.append("{{< vesti-izbor izgled=%s strane=%s >}}" % (sc(izgled), sc(",".join(strane))))

    def forma(self, el, izlaz):
        """Forme su slale poruke Webnode-ovom serveru. Kontakt forma postaje link na mejl,
        a Webnode-ova probna forma za narudžbine se izostavlja."""
        natpisi = " ".join(l.get_text(" ", strip=True) for l in el.select("label"))
        if "Servizio richiesto" in natpisi:
            napomene.append(f"{self.rel}: probna forma za narudžbine izostavljena")
            return
        napomene.append(f"{self.rel}: forma zamenjena linkom na mejl")
        izlaz.append(f'<p class="dugme d2 tc"><a href="mailto:{MEJL}">{MEJL}</a></p>')

    def kolone(self, el, izlaz):
        izlaz.append('<div class="kolone">')
        for kol in el.select(":scope > .cw-c > .c"):
            sirina = re.search(r"width:\s*([\d.]+)%", kol.get("style") or "")
            izlaz.append(f'<div class="kol" style="--w:{sirina.group(1) if sirina else 50}">')
            self.blokovi(kol, izlaz)
            izlaz.append("</div>")
        izlaz.append("</div>")

    @staticmethod
    def margine(stil):
        nadjeno = re.findall(r"(margin-(?:left|right)|width)\s*:\s*([\d.]+%|0)", stil or "")
        return ";".join(f"{a}:{b}" for a, b in nadjeno if b not in ("0", "0%"))

    def slika(self, el, izlaz):
        k = set(el.get("class") or [])
        ugradjen = el.find("embed")
        slika = el.find("img")
        izvor = (slika.get("src") if slika else None) or (ugradjen and (ugradjen.get("data-src") or ugradjen.get("src")))
        if not izvor:
            upozori(self.rel, "slika bez izvora")
            return
        naziv = self.fajl(izvor, "s-")
        if not naziv:
            return
        param = [f"src={sc(naziv)}"]
        if slika is not None and slika.get("alt"):
            param.append(f"alt={sc(slika['alt'])}")
        stil = self.margine(el.get("style"))
        if stil:
            param.append(f"stil={sc(stil)}")
        # U koloni sa ikonicama (kontakt) sve slike su male ikone levo od teksta.
        kolona = el.find_parent(class_="c-c")
        if "wnd-type-icon" in k or (kolona is not None and kolona.select_one(".wnd-type-icon")):
            param.append('ikona="1"')
        veza = el.find("a")
        if "b-img-lightbox" in k or (veza is not None and "litebox" in (veza.get("class") or [])):
            param.append('uvecaj="1"')
        elif veza is not None and veza.get("href"):
            cilj = self.link(veza["href"])
            param.append(f"href={sc(cilj)}")
            if spoljni(cilj):
                param.append('novi="1"')
        opis = el.select_one(".b-img-t")
        if opis and opis.get_text(strip=True):
            param.append(f"opis={sc(opis.get_text(' ', strip=True))}")
        izlaz.append("{{< slika " + " ".join(param) + " >}}")

    def galerija(self, el, izlaz):
        try:
            podaci = json.loads(el["data-content"])
        except (KeyError, ValueError):
            upozori(self.rel, "galerija bez podataka")
            return
        self.galerija_br += 1
        prefiks = f"g{self.galerija_br}-"
        for i, stavka in enumerate(podaci.get("items", []), 1):
            naziv = self.fajl(stavka["img"]["src"], f"{prefiks}{i:02d}-")
            natpis = (stavka.get("title") or stavka.get("alt") or "").strip()
            if naziv and natpis:
                self.opisi[naziv] = natpis
        izlaz.append("{{< galerija prefiks=%s vrsta=%s kolone=%s >}}" % (
            sc(prefiks), sc(podaci.get("variant", "default")), sc(podaci.get("gridCount", 3))))

    def dugme(self, el, izlaz):
        veza = el.find("a")
        if veza is None:
            return
        k = set(el.get("class") or [])
        vrsta = next((x[6:] for x in k if re.fullmatch(r"b-btn-\d", x)), "1")
        poravnanje = next(("t" + x[10] for x in k if x.startswith("wnd-align-")), "")
        cilj = self.link(veza.get("href", ""))
        novi = ' target="_blank" rel="noopener"' if spoljni(cilj) else ""
        natpis = html.escape(veza.get_text(" ", strip=True), quote=False)
        izlaz.append(f'<p class="dugme d{vrsta} {poravnanje}"><a href="{html.escape(cilj)}"{novi}>{natpis}</a></p>')

    def video(self, el, izlaz):
        okvir = el.find("iframe")
        if okvir is None:
            upozori(self.rel, "video bez okvira")
            return
        adresa = okvir.get("src") or okvir.get("data-src") or ""
        stil = self.margine(el.get("style"))
        izlaz.append(f'<div class="video"{f" style={chr(34)}{stil}{chr(34)}" if stil else ""}><div class="video-in">'
                     f'<iframe src="{html.escape(adresa)}" loading="lazy" allowfullscreen title="Video"></iframe></div></div>')

    def html_blok(self, el, izlaz):
        unutra = el.select_one(".b-c") or el
        for oznaka in unutra.find_all(["source", "audio", "video", "img", "a"]):
            for atr in ("src", "href", "poster"):
                v = oznaka.get(atr)
                if v and not v.startswith(("http", "#", "mailto:", "//", "data:")):
                    oznaka[atr] = self.link(v) if atr == "href" else (self.fajl(v) or v)
        for skripta in unutra.find_all("script"):
            upozori(self.rel, "skripta u HTML bloku izbačena")
            skripta.decompose()
        for snimak in unutra.find_all("video"):
            # Bez kontrola snimak ne može da se pusti, jer browseri blokiraju automatsko puštanje sa zvukom.
            del snimak["autoplay"]
            snimak["controls"] = ""
            snimak["playsinline"] = ""
            snimak["preload"] = "metadata"
        if unutra.find(True) is None:
            tekst = unutra.get_text(" ", strip=True)
            if tekst:
                izlaz.append(f'<div class="tekst"><p>{self.povezi(tekst)}</p></div>')
            return
        sadrzaj = unutra.decode_contents().strip()
        if sadrzaj:
            izlaz.append(f'<div class="ugradjeno">{sadrzaj}</div>')

    # --- sekcije -----------------------------------------------------------
    def pozadina(self, sek):
        param = []
        sloj = sek.select_one(".s-bg-l")
        if sloj is None:
            return param
        stil = sloj.get("style") or ""
        slika = sloj.find("img")
        if slika is not None and slika.get("src"):
            naziv = self.fajl(slika["src"], "poz-")
            if naziv:
                param.append(f"pozadina={sc(naziv)}")
        snimak = sloj.find("video")
        if snimak is not None:
            if snimak.get("poster"):
                naziv = self.fajl(snimak["poster"], "poz-")
                if naziv:
                    param.append(f"pozadina={sc(naziv)}")
            izvor = snimak.get("src") or snimak.get("data-video")
            naziv = self.fajl(izvor, "poz-") if izvor else None
            if naziv:
                param.append(f"video={sc(naziv)}")
        boja = re.search(r"background-color:\s*([^;]+)", stil)
        if boja:
            param.append(f"podloga={sc(boja.group(1).strip())}")
        sara = re.search(r"background-image:\s*url\(([^)]+)\)", stil)
        if sara:
            naziv = self.fajl(sara.group(1).strip("'\""), "poz-")
            if naziv:
                param.append(f"sara={sc(naziv)}")
        for k in sloj.get("class") or []:
            if k in PRELIVI:
                param.append(f"preliv={sc(PRELIVI[k])}")
            elif k.startswith("overlay-"):
                upozori(self.rel, f"nepoznat preliv {k}")
        return param

    def sekcija(self, sek, izlaz):
        k = set(sek.get("class") or [])
        if "s-hm-hidden" in k:
            return
        if "s-bdh" in k:  # zaglavlje vesti crta šablon
            for p in self.pozadina(sek):
                ime, vrednost = p.split("=", 1)
                self.meta["zag_" + ime] = json.loads(vrednost)
            if "sc-m" in k and (self.meta.get("zag_pozadina") or self.meta.get("zag_podloga")):
                self.meta["zag_tamno"] = True
            if "wnd-h-full" in k:
                self.meta["zag_puna"] = True
            return
        boja = next((x[3:] for x in ("sc-m", "sc-ml", "sc-b", "sc-w", "sc-none") if x in k), "w")
        param = [f"boja={sc(boja)}", f'sirina={sc("sira" if "wnd-w-wider" in k else "uska")}']
        if "wnd-s-higher" in k:
            param.append('razmak="veci"')
        if "s-hc" in k:
            param.append('vrsta="istaknuto"')
        param += self.pozadina(sek)
        unutra = []
        isticanje = sek.select_one(".s-hc-claim")
        if isticanje is not None and isticanje.get_text(strip=True):
            omot = isticanje.select_one(".sit")
            klase = set(omot.get("class") or []) if omot is not None else set()
            velicina = next((x[6:] for x in klase if re.fullmatch(r"claim-\d+", x)), "32")
            pismo = "" if "pt-serif" in klase else " bezserifa"
            oznaka = isticanje.name if isticanje.name in ("h1", "h2", "h3") else "h1"
            unutra.append(f'<{oznaka} class="isticanje{pismo}" style="--v:{velicina}">'
                          f'{self.tekst(isticanje.select_one(".sit-c") or isticanje).strip()}</{oznaka}>')
        self.blokovi(sek.select_one(".s-c") or sek, unutra)
        izlaz.append("{{< sekcija " + " ".join(param) + " >}}")
        izlaz.extend(unutra)
        izlaz.append("{{< /sekcija >}}")

    def konvertuj(self, vesti):
        glavno = self.supa.find("main")
        telo = []
        for sek in glavno.select("section.s"):
            if sek.find_parent("section") is None:
                self.sekcija(sek, telo)
        naslov = (self.supa.title.string or "").strip() if self.supa.title else ""
        opis = self.supa.find("meta", attrs={"name": "description"})
        meta = {"title": naslov, "url": "/" + self.rel + "/" if self.rel else "/"}
        if opis and opis.get("content"):
            meta["description"] = opis["content"].strip()
        if self.rel.startswith("l/"):
            meta["type"] = "vest"
            h1 = glavno.select_one("h1.s-bdh-t")
            datum = glavno.select_one(".s-bdh-d")
            if h1:
                meta["title"] = re.sub(r"\s+", " ", h1.get_text(" ", strip=True).replace("\xa0", " ")).strip()
                jezgro = h1.select_one(".ld-c") or h1
                if jezgro.find(True) is not None:  # naslov sa kurzivom, podebljanjem ili manjim slovima
                    meta["naslov_html"] = re.sub(r"(?:&nbsp;|\xa0|\s){2,}", " ", self.tekst(jezgro, u_linku=True, bez_veza=True)).strip()
            podaci = vesti.get(self.rel, {})
            dan = podaci.get("datum") or (datum.get_text(strip=True) if datum else "")
            m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", dan)
            if m:
                meta["date"] = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            if "redosled" in podaci:  # vest je na strani News; redosled tamo je po datumu
                meta["u_listi"] = True
            if podaci.get("slika"):
                naziv = self.fajl(podaci["slika"], "mala-", osnova=podaci["osnova"])
                if naziv:
                    meta["slika"] = naziv
            if podaci.get("izvod") is not None:
                meta["izvod"] = self.tekst(podaci["izvod"], osnova=podaci["osnova"], u_linku=True, bez_veza=True).strip()
            if podaci.get("izvod_dug") is not None:
                meta["izvod_dug"] = self.tekst(podaci["izvod_dug"], osnova=podaci["osnova_dug"], u_linku=True, bez_veza=True).strip()
        if self.rel == "news-":
            meta["type"] = "vesti"
        meta.update(self.meta)
        if self.opisi:
            meta["opisi"] = self.opisi
        sadrzaj = "\n".join(telo)
        for staro, novo in POPRAVKE_TEKSTA.get(self.rel, []):
            if staro in sadrzaj:
                sadrzaj = sadrzaj.replace(staro, novo)
            else:
                upozori(self.rel, f"ručna ispravka nije primenjena: {staro[:50]}")
        ime = "_index.html" if self.grana else "index.html"
        with open(os.path.join(self.paket.folder, ime), "w") as f:
            f.write(json.dumps(meta, ensure_ascii=False, indent=1) + "\n\n" + sadrzaj + "\n")


def rucna_strana(folder):
    """Stranica koja u zaglavlju ima "rucno": true pisana je rukom i konverter je ne dira."""
    for ime in ("index.html", "_index.html"):
        putanja = os.path.join(folder, ime)
        if os.path.isfile(putanja):
            try:
                return bool(json.loads(open(putanja).read().partition("\n\n")[0]).get("rucno"))
            except ValueError:
                return False
    return False


def sve_strane():
    strane = []
    for f in glob.glob(os.path.join(KOPIJA, "**", "index.html"), recursive=True):
        rel = os.path.relpath(os.path.dirname(f), KOPIJA)
        rel = "" if rel == "." else rel
        if rel.startswith("_") or "/_" in rel or STRANICENJE.match(rel):
            continue
        strane.append(rel)
    return sorted(strane)


def spisak_vesti():
    """Datum, sličica i izvod svake vesti, onako kako stoje u listi vesti."""
    vesti = {}
    liste = [os.path.join(KOPIJA, "news-", "index.html")]
    liste += sorted(glob.glob(os.path.join(KOPIJA, "news-", "p-*", "*", "index.html")),
                    key=lambda p: int(os.path.basename(os.path.dirname(p))))
    redosled = 0
    for lista in liste:
        osnova = os.path.dirname(lista)
        supa = BeautifulSoup(open(lista, errors="ignore").read(), "lxml")
        for clanak in supa.select("main article.item"):
            veza = clanak.select_one("h2 a") or clanak.find("a")
            if veza is None:
                continue
            cilj = os.path.relpath(os.path.normpath(os.path.join(osnova, unquote(veza["href"]))), KOPIJA)
            rel = os.path.dirname(cilj)
            if rel in vesti:
                continue
            redosled += 1
            slika = clanak.select_one(".item-media img")
            datum = clanak.select_one(".item-date")
            izvod = clanak.select_one(".perex-content")
            vesti[rel] = {
                "redosled": redosled, "osnova": osnova,
                "slika": slika.get("src") if slika is not None else None,
                "datum": datum.get_text(strip=True) if datum else "",
                "izvod": izvod,
            }
    # Liste vesti ugrađene u druge stranice: odatle dolaze sličice vesti kojih nema na strani News
    # i duži izvodi (lista na strani News ih skraćuje).
    for rel_strane in sve_strane():
        if rel_strane == "news-" or rel_strane.startswith("l/"):
            continue
        osnova = os.path.join(KOPIJA, rel_strane)
        supa = BeautifulSoup(open(os.path.join(osnova, "index.html"), errors="ignore").read(), "lxml")
        for clanak in supa.select("main article.item"):
            veza = clanak.select_one("a[href]")
            if veza is None:
                continue
            cilj = os.path.relpath(os.path.normpath(os.path.join(osnova, unquote(veza["href"]))), KOPIJA)
            podaci = vesti.setdefault(os.path.dirname(cilj), {"osnova": osnova})
            slika = clanak.select_one(".item-media img")
            datum = clanak.select_one(".item-date")
            izvod = clanak.select_one(".perex-content")
            if not podaci.get("slika") and slika is not None:
                podaci["slika"], podaci["osnova"] = slika.get("src"), osnova
            if not podaci.get("datum") and datum is not None:
                podaci["datum"] = datum.get_text(strip=True)
            if izvod is not None and "izvod_dug" not in podaci:
                podaci["izvod_dug"], podaci["osnova_dug"] = izvod, osnova
    return vesti


def meni(izlaz):
    supa = BeautifulSoup(open(os.path.join(KOPIJA, "index.html"), errors="ignore").read(), "lxml")
    pomoc = Strana.__new__(Strana)
    pomoc.rel, pomoc.izvor_dir = "", KOPIJA

    def nivo(ul):
        stavke = []
        for li in ul.find_all("li", recursive=False):
            a = li.find("a", recursive=False)
            pod = li.find("ul", recursive=False)
            stavka = {"ime": a.get_text(" ", strip=True), "url": pomoc.link(a.get("href", ""))}
            if pod is not None:
                stavka["deca"] = nivo(pod)
            stavke.append(stavka)
        return stavke

    os.makedirs(os.path.join(izlaz, "data"), exist_ok=True)
    with open(os.path.join(izlaz, "data", "meni.json"), "w") as f:
        json.dump(nivo(supa.select_one("#menu ul.level-1")), f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--izlaz", default=PROJEKAT, help="koren Hugo projekta (podrazumevano ovaj repo)")
    ap.add_argument("--prepisi", action="store_true", help="prepiši i stranice koje već postoje")
    ap.add_argument("strane", nargs="*", help="strane za konverziju (podrazumevano sve)")
    a = ap.parse_args()
    potrebna_kopija()
    izlaz = os.path.expanduser(a.izlaz)
    sve = sve_strane()
    trazene = [s.strip("/") for s in a.strane] if a.strane else sve
    vesti = spisak_vesti()
    meni(izlaz)
    # Folderi koji sami nisu stranice (npr. /l/) ne treba da dobiju praznu stranicu.
    medjufolderi = {"/".join(s.split("/")[:i]) for s in sve for i in range(1, s.count("/") + 1)} - set(sve)
    for folder in sorted(medjufolderi):
        os.makedirs(os.path.join(izlaz, "content", folder), exist_ok=True)
        with open(os.path.join(izlaz, "content", folder, "_index.md"), "w") as f:
            f.write(json.dumps({"title": folder, "build": {"render": "never", "list": "never"}}) + "\n")
    for rel in trazene:
        if rel not in sve:
            upozori(rel, "nema te strane u kopiji")
            continue
        folder = os.path.join(izlaz, "content", rel)
        if rucna_strana(folder):
            napomene.append(f"{rel}: stranica se uređuje ručno u Hugo projektu, nije dirana")
            continue
        if not a.prepisi and any(os.path.isfile(os.path.join(folder, n)) for n in ("index.html", "_index.html")):
            preskoceno.append(rel)
            continue
        if os.path.isdir(folder):
            for staro in os.listdir(folder):  # čisti samo fajlove ove strane, ne podstrane
                p = os.path.join(folder, staro)
                if os.path.isfile(p):
                    os.remove(p)
        ima_decu = any(s.startswith(rel + "/") for s in sve) if rel else True
        Strana(rel, izlaz, ima_decu).konvertuj(vesti)
    print(f"obrađeno strana: {len(trazene) - len(preskoceno)} od traženih {len(trazene)} (u kopiji ih je {len(sve)})")
    if preskoceno:
        print(f"preskočeno jer već postoje (dodaj --prepisi da ih prepišeš): {len(preskoceno)}")
    print(f"upozorenja: {len(upozorenja)}")
    for u in upozorenja:
        print("  -", u)
    if napomene:
        print(f"namerne izmene u odnosu na stari sajt: {len(napomene)}")
        for n in napomene:
            print("  -", n)


if __name__ == "__main__":
    main()
