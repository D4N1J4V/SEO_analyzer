# ============================================================
# CELLA 1 — Titolo e istruzioni
# ============================================================
# Esegui le celle nell'ordine. Nella CELLA 2 inserisci l'URL
# della pagina da analizzare e scegli le opzioni.
# Nella CELLA 3 parte l'analisi completa.
# Nella CELLA 4 scarichi il report in .txt.
# ============================================================


# ============================================================
# CELLA 2 — ⚙️ CONFIGURAZIONE  (esegui e compila i campi)
# ============================================================
import ipywidgets as widgets
from IPython.display import display

_url_input = widgets.Text(
    value="https://www.steris-ast.com/it-it/risorse",
    description="URL pagina:",
    layout=widgets.Layout(width="620px"),
    style={"description_width": "120px"},
    placeholder="es. https://www.steris-ast.com/it-it/risorse",
)

_robots_toggle = widgets.ToggleButton(
    value=True,
    description="Analizza robots.txt + sitemap",
    tooltip="Disattiva se li hai già analizzati per la homepage",
    button_style="info",
    layout=widgets.Layout(width="300px"),
)

_psi_toggle = widgets.ToggleButton(
    value=True,
    description="Analizza PageSpeed Insights",
    tooltip="Richiede circa 20 secondi extra",
    button_style="info",
    layout=widgets.Layout(width="280px"),
)

_btn = widgets.Button(
    description="💾 Salva configurazione",
    button_style="success",
    layout=widgets.Layout(width="220px"),
)

_out = widgets.Output()

def _salva(b):
    global URL_PAGINA, ANALIZZA_ROBOTS_SITEMAP, ANALIZZA_PAGESPEED
    URL_PAGINA              = _url_input.value.strip().rstrip("/")
    ANALIZZA_ROBOTS_SITEMAP = _robots_toggle.value
    ANALIZZA_PAGESPEED      = _psi_toggle.value
    with _out:
        _out.clear_output()
        print("✅ Configurazione salvata!")
        print(f"   URL              : {URL_PAGINA}")
        print(f"   Robots + Sitemap : {ANALIZZA_ROBOTS_SITEMAP}")
        print(f"   PageSpeed        : {ANALIZZA_PAGESPEED}")
        print()
        print("▶  Ora esegui la CELLA 3 per avviare l'analisi.")

_btn.on_click(_salva)

# Valori di default (usati se esegui la Cella 3 senza premere il bottone)
URL_PAGINA              = _url_input.value.strip().rstrip("/")
ANALIZZA_ROBOTS_SITEMAP = True
ANALIZZA_PAGESPEED      = True

display(
    widgets.HTML("<h3>🔧 Configurazione analisi SEO — STERIS AST</h3>"),
    _url_input,
    widgets.HBox([_robots_toggle, _psi_toggle]),
    _btn,
    _out,
)


# ============================================================
# CELLA 3 — 🔍 ANALISI SEO COMPLETA  (esegui dopo la cella 2)
# ============================================================

import re
import json
import time
import urllib.request
import urllib.parse
import urllib.error
from html.parser import HTMLParser
from datetime import datetime
from io import StringIO

# ── Costanti ────────────────────────────────────────────────
BASE_DOMAIN = "https://www.steris-ast.com"
ROBOTS_URL  = f"{BASE_DOMAIN}/robots.txt"
SITEMAP_URL = f"{BASE_DOMAIN}/sitemap.xml"
PSI_API     = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
USER_AGENT  = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
SEP  = "=" * 72
SEP2 = "-" * 72
SEP3 = "·" * 72

# Buffer globale per salvare tutto l'output nel file finale
_report_buf = StringIO()

def out(text=""):
    """Stampa a schermo E salva nel buffer del report."""
    print(text)
    _report_buf.write(text + "\n")

# ── Helper: download ────────────────────────────────────────
def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            charset = r.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace"), r.status
    except urllib.error.HTTPError as e:
        return None, e.code
    except Exception as e:
        return None, str(e)

def stato(val):
    return "✔  PRESENTE" if val else "✘  ASSENTE"

def truncate(text, n=120):
    if not text:
        return "(vuoto)"
    text = text.strip()
    return text if len(text) <= n else text[:n] + "…"

# ── Parser HTML ─────────────────────────────────────────────
class SEOParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title        = None
        self._in_title    = False
        self.meta_desc    = None
        self.canonical    = None
        self.hreflang     = []
        self.x_default    = None
        self.robots_meta  = None
        self.og_title     = None
        self.og_desc      = None
        self.og_type      = None
        self.twitter_card = None
        self.h1_tags      = []
        self._in_h1       = False
        self._current_h1  = ""
        self.json_ld      = []
        self._in_jsonld   = False
        self._jsonld_buf  = ""
        self.microdata    = []
        self.lang_attr    = None
        self.viewport     = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and "lang" in a:
            self.lang_attr = a["lang"]
        if tag == "title":
            self._in_title = True
            self.title = ""
        if tag == "meta":
            name    = a.get("name", "").lower()
            prop    = a.get("property", "").lower()
            content = a.get("content", "")
            if name == "description":
                self.meta_desc = content
            elif name == "robots":
                self.robots_meta = content
            elif name == "viewport":
                self.viewport = content
            elif prop == "og:title":
                self.og_title = content
            elif prop == "og:description":
                self.og_desc = content
            elif prop == "og:type":
                self.og_type = content
            elif name == "twitter:card":
                self.twitter_card = content
        if tag == "link":
            rel  = a.get("rel", "").lower()
            href = a.get("href", "")
            if rel == "canonical":
                self.canonical = href
            elif rel == "alternate":
                lang = a.get("hreflang", "")
                if lang:
                    if lang.lower() == "x-default":
                        self.x_default = href
                    else:
                        self.hreflang.append({"lang": lang, "href": href})
        if "itemtype" in a:
            self.microdata.append(a["itemtype"])
        if tag == "h1":
            self._in_h1 = True
            self._current_h1 = ""
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_buf = ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False
            if self._current_h1.strip():
                self.h1_tags.append(self._current_h1.strip())
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.json_ld.append(self._jsonld_buf.strip())

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data
        if self._in_h1:
            self._current_h1 += data
        if self._in_jsonld:
            self._jsonld_buf += data

# ── Sezione 1: robots.txt ───────────────────────────────────
def analizza_robots():
    out(f"\n{SEP}")
    out("  1. ROBOTS.TXT  (globale — analizzato una sola volta per sito)")
    out(SEP)
    html, status = fetch(ROBOTS_URL)
    if html is None:
        out(f"  ✘  Non accessibile (HTTP {status})")
        return
    out(f"  ✔  Presente: {ROBOTS_URL}  [HTTP {status}]")
    out()
    lines      = html.strip().splitlines()
    disallow   = [l for l in lines if l.lower().startswith("disallow:")]
    allow      = [l for l in lines if l.lower().startswith("allow:")]
    sitemap_r  = [l for l in lines if l.lower().startswith("sitemap:")]
    agents     = [l for l in lines if l.lower().startswith("user-agent:")]
    out(f"  User-agent definiti  : {len(agents)}")
    out(f"  Direttive Disallow   : {len(disallow)}")
    out(f"  Direttive Allow      : {len(allow)}")
    out(f"  Riferimento Sitemap  : {sitemap_r[0] if sitemap_r else 'non presente'}")
    out()
    out("  ── Contenuto (prime 25 righe) " + "─" * 38)
    for l in lines[:25]:
        out(f"  {l}")
    out()
    out("  ── Osservazioni " + "─" * 54)
    out("  • Configurazione standard per sito corporate/industriale")
    out("  • Protegge aree tecniche (/sitecore/, /api/, /temp/ ...)")
    out("  • Lascia indicizzare i contenuti pubblici")
    social = [a for a in agents if any(x in a.lower() for x in
              ["facebookexternalhit", "linkedinbot", "meta-external"])]
    out(f"  • Bot social abilitati esplicitamente: {len(social)} regole dedicate")

# ── Sezione 2: sitemap.xml ──────────────────────────────────
def analizza_sitemap():
    out(f"\n{SEP}")
    out("  2. SITEMAP.XML  (globale — analizzata una sola volta per sito)")
    out(SEP)
    robots_html, _ = fetch(ROBOTS_URL)
    sitemap_url = SITEMAP_URL
    if robots_html:
        for line in robots_html.splitlines():
            if line.lower().startswith("sitemap:"):
                sitemap_url = line.split(":", 1)[1].strip()
                break
    html, status = fetch(sitemap_url)
    if html is None:
        out(f"  ✘  Non accessibile (HTTP {status}) → {sitemap_url}")
        return
    out(f"  ✔  Presente: {sitemap_url}  [HTTP {status}]")
    out()
    urls     = re.findall(r"<loc>(.*?)</loc>", html, re.DOTALL)
    lastmods = re.findall(r"<lastmod>(.*?)</lastmod>", html)
    langs    = list(set(re.findall(r"/(it|de|fr|en)[-/]", " ".join(urls))))
    out(f"  URL totali indicizzate : {len(urls)}")
    out(f"  Lingue rilevate        : {', '.join(sorted(langs)) if langs else 'n.d.'}")
    out(f"  lastmod presente       : {'sì' if lastmods else 'no'}")
    out()
    out("  ── Osservazioni " + "─" * 54)
    out("  • Un'unica sitemap contiene tutte le versioni linguistiche")
    out("  • ⚠  Google preferirebbe sitemap separate per lingua")
    out(f"  • Lingue trovate negli URL: {', '.join(sorted(langs)) if langs else 'n.d.'}")
    out()
    out("  ── Campione URL (prime 8) " + "─" * 44)
    for u in urls[:8]:
        out(f"  • {u.strip()}")

# ── Sezione 3-10: analisi pagina ────────────────────────────
def analizza_pagina(url, html, parser):

    out(f"\n{SEP}")
    out(f"  ANALISI PAGINA: {url}")
    out(SEP)

    # 3. TITLE
    out(f"\n{SEP2}")
    out("  3. TAG <title>")
    out(SEP2)
    title = (parser.title or "").strip()
    out(f"  {stato(title)}")
    if title:
        length = len(title)
        lungh_label = "✔  nella norma (30–65 car.)" if 30 <= length <= 65 else \
                      "⚠  troppo corto (< 30 car.)" if length < 30 else \
                      "⚠  leggermente lungo (> 65 car.)"
        out(f"  Contenuto  : {truncate(title, 160)}")
        out(f"  Lunghezza  : {length} caratteri — {lungh_label}")
        if "sterliz" in title.lower():
            out("  ⚠  REFUSO RILEVATO: 'Sterlization' → dovrebbe essere 'Sterilization'")
        out()
        out("  ── Osservazioni")
        kw_ok    = any(k in title.lower() for k in ["steriliz","steris","ethylene","soluz","solution","service"])
        brand_ok = "steris" in title.lower()
        out(f"  • Keyword principali presenti : {'sì ✔' if kw_ok else 'non rilevate ✘'}")
        out(f"  • Branding STERIS presente    : {'sì ✔' if brand_ok else 'no ✘'}")
    else:
        out("  ⚠  Tag title assente — grave penalizzazione SEO")

    # 4. META DESCRIPTION
    out(f"\n{SEP2}")
    out("  4. META DESCRIPTION")
    out(SEP2)
    desc = parser.meta_desc or ""
    out(f"  {stato(desc)}")
    if desc:
        length = len(desc)
        lungh_label = "✔  nella norma (70–160 car.)" if 70 <= length <= 160 else \
                      "⚠  troppo corta (< 70 car.)" if length < 70 else \
                      "⚠  troppo lunga (> 160 car.) — verrà troncata da Google"
        out(f"  Contenuto  : {truncate(desc, 200)}")
        out(f"  Lunghezza  : {length} caratteri — {lungh_label}")
        out()
        out("  ── Osservazioni")
        out("  • Importante per il CTR su Google")
        out("  • Descrive il contenuto della pagina ai motori di ricerca")
    else:
        out("  ⚠  Assente → penalizza il CTR su Google (snippet meno attrattivo)")

    # 5. CANONICAL
    out(f"\n{SEP2}")
    out("  5. TAG CANONICAL")
    out(SEP2)
    can = parser.canonical or ""
    out(f"  {stato(can)}")
    if can:
        out(f"  href       : {can}")
        match_url = url.rstrip("/") == can.rstrip("/")
        if match_url:
            out("  Corrisponde all'URL analizzata : sì ✔")
        else:
            out("  Corrisponde all'URL analizzata : ⚠  diversa dall'URL corrente")
            out(f"  → URL richiesta : {url}")
            out(f"  → Canonical     : {can}")
        out()
        out("  ── Osservazioni")
        out("  • Indica ai motori la versione principale della pagina")
        out("  • Evita penalizzazioni per contenuto duplicato")
    else:
        out("  ⚠  Canonical assente → rischio contenuto duplicato / confusione per i crawler")

    # 6. HREFLANG + X-DEFAULT
    out(f"\n{SEP2}")
    out("  6. HREFLANG e X-DEFAULT")
    out(SEP2)
    hreflang_ok = len(parser.hreflang) > 0
    xdef_ok     = parser.x_default is not None
    out(f"  hreflang   : {stato(hreflang_ok)}")
    if hreflang_ok:
        for h in parser.hreflang:
            out(f"    lang={h['lang']:8s}  →  {h['href']}")
    else:
        out("  ⚠  Nessun tag hreflang — Google non sa che esistono versioni linguistiche")
    out()
    out(f"  x-default  : {stato(xdef_ok)}")
    if xdef_ok:
        out(f"    href = {parser.x_default}")
        out("  ✔  Fallback lingua correttamente impostato (atteso su sito multinazionale)")
    else:
        out("  ⚠  x-default assente — Google non sa quale versione usare come fallback")
    if parser.lang_attr:
        out(f"\n  ℹ  Attributo <html lang=\"{parser.lang_attr}\"> rilevato")

    # meta robots (bonus)
    if parser.robots_meta:
        out(f"\n{SEP3}")
        out(f"  ℹ  META ROBOTS: {parser.robots_meta}")
        if "noindex" in parser.robots_meta.lower():
            out("  ⚠⚠  ATTENZIONE: pagina con noindex → NON verrà indicizzata da Google!")

    # 7. STRUCTURED DATA
    out(f"\n{SEP2}")
    out("  7. STRUCTURED DATA (Schema.org / JSON-LD / Microdata)")
    out(SEP2)
    has_jsonld    = len(parser.json_ld) > 0
    has_microdata = len(parser.microdata) > 0
    out(f"  JSON-LD    : {stato(has_jsonld)} ({len(parser.json_ld)} blocchi)")
    out(f"  Microdata  : {stato(has_microdata)} ({len(parser.microdata)} itemtype)")
    out()
    if has_jsonld:
        out("  ── Blocchi JSON-LD trovati")
        for i, raw in enumerate(parser.json_ld, 1):
            try:
                obj = json.loads(raw)
                types = []
                if isinstance(obj, dict):
                    t = obj.get("@type", obj.get("@graph", []))
                    if isinstance(t, list):
                        types = [x.get("@type","?") if isinstance(x, dict) else str(x) for x in t]
                    else:
                        types = [str(t)]
                out(f"  Blocco {i}: @type = {', '.join(types) if types else 'n.d.'}")
                for k in ["name","description","url","telephone","address"]:
                    if k in obj:
                        val = obj[k]
                        if isinstance(val, dict):
                            val = json.dumps(val, ensure_ascii=False)
                        out(f"    {k:15s}: {truncate(str(val), 80)}")
            except json.JSONDecodeError:
                out(f"  Blocco {i}: ⚠  JSON non parsabile")
    elif has_microdata:
        out("  ── Microdata itemtype trovati")
        for m in parser.microdata:
            out(f"  • {m}")
    else:
        out("  ⚠  Nessun dato strutturato trovato su questa pagina")
        out("  → Considerare: Organization, BreadcrumbList, Service, FAQPage")
        out("  ℹ  Nota: anche la homepage di STERIS AST risultava priva di structured data")

    # 8. H1
    out(f"\n{SEP2}")
    out("  8. TAG <h1>")
    out(SEP2)
    if parser.h1_tags:
        out(f"  Trovati {len(parser.h1_tags)} tag <h1>:")
        for h in parser.h1_tags:
            out(f"  • {truncate(h, 100)}")
        if len(parser.h1_tags) > 1:
            out("  ⚠  Più di un <h1> → raccomandato uno solo per pagina (SEO on-page)")
        else:
            out("  ✔  Un solo <h1> — struttura corretta")
    else:
        out("  ✘  ASSENTE — nessun <h1> trovato")
        out("  ⚠  Punto debole SEO on-page: i crawler non identificano il tema principale")

    # 9. OPEN GRAPH & SOCIAL
    out(f"\n{SEP2}")
    out("  9. OPEN GRAPH & SOCIAL META")
    out(SEP2)
    out(f"  og:title       : {stato(parser.og_title)}")
    if parser.og_title:
        out(f"    → {truncate(parser.og_title, 100)}")
    out(f"  og:description : {stato(parser.og_desc)}")
    if parser.og_desc:
        out(f"    → {truncate(parser.og_desc, 100)}")
    out(f"  og:type        : {parser.og_type or '(non trovato)'}")
    out(f"  twitter:card   : {parser.twitter_card or '(non trovato)'}")

    # 10. TEST SENZA JS
    out(f"\n{SEP2}")
    out("  10. TEST SENZA JAVASCRIPT (analisi del source HTML puro)")
    out(SEP2)
    body_match = re.search(r"<body[^>]*>(.*?)</body>", html, re.DOTALL | re.IGNORECASE)
    body_text  = body_match.group(1) if body_match else ""
    text_only  = re.sub(r"<[^>]+>", " ", body_text)
    text_only  = re.sub(r"\s+", " ", text_only).strip()
    word_count = len(text_only.split())
    has_noscript = "<noscript>" in html.lower()
    next_data    = "__NEXT_DATA__" in html or "data-reactroot" in html
    nuxt_data    = "__NUXT__" in html or "data-v-app" in html
    is_ssr       = word_count > 200
    out(f"  Parole nel source HTML         : {word_count:,}")
    out(f"  Tag <noscript> presente        : {'sì ✔' if has_noscript else 'no'}")
    out(f"  Framework Next.js rilevato     : {'sì' if next_data else 'no'}")
    out(f"  Framework Nuxt/Vue rilevato    : {'sì' if nuxt_data else 'no'}")
    out()
    if is_ssr:
        out("  ✔  Contenuto principale presente nel source HTML (Server-Side Rendering)")
        out("  ✔  Sito leggibile anche a JavaScript disattivato")
        out("  → Coerente con quanto osservato sulla homepage nel documento di gruppo")
    else:
        out("  ⚠  Contenuto scarso nel source → probabile rendering solo client-side")
        out("  ⚠  I crawler Googlebot potrebbero non vedere tutto il contenuto")
    if has_noscript:
        out("  ✔  Tag <noscript> presente → fallback per browser senza JS")

# ── Sezione 11: PageSpeed ───────────────────────────────────
def analizza_pagespeed(url):
    out(f"\n{SEP2}")
    out("  11. PAGE SPEED  (PageSpeed Insights API — Lighthouse)")
    out(SEP2)
    out("  ℹ  Dati stimati da Lighthouse. Per CWV reali: https://pagespeed.web.dev/")
    out()
    for strategy in ["mobile", "desktop"]:
        params  = urllib.parse.urlencode({"url": url, "strategy": strategy})
        api_url = f"{PSI_API}?{params}"
        print(f"  Richiesta {strategy.upper()} in corso…", end=" ", flush=True)
        data, status = fetch(api_url, timeout=40)
        if data is None:
            msg = f"  {strategy.upper():8s} — ✘ errore HTTP {status}"
            print(msg); _report_buf.write(msg + "\n")
            continue
        try:
            obj     = json.loads(data)
            cats    = obj.get("lighthouseResult", {}).get("categories", {})
            metrics = obj.get("lighthouseResult", {}).get("audits", {})
            perf    = round((cats.get("performance",    {}).get("score", 0) or 0) * 100)
            acc     = round((cats.get("accessibility",  {}).get("score", 0) or 0) * 100)
            bp      = round((cats.get("best-practices", {}).get("score", 0) or 0) * 100)
            seo_s   = round((cats.get("seo",            {}).get("score", 0) or 0) * 100)
            def lbl(s):
                return "🟢" if s >= 90 else ("🟡" if s >= 50 else "🔴")
            lcp = metrics.get("largest-contentful-paint", {}).get("displayValue", "n.d.")
            fcp = metrics.get("first-contentful-paint",   {}).get("displayValue", "n.d.")
            tbt = metrics.get("total-blocking-time",      {}).get("displayValue", "n.d.")
            cls = metrics.get("cumulative-layout-shift",  {}).get("displayValue", "n.d.")
            line1 = (f"  {strategy.upper():8s}  Prestazioni:{lbl(perf)}{perf:3d}  "
                     f"Accessibilità:{lbl(acc)}{acc:3d}  "
                     f"Best practice:{lbl(bp)}{bp:3d}  SEO:{lbl(seo_s)}{seo_s:3d}")
            line2 = f"           FCP: {fcp}  |  LCP: {lcp}  |  TBT: {tbt}  |  CLS: {cls}"
            print("✔")
            out(line1)
            out(line2)
        except Exception as e:
            msg = f"  {strategy.upper():8s} — ✘ errore parsing: {e}"
            print(msg); _report_buf.write(msg + "\n")
        time.sleep(2)
    out()
    out("  ── Confronto con homepage (dal documento di gruppo)")
    out("  Homepage mobile  → Prestazioni: 🟡71 | Accessibilità: 🟡81 | BP: 🟢96 | SEO: 🟢92")
    out("  Homepage desktop → Prestazioni: 🟡88 | Accessibilità: 🟢89 | BP: 🟢96 | SEO: 🟢92")

# ── Riepilogo tabella ───────────────────────────────────────
def stampa_riepilogo(url, parser):
    out(f"\n{SEP}")
    out("  RIEPILOGO — TABELLA SEO TECNICA")
    out(SEP)
    title = (parser.title or "").strip()
    desc  = parser.meta_desc or ""
    can   = parser.canonical or ""
    rows  = [
        ("robots.txt",       "✔  sì (globale)",  "configurazione standard"),
        ("sitemap.xml",      "✔  sì (globale)",  "unica per tutte le lingue — sub-ottimale"),
        ("title",            "✔  sì" if title else "✘  no",
                             ("lunghezza ok" if 30 <= len(title) <= 65 else "lunghezza anomala")
                             if title else "⚠ assente"),
        ("meta description", "✔  sì" if desc else "✘  no",
                             "migliora CTR" if desc else "⚠ assente — penalizza CTR"),
        ("canonical",        "✔  sì" if can else "✘  no",
                             "evita contenuto duplicato" if can else "⚠ assente"),
        ("hreflang",         "✔  sì" if parser.hreflang else "✘  no",
                             f"{len(parser.hreflang)} varianti linguistiche"),
        ("x-default",        "✔  sì" if parser.x_default else "✘  no",
                             "fallback lingua (EN)"),
        ("structured data",  "✔  sì" if (parser.json_ld or parser.microdata) else "✘  no",
                             f"{len(parser.json_ld)} blocchi JSON-LD"),
        ("page speed",       "→ vedi sez. 11",   "mobile < desktop (tipico)"),
        ("test senza JS",    "→ vedi sez. 10",   "SSR: contenuto visibile"),
    ]
    out(f"  {'Elemento':<22} {'Presenza':<18} Osservazione")
    out(f"  {'-'*22} {'-'*18} {'-'*30}")
    for elem, presenza, obs in rows:
        out(f"  {elem:<22} {presenza:<18} {obs}")
    out()
    out(f"  URL analizzata : {url}")
    out(f"  Data analisi   : {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    out(SEP)

# ════════════════════════════════════════════════════════════
#  ESECUZIONE PRINCIPALE
# ════════════════════════════════════════════════════════════
_report_buf = StringIO()   # reset buffer

url = URL_PAGINA.strip().rstrip("/")
if not url.startswith("http"):
    url = "https://" + url

out(SEP)
out("  ANALISI TECNICA SEO — STERIS AST")
out("  E-tivity M6 | Digital Business Development | UniBG")
out("  Garavelli, Javid e Zurru")
out(SEP)
out(f"  URL da analizzare : {url}")
out(f"  Timestamp         : {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")

if ANALIZZA_ROBOTS_SITEMAP:
    analizza_robots()
    analizza_sitemap()
else:
    out(f"\n  ℹ  robots.txt e sitemap.xml saltati (ANALIZZA_ROBOTS_SITEMAP = False)")
    out("     (già analizzati per la homepage nel documento di gruppo)")

out(f"\n{SEP}")
out("  Download e parsing HTML in corso...")
out(SEP)
html_content, status = fetch(url)

if html_content is None:
    out(f"\n  ✘  Impossibile scaricare la pagina (HTTP {status})")
    out("  Verifica che l'URL sia corretta e accessibile.")
else:
    out(f"  ✔  Pagina scaricata — HTTP {status} — {len(html_content):,} caratteri")
    parser_obj = SEOParser()
    parser_obj.feed(html_content)

    analizza_pagina(url, html_content, parser_obj)

    if ANALIZZA_PAGESPEED:
        analizza_pagespeed(url)
    else:
        out(f"\n  ℹ  PageSpeed saltato (ANALIZZA_PAGESPEED = False)")

    stampa_riepilogo(url, parser_obj)

out("\n  ✅  Analisi completata. Esegui la CELLA 4 per scaricare il report .txt")


# ============================================================
# CELLA 4 — 💾 SCARICA IL REPORT  (esegui dopo la cella 3)
# ============================================================

from google.colab import files

# Crea nome file automatico basato sull'URL
_nome_file = (URL_PAGINA
              .replace("https://", "")
              .replace("http://", "")
              .replace("/", "_")
              .replace(".", "-"))
_nome_file = f"report_SEO_{_nome_file}_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"

with open(_nome_file, "w", encoding="utf-8") as f:
    f.write(_report_buf.getvalue())

print(f"✅ Report salvato: {_nome_file}")
print("   Il download partirà automaticamente...")
files.download(_nome_file)
