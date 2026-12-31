#!/usr/bin/env python3
"""Static site generator (stdlib only).  python3 scripts/build_site.py  ->  dist/"""
import base64, csv, html, json, math, os, re, shutil, sys, urllib.parse, datetime
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import DISC, DISCIPLINES, GROUPS, VERIF, STATUS, GROUPS_JA, REGIONS_JA, VERIF_JA, KIND_JA, STYLE_JA, DISC_JA
from geo import MUNI_SLUGS, REGIONS
from seo_content import AREA_NOTES, NOUN_EN, NOUN_JA
from guides import GUIDES
from trials import TRIALS, AGESHIO

ROOT = Path(__file__).resolve().parent.parent
DIST = Path(os.environ.get("DIST_DIR", ROOT / "dist"))
CFG = json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
BASE = os.environ.get("BASE_PATH", CFG["base_path"]).rstrip("/")
TODAY = datetime.date.today().isoformat()
esc = lambda s: html.escape(str(s or ""), quote=True)

# ------------------------------------------------------------------ data
def load():
    rows = list(csv.DictReader(open(ROOT/"data/locations.csv", encoding="utf-8-sig")))
    for r in rows:
        r["disc"] = [d for d in r["disciplines"].split(";") if d]
        r["srcs"] = [s for s in r["sources"].split(";") if s]
        r["is_org"] = r["kind"] == "organization"
        _el = r["english"].lower()
        r["eng_level"] = 1 if _el.startswith(("yes", "reported")) else (2 if _el.startswith("likely") else 0)
        r["eng"] = r["eng_level"] > 0
        _m = re.search(r"(?:Google rating|rated) (\d\.\d) \((\d+)(?: reviews?)?\)", r["notes"])
        r["rating"] = (_m.group(1), _m.group(2)) if _m else None
        if r["municipality"] in MUNI_SLUGS:
            r["m_ja"], r["m_en"], r["region"] = MUNI_SLUGS[r["municipality"]]
        else:
            r["m_ja"], r["m_en"] = "", "Location not listed"
    srcs = {s["id"]: s for s in csv.DictReader(open(ROOT/"data/sources.csv", encoding="utf-8-sig"))}
    return rows, srcs

ROWS, SRC = load()
PLACES = [r for r in ROWS if not r["is_org"] and r["status"] != "closed"]
ROWS_BY_ID_INIT = {r["id"]: r for r in ROWS}
by_disc = defaultdict(list)
for r in ROWS:
    if r["status"] == "closed": continue
    for d in r["disc"]: by_disc[d].append(r)
def n_places(d): return sum(1 for r in by_disc[d] if not r["is_org"])

# ------------------------------------------------------------------ helpers
LANG = "en"
def T(en, ja): return ja if LANG == "ja" else en
LOCAL_PREFIXES = ("/arts", "/areas", "/find", "/start", "/about-data", "/sources", "/suggest-edit", "/for-dojos", "/privacy", "/l/", "/map", "/english-friendly", "/visitors", "/military-families", "/guides", "/styles", "/near", "/kids")
def url(p):
    if LANG == "ja" and (p == "/" or p.startswith(LOCAL_PREFIXES)): p = "/ja" + (p if p != "/" else "/")
    return f"{BASE}{p}"
def vlabel(k): return (VERIF_JA if LANG == "ja" else VERIF)[k]
def dname(d): return DISC[d]["ja"] if LANG == "ja" else DISC[d]["en"]
def dtext(d, i):  # i: 0 blurb, 1 about, 2 beginner
    if LANG == "ja": return DISC_JA[d][i]
    return (DISC[d]["blurb"], DISC[d]["about"], DISC[d]["beginner"])[i]
def mname(slug): return MUNI_SLUGS[slug][0] if LANG == "ja" else MUNI_SLUGS[slug][1]
def write(path, content):
    f = DIST / path.lstrip("/"); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(content, encoding="utf-8")

def issue_url(r, kind="report-listing.yml"):
    if not CFG.get("use_github", True): return mail_url(r)
    q = urllib.parse.urlencode({"template": kind, "title": f"[Edit] {r['name_en']}", "listing": r["id"]})
    return f"https://github.com/{CFG['github_repo']}/issues/new?{q}"
def mail_url(r):
    s = urllib.parse.quote(f"Correction: {r['name_en']} ({r['id']})")
    b = urllib.parse.quote(f"Listing: {CFG['base_url']}/l/{r['id']}/\n\nWhat is wrong / what changed:\n\nHow do you know (website, phone call, I run it):\n")
    return f"mailto:{CFG['contact_email']}?subject={s}&body={b}"

ANALYTICS = CFG.get("analytics_snippet", "")

def report_buttons(r):
    if CFG.get("use_github", True):
        return f'<a class="btn" href="{esc(issue_url(r))}" rel="noopener">{T("Report a problem","誤りを報告")}</a> <a class="btn secondary" href="{esc(mail_url(r))}">{T("Email instead","メールで連絡")}</a>'
    return f'<a class="btn" href="{esc(mail_url(r))}">{T("Report a problem","誤りを報告")}</a>'

def header(cur="", alt=None):
    groups = []
    for g in GROUPS:
        items = "".join(f'<a href="{url("/arts/"+d["slug"]+"/")}"><span>{esc(dname(d["slug"]))}</span><span class="n">{n_places(d["slug"])}</span></a>'
                        for d in DISC.values() if d["group"] == g)
        groups.append(f"<h3>{esc(T(g, GROUPS_JA[g]))}</h3>{items}")
    def a(href, label, key): return f'<a href="{url(href)}"{" aria-current=page" if cur==key else ""}>{label}</a>'
    langlink = f'<a href="{BASE}{alt}" hreflang="{"en" if LANG=="ja" else "ja"}" lang="{"en" if LANG=="ja" else "ja"}" style="border:1px solid var(--line)">{"English" if LANG=="ja" else "日本語"}</a>' if alt else ""
    return f'''<a class="skip" href="#main">{T("Skip to content","本文へスキップ")}</a>
<header class="site"><div class="wrap">
<a class="brand" href="{url("/")}"><span class="mark" aria-hidden="true">武</span><span>{esc(T(CFG["site_name"], CFG["site_name_ja"]))}<small lang="{T("ja","en")}">{esc(T(CFG["site_name_ja"], CFG["site_name"]))}</small></span></a>
<nav class="main" aria-label="{T("Main","メイン")}">
<details><summary>{T("Arts ▾","武道・種目 ▾")}</summary><div class="menu">{"".join(groups)}<a href="{url("/arts/")}" style="grid-column:1/-1;margin-top:6px;font-weight:600">{T("All arts →","すべての種目 →")}</a></div></details>
{a("/areas/",T("Areas","地域"),"areas")}{a("/map/",T("Map","地図"),"map")}{a("/find/",T("Search","検索"),"find")}{a("/start/",T("New to training?","初めての方へ"),"start")}{a("/about-data/",T("About the data","データについて"),"about")}{langlink}
</nav></div></header>'''

def footer():
    if LANG == "ja":
        return f'''<footer class="site"><div class="wrap"><div class="cols">
<div><h4>{esc(CFG["site_name_ja"])}</h4><p>沖縄の武道・格闘技を紹介する、独立した有志運営のガイドです。道場・連盟・行政機関とは関係ありません。最終ビルド {TODAY}。※営業時間・備考など掲載詳細の一部は原文（英語）のままです。</p></div>
<div><h4>探す</h4><ul><li><a href="{url("/find/")}">すべてを検索</a></li><li><a href="{url("/areas/")}">地域から探す</a></li><li><a href="{url("/map/")}">地図</a></li><li><a href="{url("/start/")}">初めての方へ</a></li><li><a href="{url("/english-friendly/")}">英語対応の道場・ジム</a></li><li><a href="{url("/visitors/")}">体験レッスンと料金</a></li><li><a href="{url("/military-families/")}">米軍基地周辺</a></li><li><a href="{url("/kids/")}">子ども向け教室</a></li><li><a href="{url("/guides/")}">ガイド</a></li></ul></div>
<div><h4>信頼性・お問い合わせ</h4><ul><li><a href="{url("/about-data/")}">データについて</a></li><li><a href="{url("/sources/")}">情報源と帰属</a></li><li><a href="{url("/suggest-edit/")}">修正・追加の提案</a></li><li><a href="{url("/for-dojos/")}">道場・ジムの運営者の方へ</a></li><li><a href="{url("/privacy/")}">プライバシーと削除依頼</a></li></ul></div>
</div></div></footer>'''
    return f'''<footer class="site"><div class="wrap"><div class="cols">
<div><h4>{esc(CFG["site_name"])}</h4><p>An independent, community-maintained guide to martial arts and combat sports in Okinawa. Not affiliated with any dojo, federation or government body. Last built {TODAY}.</p></div>
<div><h4>Explore</h4><ul><li><a href="{url("/find/")}">Search all places</a></li><li><a href="{url("/areas/")}">Browse by area</a></li><li><a href="{url("/map/")}">Map</a></li><li><a href="{url("/start/")}">Beginner guide</a></li><li><a href="{url("/arts/")}">All arts</a></li><li><a href="{url("/english-friendly/")}">English-friendly places</a></li><li><a href="{url("/visitors/")}">Trial lessons & prices</a></li><li><a href="{url("/military-families/")}">Near US bases</a></li><li><a href="{url("/kids/")}">Kids' classes</a></li><li><a href="{url("/guides/")}">Guides</a></li></ul></div>
<div><h4>Trust &amp; help</h4><ul><li><a href="{url("/about-data/")}">About this data</a></li><li><a href="{url("/sources/")}">Sources &amp; attribution</a></li><li><a href="{url("/suggest-edit/")}">Suggest an edit</a></li><li><a href="{url("/for-dojos/")}">For dojo &amp; gym owners</a></li><li><a href="{url("/privacy/")}">Privacy &amp; removal</a></li></ul></div>
</div></div></footer>'''

OG_ON = False

OG_DIR = ROOT / "templates" / "assets" / "og"
OG_HAVE = {f.stem for f in OG_DIR.glob("*.jpg")} if OG_DIR.exists() else set()
ROWS_BY_ID = ROWS_BY_ID_INIT
def og_image(path):
    """Share image for a page path (images made by scripts/make_og.js)."""
    parts = [x for x in path.split("/") if x]
    key = "default"
    if parts[:1] == ["arts"] and len(parts) > 1: key = "art-" + parts[1]
    elif parts[:1] == ["areas"] and len(parts) > 2: key = "art-" + parts[2]
    elif parts[:1] == ["styles"] and len(parts) > 1: key = "style-" + parts[1]
    elif parts[:1] == ["guides"] and len(parts) > 1: key = "guide-" + parts[1]
    elif parts[:1] == ["l"] and len(parts) > 1:
        r = ROWS_BY_ID.get(parts[1]); key = "art-" + r["disc"][0] if r and r.get("disc") else "default"
    elif parts[:1] == ["visitors"]: key = "visitors"
    elif parts[:1] == ["kids"]: key = "kids"
    elif parts[:1] == ["english-friendly"]: key = "english"
    elif parts[:1] == ["military-families"] or parts[:1] == ["near"]: key = "military"
    return key if key in OG_HAVE else ("default" if "default" in OG_HAVE else "")

def page(path, title, desc, body, cur="", noindex=False, jsonld=None, extra_head="", scripts="", crumbs=None, og_type="website"):
    pf = "/ja" if LANG == "ja" else ""
    full_path = pf + path
    canon = f'{CFG["base_url"]}{full_path}'
    en_p = path; ja_p = "/ja" + path
    alt = en_p if LANG == "ja" else ja_p
    hl = f'<link rel="alternate" hreflang="en" href="{CFG["base_url"]}{en_p}"><link rel="alternate" hreflang="ja" href="{CFG["base_url"]}{ja_p}"><link rel="alternate" hreflang="x-default" href="{CFG["base_url"]}{en_p}">'
    lds = ([] if not jsonld else (jsonld if isinstance(jsonld, list) else [jsonld]))
    if crumbs:
        lds = lds + [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            dict({"@type": "ListItem", "position": i + 1, "name": n}, **({"item": CFG["base_url"] + pf + p} if p else {})) for i, (n, p) in enumerate(crumbs)]}]
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False).replace("</", "<" + chr(92) + "/")}</script>' for x in lds)
    og = f'<meta property="og:url" content="{esc(canon)}"><meta property="og:site_name" content="{esc(T(CFG["site_name"], CFG["site_name_ja"]))}">'
    oi = og_image(path)
    if oi: og += f'<meta property="og:image" content="{CFG["base_url"]}/assets/og/{oi}.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{esc(title)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{CFG["base_url"]}/assets/og/{oi}.jpg">'
    elif OG_ON: og += f'<meta property="og:image" content="{CFG["base_url"]}/assets/og.png"><meta property="og:image:width" content="600"><meta property="og:image:height" content="315"><meta property="og:image:alt" content="{esc(CFG["site_name"])}"><meta name="twitter:card" content="summary_large_image">'
    else: og += '<meta name="twitter:card" content="summary">'
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    full = f'''<!doctype html><html lang="{LANG}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{esc(canon)}">{hl}{robots}
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="{og_type}">{og}<meta property="og:locale" content="{"ja_JP" if LANG=="ja" else "en_US"}">
<meta name="color-scheme" content="light dark"><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231f2f5a'/%3E%3Ctext x='16' y='24' font-size='22' text-anchor='middle' fill='white'%3E武%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="{url("/assets/style.css")}">{extra_head}{ld}{ANALYTICS}</head><body>{header(cur, alt)}<main id="main">{body}</main>{footer()}{scripts}<script src="{url("/assets/app.js")}" defer></script></body></html>'''
    write(full_path.rstrip("/") + "/index.html" if full_path != "/" else "index.html", full)

def badge(v): return f'<span class="badge {v}" title="{esc(vlabel(v)[1])}">{esc(vlabel(v)[0])}</span>'
def style_txt(r): return STYLE_JA.get(r["style"], r["style"]) if LANG == "ja" else r["style"]

def primary_name(r):
    if LANG == "ja": return r["name_ja"] or r["name_en"]
    return r["name_en"]
def secondary_name(r):
    if LANG == "ja": return r["name_en"] if (r["name_ja"] and r["verification"] != "C") else ""
    return r["name_ja"]
def loc_text(r):
    if LANG == "ja": return r["address_ja"] or r["address_en"] or r["m_ja"] or "所在地未掲載"
    return r["address_en"] or r["m_en"]

def eng_chips(r):
    out = ""
    if r["eng_level"] == 1: out += f"<span class='chip'>🗣 {T('English','英語OK')}</span>"
    elif r["eng_level"] == 2: out += f"<span class='chip'>🗣 {T('English (likely)','英語可の可能性')}</span>"
    if r["rating"]: out += f"<span class='chip' title='{T('Google rating (number of reviews)','Googleの評価（口コミ件数）')}'>★ {r['rating'][0]} ({r['rating'][1]})</span>"
    return out

def card(r, extra=""):
    chips = "".join(f'<span class="chip">{esc(dname(d))}</span>' for d in r["disc"] if d in DISC)
    phone = f'<a href="tel:{esc("".join(c for c in r["phone"] if c.isdigit() or c=="+"))}">☎ {esc(r["phone"])}</a>' if r["phone"] and r["phone"][0].isdigit() else ""
    web = f'<a href="{esc(r["website"] if r["website"].startswith("http") else "https://"+r["website"])}" rel="noopener nofollow">{T("Website ↗","ウェブサイト ↗")}</a>' if r["website"] else ""
    sec = secondary_name(r)
    jl = ' lang="ja"' if LANG == "en" else ""
    sec_html = f'<div class="ja"{jl}>{esc(sec)}</div>' if sec else ""
    org = f"<span class='chip'>{T('Organization','団体')}</span>" if r["is_org"] else ""
    return f'''<article class="card"><div class="pill-row">{badge(r["verification"])}{org}{chips}{eng_chips(r)}</div>
<h3><a href="{url("/l/"+r["id"]+"/")}">{esc(primary_name(r))}</a></h3>{sec_html}
<div class="meta"><span>📍 {esc(loc_text(r))}</span>{phone}{web}</div>{extra}</article>'''

def switcher(cur):
    opts = "".join(f'<option value="{url("/arts/"+d["slug"]+"/")}"{" selected" if d["slug"]==cur else ""}>{esc(d["en"] if LANG=="en" else d["ja"])}{" — "+esc(d["ja"]) if LANG=="en" else ""} ({n_places(d["slug"])})</option>' for d in DISC.values())
    links = " · ".join(f'<a href="{url("/arts/"+d["slug"]+"/")}">{esc(dname(d["slug"]))}</a>' for d in DISC.values())
    return f'''<div class="switcher"><label for="art-switch"><b>{T("Switch art","種目を切り替え")}</b></label>
<select id="art-switch" data-nav aria-label="{T("Switch to another martial art","別の武道・種目へ移動")}">{opts}</select>
<noscript><p>{links}</p></noscript></div>'''

def grouped_cards(rs):
    out = []
    rs = sorted(rs, key=lambda r: (r["verification"], r["name_en"].lower()))
    for key, label in REGIONS + [("", "Location not listed")]:
        sub = [r for r in rs if (r.get("region") or "") == key] if key else [r for r in rs if not r.get("region")]
        if not sub: continue
        lab = REGIONS_JA[key] if LANG == "ja" else label
        out.append(f'<h2 class="region">{esc(lab)} <small style="font-weight:400;color:var(--muted)">· {len(sub)}</small></h2>')
        bym = defaultdict(list)
        for r in sub: bym[r["m_ja"] if LANG == "ja" else r["m_en"]].append(r)
        for m in sorted(bym):
            out.append(f'<h3 class="muni-head">{esc(m or T("Location not listed","所在地未掲載"))} <small style="color:var(--muted)">({len(bym[m])})</small></h3><div class="cards">{"".join(card(r) for r in bym[m])}</div>')
    return "".join(out)

def short_ja(n): return n[:-1] if n[-1] in "市町村" and len(n) > 2 else n

def tilemap(counts, link_prefix="/areas/", caption=None):
    caption = caption or T("places listed", "件掲載")
    pos = {"kunigami":(7,1),"nakijin":(5,2),"motobu":(5,3),"nago":(6,3),"ginoza":(7,3),"onna":(6,4),"kin":(7,4),
           "yomitan":(5,5),"uruma":(7,5),"kadena":(5,6),"okinawa-city":(6,6),"chatan":(4,7),"kitanakagusuku":(5,7),"nakagusuku":(6,7),
           "ginowan":(4,8),"nishihara":(5,8),"yonabaru":(6,8),"urasoe":(3,9),"naha":(4,9),"haebaru":(5,9),"nanjo":(6,9),
           "tomigusuku":(4,10),"yaese":(5,10),"itoman":(4,11)}
    mx = max([counts.get(s, 0) for s in pos] + [1])
    def lvl(n): return 0 if n == 0 else 1 if n <= mx*0.2 else 2 if n <= mx*0.45 else 3 if n <= mx*0.7 else 4
    def tile(slug, style=""):
        n = counts.get(slug, 0); ja, en, _ = MUNI_SLUGS[slug]
        name = short_ja(ja) if LANG == "ja" else en.split(" (")[0]
        inner = f"<span>{esc(name)}</span><b>{n}</b>"
        cls = f"tile l{lvl(n)}" + (" zero" if n == 0 else "")
        lab = f'aria-label="{esc(name)}: {n} {esc(caption)}"'
        if n: return f'<a class="{cls}" style="{style}" href="{url(link_prefix+slug+"/")}" {lab}>{inner}</a>'
        return f'<div class="{cls}" style="{style}" {lab}>{inner}</div>'
    tiles = "".join(tile(s, f"grid-column:{x};grid-row:{y}") for s, (x, y) in pos.items())
    isl = "".join(tile(s) for s in ("kumejima","miyako","tarama","ishigaki"))
    return f'''<div class="tilemap-wrap"><div class="tilemap" role="group" aria-label="{T("Okinawa main island, municipalities as tiles. North is up.","沖縄本島の市町村をタイルで表示（上が北）")}">{tiles}<span class="north-arrow" aria-hidden="true">↑ {T("North","北")}</span></div>
<div class="islands"><span class="label">{T("Outer islands →","離島 →")}</span>{isl}</div>
<div class="legend"><span>{T("Fewer","少")}</span><i style="background:var(--tile1)"></i><i style="background:var(--tile2)"></i><i style="background:var(--tile3)"></i><i style="background:var(--tile4)"></i><span>{T("More","多")} ({esc(caption)})</span><span>· {T("dashed tile = none listed yet (not “none exist”)","破線のタイル＝未掲載（「存在しない」ではありません）")}</span></div></div>'''

def art_card(d):
    k = d["ja"].split("・")[0]
    sty = ' style="font-size:1.45rem"' if len(k) > 5 else ""
    return f'<a class="art-card" href="{url("/arts/"+d["slug"]+"/")}"><span class="cnt">{n_places(d["slug"])}</span><span class="kanji" lang="ja"{sty}>{esc(k)}</span><span class="name">{esc(d["en"] if LANG=="en" else d["ja"])}</span><p>{esc(dtext(d["slug"],0))}</p></a>'

def build_home():
    muni_counts = Counter(r["municipality"] for r in PLACES if r["municipality"])
    arts = "".join(art_card(d) for d in DISC.values() if n_places(d["slug"]))
    area_opts = "".join(f'<option value="{s}">{esc(mname(s))}</option>' for s in sorted(muni_counts, key=lambda s: MUNI_SLUGS[s][1]))
    art_opts = "".join(f'<option value="{d["slug"]}">{esc(dname(d["slug"]))}</option>' for d in DISC.values() if n_places(d["slug"]))
    verified = sum(1 for r in PLACES if r["verification"] == "A")
    n, na = len(PLACES), len(ARTS_WITH)
    if LANG == "ja":
        hero = f'''<span class="jp">空手発祥の地 · 沖縄</span><h1>沖縄で、道場を見つけよう。</h1><p class="lede">{na}種目・{n}か所の稽古場所を、地域と種目で検索できます。各掲載には「いつ確認したか」を正直に表示しています。</p>'''
    else:
        hero = f'''<span class="jp">空手発祥の地 · 沖縄</span><h1>Find your dojo in Okinawa.</h1><p class="lede">{n} places to train across {na} martial arts and combat sports — searchable by area and style, with honest labels showing how recently each one was checked.</p>'''
    body = f'''<section class="hero"><div class="wrap">{hero}
<form id="home-search" class="searchbox" action="{url("/find/")}" role="search"><div><label for="h-q">{T("Name, place or instructor","名称・地名・指導者")}</label><input id="h-q" name="q" type="search" placeholder="{T("e.g. Naha, Goju-ryu, 那覇","例：那覇、剛柔流、Naha")}" autocomplete="off"></div>
<div><label for="h-art">{T("Art","種目")}</label><select id="h-art" name="art"><option value="">{T("Any art","すべて")}</option>{art_opts}</select></div>
<div><label for="h-area">{T("Area","地域")}</label><select id="h-area" name="area"><option value="">{T("Anywhere in Okinawa","沖縄全域")}</option>{area_opts}</select></div>
<button type="submit">{T("Search","検索")}</button></form>
<div class="stats"><div><b>{n}</b><span>{T("places listed","掲載件数")}</span></div><div><b>{na}</b><span>{T("arts","種目")}</span></div><div><b>{len(muni_counts)}</b><span>{T("municipalities","市町村")}</span></div><div><b>{verified}</b><span>{T("checked Oct–Nov 2026","2026年10〜11月確認")}</span></div></div></div></section>
<section class="block"><div class="wrap"><h2>{T("Browse by art","種目から探す")} <span class="jp">武道</span></h2><p class="sub">{T("Each art has its own page with an explanation, beginner notes and every listing. Use the “Switch art” menu on any page to hop between them.","各種目に、解説・初心者向けの案内・全掲載をまとめたページがあります。どのページでも「種目を切り替え」から移動できます。")}</p><div class="arts-grid">{arts}</div></div></section>
<section class="block"><div class="wrap"><h2>{T("Browse by area","地域から探す")} <span class="jp">地域</span></h2><p class="sub">{T("Each tile is a municipality, placed roughly where it sits on the island. Darker means more listings.","各タイルは市町村で、おおよその位置に並べています。色が濃いほど掲載が多い地域です。")} <a href="{url("/map/")}">{T("Open the map →","地図を開く →")}</a></p>{tilemap(muni_counts)}</div></section>
{(f'<section class="block"><div class="wrap"><div class="callout info"><b>{T("Karate Day 2026:","2026年 空手の日：")}</b> {T("Shuri Castle demonstration on Sat 7 November and the mass demonstration on Kokusai-dori on Sun 8 November, 15:00–16:30.","11月7日（土）首里城で演武会、11月8日（日）15:00〜16:30 国際通りで記念演武祭。")} <a href="{url("/guides/karate-day-2026/")}">{T("Details and how to watch →","詳細と見学のコツ →")}</a></div></div></section>' if TODAY <= "2026-11-08" else "")}<section class="block"><div class="wrap"><h2>{T("Popular searches","よく探されている条件")}</h2><p class="sub">{T("Straight to the places people look for most.","よく探されている場所へ直接移動できます。")}</p><div class="pill-row">{landing_links(limit=10)} <a class="chip" href="{url("/english-friendly/")}">{T("English-friendly martial arts","英語対応の武道・格闘技")}</a> <a class="chip" href="{url("/visitors/")}">{T("Trial lessons & prices","体験レッスンと料金")}</a> <a class="chip" href="{url("/military-families/")}">{T("Near the US bases","米軍基地周辺")}</a> <a class="chip" href="{url("/kids/")}">{T("Kids' classes","子ども向け教室")}</a> {style_chips()}</div></div></section>
<section class="block"><div class="wrap two"><div><h2>{T("New to training here?","初めての方へ")}</h2><p>{T("Visiting for a week or settling in for years — our beginner guide covers how to ask for a trial in Japanese, etiquette, what to bring, and which places are used to English speakers.","数日の滞在でも長期の移住でも。体験の申し込み方、礼儀作法、持ち物、英語対応のある場所などを案内します。")}</p><p><a class="btn" href="{url("/start/")}">{T("Read the guide","ガイドを読む")}</a> <a class="btn secondary" href="{url("/find/?eng=1")}">{T("English-friendly places","英語対応あり")}</a></p></div>
<div><h2>{T("Know something we don't?","情報をお持ちですか？")}</h2><p>{T("Dojo move, close and change phone numbers. Every listing has a “Report a problem” link, and owners can claim, update or remove their entry.","道場の移転・閉鎖・電話番号の変更はよくあります。各掲載に「誤りを報告」リンクがあり、運営者ご本人は掲載の更新・削除もできます。")} <a href="{url("/about-data/")}">{T("How we check the data","確認方法")}</a> · <a href="{url("/sources/")}">{T("Sources","情報源")}</a></p><p><a class="btn secondary" href="{url("/suggest-edit/")}">{T("Suggest an edit","修正・追加を提案")}</a></p></div></div></section>'''
    page("/", T(f'{CFG["site_name"]} — Karate Dojo, BJJ & Gyms', f'{CFG["site_name_ja"]} — 道場・ジム・クラブを探す'),
         T(f'{n} karate, kobudo, judo, BJJ, MMA, boxing, kendo and other martial arts places in Okinawa, searchable by area and style.', f'沖縄の空手・古武道・柔道・BJJ・MMA・ボクシング・剣道など{n}か所を、地域と種目で検索。'), body, cur="home",
         jsonld={"@context":"https://schema.org","@type":"WebSite","name":CFG["site_name"],"alternateName":[CFG["site_name_ja"], "okinawamartialarts.com"],"url":CFG["base_url"],"inLanguage":["en","ja"]})

def build_arts_index():
    out = []
    for g in GROUPS:
        cards = "".join(art_card(d) for d in DISC.values() if d["group"] == g)
        out.append(f'<h2 class="region">{esc(T(g, GROUPS_JA[g]))}</h2><div class="arts-grid">{cards}</div>')
    rows = "".join(f'<tr><td><a href="{url("/arts/"+d["slug"]+"/")}">{esc(dname(d["slug"]))}</a></td><td lang="ja">{esc(d["ja"])}</td><td>{n_places(d["slug"])}</td><td>{sum(1 for r in by_disc[d["slug"]] if r["is_org"])}</td></tr>' for d in DISC.values())
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {T("Arts","種目")}</div><h1>{T("All arts","すべての種目")}</h1>
<p class="sub">{T("Places to train are counted separately from governing bodies. A place that teaches several arts is counted under each.","稽古場所と統括団体は別々に数えています。複数の種目を教える場所は、それぞれの種目で数えます。")}</p>{switcher("")}{"".join(out)}
<h2 class="region">{T("Counts at a glance","件数一覧")}</h2><table class="data"><thead><tr><th>{T("Art","種目")}</th><th>日本語</th><th>{T("Places to train","稽古場所")}</th><th>{T("Governing bodies","統括団体")}</th></tr></thead><tbody>{rows}</tbody></table></div>'''
    page("/arts/", T("All martial arts in Okinawa","沖縄の武道・格闘技の種目一覧"), T("Every martial art and combat sport we list in Okinawa, with counts.","掲載している全種目と件数。"), body, cur="arts")

FEE_RE = re.compile(r"/\s?month|monthly|per month|a month|月謝|月額|fees? per", re.I)
TRIAL_RE = re.compile(r"trial|drop-in|experience|observe|watch|体験|見学", re.I)
def _txt(r): return " ".join(r.get(f) or "" for f in ("visitors", "hours", "notes"))
def has_fees(r): return bool(FEE_RE.search(_txt(r)))
def has_kids(r): return any(r.get(f) and KIDS_RE.search(r[f]) for f in ("visitors", "hours", "notes"))
def has_trial(r): return bool(TRIAL_RE.search(r.get("visitors") or ""))
def _and(xs, ja=False):
    if ja: return "、".join(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
COMMON_ART = {"karate", "kobudo", "judo", "boxing", "kickboxing", "kendo,", "kendo", "aikido", "taekwondo", "sumo", "wrestling", "capoeira", "other"}
def low(e): return e[0].lower() + e[1:] if e.split()[0].lower() in COMMON_ART else e
def glance(rs, lead_en, lead_ja, by="muni"):
    """Short, data-built answer for the top of a list page (what an AI overview or a skimming reader needs)."""
    n = len(rs)
    if not n: return ""
    if by == "none" or n == 1:
        top_en = top_ja = ""
    elif by == "muni":
        mc = Counter(r["municipality"] for r in rs if r["municipality"])
        nm = lambda m: MUNI_SLUGS[m][0] if LANG == "ja" else MUNI_SLUGS[m][1].split(" (")[0]
        tops = mc.most_common(3)
        if len(mc) == 1 and n > 1: top_en, top_ja = f", all in {nm(tops[0][0])}", f"。すべて{nm(tops[0][0])}にあります"
        elif len(mc) > 1: top_en, top_ja = ", most of them in " + _and([f"{nm(m)} ({c})" for m, c in tops]), "。多いのは" + _and([f"{nm(m)}（{c}）" for m, c in tops], True) + "です"
        else: top_en = top_ja = ""
    else:
        dc = Counter(d for r in rs for d in r["disc"] if d in DISC)
        tops = dc.most_common(3)
        top_en = ", mostly " + _and([f"{low(DISC[d]['en'])} ({c})" for d, c in tops]) if tops else ""
        top_ja = "。種目は" + _and([f"{DISC[d]['ja']}（{c}）" for d, c in tops], True) + "など" if tops else ""
    eng = sum(1 for r in rs if r["eng_level"]); kids = sum(1 for r in rs if has_kids(r))
    fees = sum(1 for r in rs if has_fees(r)); trial = sum(1 for r in rs if has_trial(r))
    chk = sum(1 for r in rs if r["verification"] == "A")
    pe = [x for x in (f"{eng} {'is' if eng == 1 else 'are'} English-friendly or likely" if eng else "", f"{kids} {'runs' if kids == 1 else 'run'} kids' or junior classes" if kids else "",
                      f"{trial} mention{'s' if trial == 1 else ''} a trial, drop-in or visit" if trial else "", f"{fees} publish{'es' if fees == 1 else ''} monthly fees" if fees else "") if x]
    pj = [x for x in (f"英語対応（または可能性あり）{eng}か所" if eng else "", f"子ども・ジュニア向けクラス{kids}か所" if kids else "",
                      f"体験・見学の案内{trial}か所" if trial else "", f"月謝の公開{fees}か所" if fees else "") if x]
    en = f"<b>At a glance:</b> {lead_en}{top_en}." + (f" Of these, {_and(pe)}." if pe else "")
    ja = f"<b>概要：</b>{lead_ja}{top_ja}。" + ("うち" + "、".join(pj) + "。" if pj else "")
    en += f" {chk} {'was' if chk == 1 else 'were'} checked against the operator's own page in Oct–Nov 2026; the rest come from directories and the prefecture's dojo lists." if chk else " None has been checked against an operator's own page yet; details come from directories and the prefecture's dojo lists."
    ja += f"{chk}か所は2026年10〜11月に運営者の公式ページで確認済み、ほかはディレクトリや県の道場一覧の情報です。" if chk else "運営者の公式ページでの確認はまだで、ディレクトリや県の道場一覧の情報です。"
    if fees: en += f' Typical costs: <a href="{url("/guides/training-costs/")}">what training costs in Okinawa</a>.'; ja += f'費用の目安は<a href="{url("/guides/training-costs/")}">稽古の費用ガイド</a>へ。'
    return f'<div class="callout info glance">{T(en, ja)}</div>'

def build_art(d):
    s = d["slug"]; rs = by_disc[s]
    places = [r for r in rs if not r["is_org"]]; orgs = [r for r in rs if r["is_org"]]
    mc = Counter(r["municipality"] for r in places if r["municipality"])
    chk = Counter(r["verification"] for r in places)
    styles = Counter(style_txt(r) for r in places)
    top_styles = "".join(f"<tr><td>{esc(k)}</td><td>{v}</td></tr>" for k, v in styles.most_common(14))
    orgs_html = f'<h2 class="region">{T("Governing bodies & contacts","統括団体・連絡先")}</h2><div class="cards">{"".join(card(r) for r in orgs)}</div>' if orgs else ""
    nm = dname(s)
    land_links = landing_links(d=s, limit=14)
    sub = T(f'{len(places)} place{"s" if len(places)!=1 else ""} to train · {len(mc)} municipalit{"ies" if len(mc)!=1 else "y"} · {chk["A"]} checked Oct–Nov 2026', f'稽古場所 {len(places)}か所 · {len(mc)}市町村 · 2026年10〜11月確認 {chk["A"]}件')
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/arts/")}">{T("Arts","種目")}</a> › {esc(nm)}</div>
<span class="kanji" lang="ja">{esc(d["ja"])}</span><h1>{esc(T(d["en"]+" in Okinawa", "沖縄の"+d["ja"]))}</h1><p class="sub">{sub}</p>{glance(places, f"{len(places)} place{'s' if len(places) != 1 else ''} in Okinawa {'teach' if len(places) != 1 else 'teaches'} {low(d['en'])}", f"沖縄で{d['ja']}を稽古できる場所は{len(places)}か所")}{switcher(s)}{art_extra(s)}
{('<h2 class="region">'+T("Browse by area","地域別に見る")+'</h2><div class="pill-row">'+land_links+'</div>') if land_links else ""}
<div class="two"><div class="prose"><p>{esc(dtext(s,1))}</p><div class="callout info"><b>{T("For beginners:","初心者の方へ：")}</b> {esc(dtext(s,2))}</div>
<p><a class="btn" href="{url("/find/?art="+s)}">{T("Search & filter","検索・絞り込み")}</a> <a class="btn secondary" href="{url("/map/?art="+s)}">{T("See on map","地図で見る")}</a></p></div>
<div>{tilemap(mc, caption=T("places","件")) if mc else ""}</div></div>
{('<h2 class="region">'+T("Styles listed","掲載されている流派・スタイル")+'</h2><table class="data"><thead><tr><th>'+T("Style / affiliation","流派・スタイル")+'</th><th>'+T("Places","件数")+'</th></tr></thead><tbody>'+top_styles+'</tbody></table>') if len(styles)>1 else ""}
{grouped_cards(places)}{orgs_html}</div>'''
    page(f"/arts/{s}/", T(f'{d["en"]} in Okinawa — {len(places)} places to train', f'沖縄の{d["ja"]}｜道場・教室一覧（{len(places)}か所）'),
         trim(T(f'{dtext(s,0)} {len(places)} places to train across {len(mc)} municipalities, with addresses, phone numbers and English-support notes.', f'{dtext(s,0)} 稽古場所{len(places)}か所・{len(mc)}市町村。住所・電話・英語対応の情報つき。')), body, cur="arts",
         jsonld=itemlist(places, nm), crumbs=[(T("Home","ホーム"), "/"), (T("Arts","種目"), "/arts/"), (nm, None)])

def build_areas():
    muni_counts = Counter(r["municipality"] for r in PLACES if r["municipality"])
    unk = sum(1 for r in PLACES if not r["municipality"])
    lists = []
    for key, label in REGIONS:
        items = [(s, MUNI_SLUGS[s]) for s in muni_counts if MUNI_SLUGS[s][2] == key]
        if not items: continue
        lis = "".join(f'<tr><td><a href="{url("/areas/"+s+"/")}">{esc(v[0] if LANG=="ja" else v[1])}</a></td><td lang="ja">{esc(v[0])}</td><td>{muni_counts[s]}</td><td><div class="bar" style="width:{max(2,int(muni_counts[s]/max(muni_counts.values())*160))}px"></div></td></tr>' for s, v in sorted(items, key=lambda x: -muni_counts[x[0]]))
        lists.append(f'<h2 class="region">{esc(REGIONS_JA[key] if LANG=="ja" else label)}</h2><table class="data"><thead><tr><th>{T("Municipality","市町村")}</th><th>日本語</th><th>{T("Places","件数")}</th><th></th></tr></thead><tbody>{lis}</tbody></table>')
    unk_t = T(f'{unk} listing(s) have no location we could confirm yet.', f'{unk}件は、所在地をまだ確認できていません。') if unk else ""
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {T("Areas","地域")}</div><h1>{T("Browse by area","地域から探す")}</h1>
<p class="sub">{T("Counts are places we have listed, not every place that exists. Areas covered mostly by the 2019 roster (karate) will read higher than areas where only gyms are known.","件数は「掲載している数」であり、実在する数ではありません。2019年名簿（空手）が中心の地域は多く、ジムのみが分かっている地域は少なく見えます。")}</p>{tilemap(muni_counts)}
{"".join(lists)}{f'<p class="sub" style="margin-top:20px">{unk_t}</p>' if unk else ""}</div>'''
    page("/areas/", T("Martial arts in Okinawa by area","沖縄の武道・格闘技（地域別）"), T("Browse dojo, gyms and clubs by municipality across Okinawa.","市町村ごとに道場・ジム・クラブを探せます。"), body, cur="areas")

def _muni_centres():
    acc = defaultdict(list)
    for x in PLACES:
        if x["municipality"] and x["lat"] and x["lon"]: acc[x["municipality"]].append((float(x["lat"]), float(x["lon"])))
    return {m: (sum(a for a, _ in v) / len(v), sum(b for _, b in v) / len(v)) for m, v in acc.items()}
def nearby_areas_block(slug, n_here):
    cen = _muni_centres()
    cnt = Counter(x["municipality"] for x in PLACES if x["municipality"] and x["status"] != "closed" and not x["is_org"])
    nm = lambda m: MUNI_SLUGS[m][0] if LANG == "ja" else MUNI_SLUGS[m][1].split(" (")[0]
    if slug not in cen:
        same = [m for m in cnt if m != slug and m in MUNI_SLUGS and MUNI_SLUGS[m][2] == MUNI_SLUGS[slug][2]]
        chips = " ".join(f'<a class="chip" href="{url("/areas/" + m + "/")}">{esc(nm(m))} · {cnt[m]}</a>' for m in sorted(same, key=lambda m: -cnt[m]))
        return f'<h2 class="region">{T("Other areas in the region", "同じ地方のほかの地域")}</h2><div class="pill-row" style="margin:10px 0 18px">{chips}</div>' if chips else ""
    la, lo = cen[slug]
    near = sorted(((_km(la, lo, *cen[m]), m) for m in cen if m != slug and m in MUNI_SLUGS), key=lambda t: t[0])[:5]
    chips = " ".join(f'<a class="chip" href="{url("/areas/" + m + "/")}">{esc(nm(m))} · {cnt[m]}</a>' for d, m in ([t for t in near if t[0] <= 40] or near[:3]))
    out = f'<h2 class="region">{T("Nearby areas", "近くの地域")}</h2><div class="pill-row" style="margin:10px 0 18px">{chips}</div>' if chips else ""
    if n_here < 6:
        shown = lambda x: x["municipality"] != slug and x["status"] != "closed" and not x["is_org"] and (x["verification"] != "C" or CFG["index_roster_pages"]) and x["lat"] and x["lon"]
        ds = sorted(((_km(la, lo, float(x["lat"]), float(x["lon"])), x) for x in PLACES if shown(x)), key=lambda t: (t[0], t[1]["name_en"].lower()))
        ds = [t for t in ds if t[0] <= 25][:6]
        if ds:
            ex = lambda d, x: f'<p class="sub" style="margin:8px 0 0;font-size:.86rem">📏 {T(f"About {d:.0f} km away, in {nm(x['municipality'])}", f"約{d:.0f} km・{nm(x['municipality'])}")}</p>'
            out += f'<h2 class="region">{T("More places within reach", "近隣の稽古場所")}</h2><p class="sub" style="font-size:.85rem">{T("Straight-line distance from the middle of the area.", "地域の中心からの直線距離です。")}</p><div class="cards">{"".join(card(x, ex(d, x)) for d, x in ds)}</div>'
    return out

def build_area(slug):
    ja, en, region = MUNI_SLUGS[slug]
    rs = [r for r in ROWS if r["municipality"] == slug and r["status"] != "closed"]
    places = [r for r in rs if not r["is_org"]]
    dc = Counter(d for r in places for d in r["disc"])
    def pill(d, n):
        if (slug, d) in LAND: return f'<a class="chip" href="{url("/areas/"+slug+"/"+d+"/")}">{esc(dname(d))} · {n}</a>'
        return f'<a class="chip" href="{url("/find/?area="+slug+"&art="+d)}" rel="nofollow">{esc(dname(d))} · {n}</a>'
    pills = " ".join(pill(d, n) for d, n in dc.most_common() if d in DISC)
    ordered = sorted(rs, key=lambda r: (r["verification"], r["name_en"].lower()))
    nm = ja if LANG == "ja" else en
    note = AREA_NOTES.get(slug, ("", ""))[1 if LANG == "ja" else 0]
    chk = sum(1 for r in places if r["verification"] == "A")
    engn = sum(1 for r in places if r["eng_level"])
    facts = T(f'{len(places)} place{"s" if len(places)!=1 else ""} listed across {len(dc)} art{"s" if len(dc)!=1 else ""}; {chk} checked against the operator\'s own page in October–November 2026' + (f', {engn} English-friendly or likely' if engn else '') + '.',
              f'{len(places)}か所・{len(dc)}種目を掲載。うち{chk}件は2026年10〜11月に運営者の公式ページで確認済み' + (f'、英語対応（または可能性あり）{engn}件' if engn else '') + '。')
    intro = glance(places, f'{len(places)} place{"s" if len(places)!=1 else ""} to train in {en.split(" (")[0]} {"are" if len(places)!=1 else "is"} listed', f"{ja}の稽古場所は{len(places)}か所", by="art") + f'<div class="prose" style="margin:6px 0 14px">{"<p>"+esc(note)+"</p>" if note else ""}{guide_line()}</div>'
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/areas/")}">{T("Areas","地域")}</a> › {esc(nm)}</div>
<span class="kanji" lang="ja">{esc(ja)}</span><h1>{esc(T("Martial arts in "+en, ja+"の武道・格闘技"))}</h1><p class="sub">{T(f'{len(places)} place{"s" if len(places)!=1 else ""} listed · {len(dc)} art{"s" if len(dc)!=1 else ""}', f'{len(places)}か所掲載 · {len(dc)}種目')}</p>{intro}
<h2 class="region">{T("Browse by art","種目から探す")}</h2><div class="pill-row" style="margin:10px 0 18px">{pills}</div><h2 class="region">{T("All listings","すべての掲載")}</h2><div class="cards">{"".join(card(r) for r in ordered)}</div>{nearby_areas_block(slug, len(places))}</div>'''
    top = ", ".join(f"{dname(d)} ({n})" for d, n in dc.most_common(4) if d in DISC)
    page(f"/areas/{slug}/", T(f"Martial arts in {en.split(' (')[0]}, Okinawa — " + (f"{len(places)} dojo & gyms" if len(places) != 1 else "1 place to train"), f"{ja}の武道・格闘技｜道場・ジム・クラブ一覧（{len(places)}件）"),
         trim(T(f"{len(places)} dojo, gyms and clubs in {en.split(' (')[0]} ({ja}), Okinawa: {top}. Addresses, phone numbers and English-support notes.", f"{ja}の道場・ジム・クラブ{len(places)}件：{top}。住所・電話番号・英語対応の情報つき。")),
         body, cur="areas", jsonld=itemlist(ordered, nm), crumbs=[(T("Home","ホーム"), "/"), (T("Areas","地域"), "/areas/"), (nm, None)])

def row(k, v, raw=False):
    return f"<dt>{esc(k)}</dt><dd>{v if raw else esc(v)}</dd>" if v else ""

DUP_NAMES = Counter((x["name_en"], x["municipality"]) for x in ROWS)
DUP_CONTACT = Counter((x["name_en"], x["municipality"], x["contact"]) for x in ROWS)
def build_listing(r):
    chips = "".join(f'<a class="chip" href="{url("/arts/"+d+"/")}">{esc(dname(d))}</a>' for d in r["disc"] if d in DISC)
    web = r["website"] if r["website"].startswith("http") or not r["website"] else "https://" + r["website"]
    has_ll = bool(r["lat"] and r["lon"])
    gq = f'{r["lat"]},{r["lon"]}' if has_ll else (r["address_ja"] if r["municipality"] and r["address_ja"] else (r["name_ja"] + " 沖縄"))
    gmaps = ("https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(gq)) if (r["kind"] != "organization" or r["address_ja"]) else ""
    tel = f'<a href="tel:{esc("".join(c for c in r["phone"] if c.isdigit() or c=="+"))}">{esc(r["phone"])}</a>' if r["phone"] and r["phone"][0].isdigit() else r["phone"]
    eng = r["english"] if r["english"] != "unknown" else T("Not known — ask when you contact them", "不明（問い合わせ時に確認）")
    facts = "".join([
        row(T("Japanese name","日本語名"), r["name_ja"]) if LANG == "en" else row("名称（英語）", r["name_en"] if r["verification"] != "C" else ""),
        row(T("Style","流派・スタイル"), style_txt(r)), row(T("Type","種別"), r["kind"].capitalize() if LANG=="en" else KIND_JA.get(r["kind"], r["kind"])),
        row(T("Address (Japanese)","住所"), r["address_ja"]), row(T("Where (English)","所在地（英語）") if LANG=="en" else "所在地", r["address_en"] if LANG=="en" else (r["m_ja"] if not r["address_ja"] else "")),
        row(T("Phone","電話"), tel, raw=True),
        row(T("Website","ウェブサイト"), f'<a href="{esc(web)}" rel="noopener nofollow">{esc(r["website"])}</a>' if web else "", raw=True),
        row("SNS" if LANG=="ja" else "Social", f'<a href="{esc(r["social"])}" rel="noopener nofollow">{esc(r["social"])}</a>' if r["social"].startswith("http") else r["social"], raw=True),
        row(T("Email","メール"), f'<a href="mailto:{esc(r["email"])}">{esc(r["email"])}</a>' if r["email"] else "", raw=True),
        row(T("Hours / classes","稽古日時"), r["hours"]), row(T("Instructor / contact","指導者・連絡先"), r["contact"]), row(T("Visitors & trials","見学・体験"), r["visitors"]),
        row(T("English","英語対応"), eng), row(T("Also known as","別名"), r["aliases"]),
    ])
    srcs = ", ".join(f'<a href="{url("/sources/")}#{esc(s)}">{esc(SRC[s]["title"].split(" — ")[0][:60])}</a>' for s in r["srcs"] if s in SRC)
    verif_txt = f'{badge(r["verification"])} <span class="sub">{esc(vlabel(r["verification"])[1])}</span>'
    if r["status"] == "needs_check": verif_txt += T('<div class="callout"><b>Needs a check.</b> We could not fully confirm this listing — call or look at the operator\'s own page before travelling.</div>','<div class="callout"><b>要確認。</b>この掲載は十分に確認できていません。お出かけ前に電話か運営者のページでご確認ください。</div>')
    if r["verification"] == "C": verif_txt += T('<div class="callout"><b>Heads up:</b> this dojo comes from the 2019 prefectural roster and has not been re-checked. Phone numbers are often not published for traditional dojo — if you know them, please <a href="'+esc(issue_url(r))+'">tell us</a>.</div>','<div class="callout"><b>ご注意：</b>この道場は2019年の県内道場名簿の掲載で、再確認していません。伝統道場は電話番号が公開されていないことが多く、ご存じでしたら<a href="'+esc(issue_url(r))+'">お知らせください</a>。</div>')
    ld = None
    if r["verification"] in ("A", "B") and r["kind"] != "organization" and r["status"] not in ("closed", "moved"):
        ld = {"@context":"https://schema.org","@type":"SportsActivityLocation","name":primary_name(r),"alternateName":(r["name_ja"] if LANG == "en" else r["name_en"]) or None,"url":web or None,
              "telephone":r["phone"] if r["phone"][:1].isdigit() else None,"sameAs":[r["social"]] if r["social"].startswith("http") else None,
              "knowsLanguage":["ja", "en"] if r["eng_level"] == 1 else None,
              "address":{"@type":"PostalAddress","addressCountry":"JP","addressRegion":"Okinawa","addressLocality":r["m_en"] if r["municipality"] else None,"streetAddress":r["address_ja"] or None}}
        if has_ll: ld["geo"] = {"@type":"GeoCoordinates","latitude":float(r["lat"]),"longitude":float(r["lon"])}
        ld = {k: v for k, v in ld.items() if v}
        ld["address"] = {k: v for k, v in ld["address"].items() if v}
    first = r["disc"][0] if r["disc"] and r["disc"][0] in DISC else None
    sec = secondary_name(r)
    nt = f'<p>{esc(r["notes"])}</p>' if r["notes"] else ""
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {f'<a href="{url("/arts/"+first+"/")}">{esc(dname(first))}</a> › ' if first else ""}{f'<a href="{url("/areas/"+r["municipality"]+"/")}">{esc(mname(r["municipality"]).split(" (")[0])}</a> › ' if r["municipality"] in MUNI_SLUGS else ""}{esc(primary_name(r))}</div>
<div class="pill-row" style="margin-top:8px">{chips}{"<span class='chip'>"+T("Organization","団体")+"</span>" if r["is_org"] else ""}{eng_chips(r)}</div>
<h1>{esc(primary_name(r))}</h1>{f'<div lang="{T("ja","en")}" style="font-family:var(--jp);color:var(--muted);font-size:1.15rem">{esc(sec)}</div>' if sec else ""}
<div style="margin:14px 0">{verif_txt}</div>
<div class="two"><div><dl class="facts">{facts}</dl>{nt}
<p class="sub" style="font-size:.85rem">{T("Sources","情報源")}: {srcs or "—"} · {T("Source date","情報の時点")}: {esc(r["source_date"] or "—")} · {T("Last verified","最終確認")}: {esc(r["last_verified"] or T("not yet","未確認"))}{(" · "+esc(r["privacy_note"])) if r["privacy_note"] else ""}</p></div>
<div><div class="callout info"><b>{T("Something wrong or changed?","誤りや変更がありますか？")}</b><p style="margin:.4em 0">{T("Dojo close, move and change numbers. Two minutes of your time keeps this useful for the next person.","道場は閉鎖・移転・番号変更があります。数分のご協力が、次に探す人の助けになります。")}</p>
<p>{report_buttons(r)}</p>
<p style="font-size:.88rem;margin-bottom:0">{T("Run this place?","運営者の方は")} <a href="{esc(claim_mail(r))}">{T("Claim this listing","この掲載を確認する")}</a> · <a href="{url("/for-dojos/")}">{T("How it works","詳しく")}</a>.</p></div>
{f'<p><a class="btn secondary" href="{esc(gmaps)}" rel="noopener nofollow">{T("Open in Google Maps ↗","Googleマップで開く ↗")}</a> <a class="btn secondary" href="{url("/map/?id="+r["id"])}">{T("Show on our map","このサイトの地図で見る")}</a></p>' if gmaps else ""}
<p class="sub" style="font-size:.85rem">{T("We don't embed Google Maps or copy map-service data; the link opens a search in your own map app.","Googleマップの埋め込みや地図サービスのデータの複製は行いません。リンクは、お使いの地図アプリで検索を開きます。")}</p></div></div>{style_box(r)}{related_block(r)}</div>'''
    noindex = (r["verification"] == "C" and not CFG["index_roster_pages"])
    where = r["m_en"] if r["municipality"] else "Okinawa"
    art1 = dname(first) if first else ""
    core_en = r["name_en"].split(" — ")[0] if (r["style"] and " — " in r["name_en"] and r["style"].split(" (")[0].lower() in r["name_en"].split(" — ", 1)[1].lower()) else r["name_en"]
    tname = core_en
    if DUP_NAMES[(r["name_en"], r["municipality"])] > 1:
        c_en = instructor(r)[0]
        if c_en and DUP_CONTACT[(r["name_en"], r["municipality"], r["contact"])] == 1:
            sur = c_en.split()[-1]
            tname = core_en.replace(f"({sur} Sensei)", f"({c_en})") if f"({sur} Sensei)" in core_en else f"{core_en} ({c_en})"
        else:
            tname = f'{core_en} ({r["name_ja"].split(" ", 1)[-1]})'
    sty_short = r["style"].split(" (")[0] if (r["style"] and not r["style"].startswith(("Karate (", "Karate / ")) and len(r["style"]) <= 34) else ""
    label = (sty_short + (" karate" if first == "karate" and "karate" not in sty_short.lower() and sty_short.lower() not in ("kyokushin",) else "")) if sty_short else art1
    cands = [f'{tname} — {label} in {where}, Okinawa', f'{tname} — {label}, {where}', f'{tname} — {art1}, {where}', f'{tname} — {where}, Okinawa', f'{tname} — {where}', tname] if r["municipality"] else [f'{tname} — {label}, Okinawa', f'{tname} — Okinawa', tname]
    t_en = next((c for c in cands if len(c) <= 64 and " — ," not in c and not c.startswith(" ")), tname)
    if len(t_en) > 66: t_en = t_en[:63].rsplit(" ", 1)[0] + "…"
    pn = primary_name(r)
    def tja(nm):
        return [f'{nm} — {r["m_ja"]}の{art1}', f'{nm}（{r["m_ja"]}）', nm] if (art1 and r["municipality"]) else [f'{nm} — {r["m_ja"] or "沖縄"}', nm]
    short_pn = pn.split(" ", 1)[1] if (LANG == "ja" and " " in pn and len(pn) > 18) else pn
    t_ja = next((c for c in tja(pn) + tja(short_pn) if len(c) <= 34), tja(short_pn)[-1])
    gone = {"closed": ("Closed: ", "閉鎖：", ), "moved": ("Moved: ", "移転：")}.get(r["status"], ("", ""))
    teach_en, teach_ja = instructor(r)
    kids = any(r.get(f) and KIDS_RE.search(r[f]) for f in ("visitors", "hours", "notes"))
    fees = bool(re.search(r"/\s?month|monthly|per month|a month|月謝|月額|fees? per", " ".join(r[f] or "" for f in ("notes", "hours", "visitors")), re.I))
    sty_en = r["style"] if (r["style"] and len(r["style"]) <= 34 and not r["style"].startswith(("Karate (", "Karate / ")) and r["style"].split(" (")[0].lower() not in core_en.lower()) else ""
    kind_en = {"dojo": "dojo", "gym": "gym", "club": "club", "program": "programme"}.get(r["kind"], "")
    if sty_en: what_en = sty_en + (" karate" if first == "karate" and "karate" not in sty_en.lower() else "") + (" " + kind_en if kind_en else "")
    else: what_en = (art1 + " " + kind_en).strip() if art1 else kind_en
    bits_en = [f'{core_en}: {what_en} in {where}, Okinawa.' if what_en else f'{core_en} in {where}, Okinawa.']
    if teach_en: bits_en.append(f"Instructor: {teach_en}.")
    have = [x for x, ok in (("class times", bool(r["hours"])), ("fees", fees), ("visitor info", bool(r["visitors"]))) if ok]
    tm = re.search(r"(?:[Tt]rial|experience)[^.;]*?¥\s?([\d,]+)", r["visitors"] or "")
    if tm: bits_en.append(f"Trial ¥{tm.group(1)}.")
    if have: bits_en.append(cap(", ".join(have)) + " listed.")
    if kids: bits_en.append("Kids' classes.")
    if r["eng_level"] == 1: bits_en.append("English spoken.")
    elif r["eng_level"] == 2: bits_en.append("English likely.")
    if r["address_en"] and r["municipality"]: bits_en.append(trim(r["address_en"], 50) + ".")
    has_rel = bool(related_block(r))
    if has_rel and len(" ".join(bits_en)) < 110: bits_en.append("Map and nearby places to train.")
    navi = "okinawa-karate-navi" in (r["sources"] or "") and r["verification"] != "A"
    bits_en.append("Details from the prefecture's Okinawa Karate Navi." if navi else DESC_VERIF[r["verification"]][0])
    sty_ja = style_txt(r) if (r["style"] and not r["style"].startswith(("Karate (", "Karate / ")) and style_txt(r).split("（")[0] not in primary_name(r) and re.search(r"[぀-ヿ一-鿿]", style_txt(r))) else ""
    sty_ja = sty_ja.split("（")[0]
    kind_ja = KIND_JA.get(r["kind"], "") if r["kind"] != "organization" else ""
    head_ja = f'{r["m_ja"]}の' if r["m_ja"] else "沖縄の"
    if sty_ja: head_ja += sty_ja + "の" + (kind_ja or "")
    elif art1: head_ja += art1 + (kind_ja if kind_ja == "道場" else ("の" + kind_ja if kind_ja else ""))
    else: head_ja += kind_ja
    head_ja = head_ja.rstrip("の")
    bits_ja = [f'{head_ja}「{primary_name(r)}」。']
    if teach_ja: bits_ja.append(f"指導：{teach_ja}。")
    have_ja = [x for x, ok in (("稽古日時", bool(r["hours"])), ("月謝", fees), ("見学・体験", bool(r["visitors"]))) if ok]
    if tm: bits_ja.append(f"体験{tm.group(1)}円。")
    if have_ja: bits_ja.append("・".join(have_ja) + "の情報あり。")
    if kids: bits_ja.append("子ども向けクラスあり。")
    if r["eng_level"] == 1: bits_ja.append("英語対応あり。")
    elif r["eng_level"] == 2: bits_ja.append("英語対応の可能性あり。")
    if r["address_ja"]: bits_ja.append(r["address_ja"] + "。")
    if has_rel and len("".join(bits_ja)) < 60: bits_ja.append("地図と周辺の道場・ジムも掲載。")
    bits_ja.append("沖縄空手ナビ掲載情報より。" if navi else DESC_VERIF[r["verification"]][1])
    page(f'/l/{r["id"]}/', T(t_en, t_ja), trim(gone[1 if LANG == "ja" else 0] + T(" ".join(bits_en), "".join(bits_ja)), 158 if LANG == "en" else 120), body, cur="", noindex=noindex, jsonld=ld,
         crumbs=[(T("Home","ホーム"), "/")] + ([(dname(first), f"/arts/{first}/")] if first else []) + ([(mname(r["municipality"]).split(" (")[0], f"/areas/{r['municipality']}/")] if r["municipality"] in MUNI_SLUGS else []) + [(primary_name(r), None)])

DESC_VERIF = {"A": ("Checked Oct–Nov 2026.", "2026年10〜11月確認済み。"), "B": ("Not yet confirmed with the operator.", "運営者への確認前の情報です。"),
              "C": ("From the 2019 prefectural dojo roster.", "2019年の県道場名簿より。"), "D": ("Older report; may have changed.", "古い情報のため変更の可能性あり。")}
def instructor(r):
    c = (r["contact"] or "").strip()
    if not c or "/" in c or re.search(r"\d|@|chief|instructor|owner|staff|tel", c, re.I): return "", ""
    m = re.match(r"^([A-Za-z][A-Za-z .'-]+?) \(([^\x00-\x7f][^)]*)\)$", c)
    if m: return m.group(1), m.group(2).replace(" ", "")
    m = re.match(r"^([^\x00-\x7f][^(]*?) \(([A-Za-z][^)]*)\)$", c)
    if m: return m.group(2), m.group(1).replace(" ", "")
    if re.fullmatch(r"[^\x00-\x7f\s]+(?: [^\x00-\x7f\s]+)?", c): return "", c.replace(" ", "")
    if re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", c) and len(c) < 30: return c, ""
    return "", ""

def style_box(r):
    hits = [x for x in STYLES if r["style"] and re.search(x[1], r["style"], re.I) and len(STYLE_PLACES[x[0]]) >= STYLE_MIN]
    hits = sorted(hits, key=lambda x: x[0] in STYLE_PARENT.values())[:2]
    out = ""
    for x in hits:
        slug, pat, en, ja, d_en, d_ja = x[:6]
        desc = d_ja if LANG == "ja" else d_en
        out += f'<div class="callout info" style="margin-top:18px"><b>{esc(T("About " + en, ja + "とは"))}</b><p style="margin:.4em 0">{esc(desc)}</p><p style="margin:0"><a href="{url("/styles/" + slug + "/")}">{esc(T(f"All {len(STYLE_PLACES[slug])} {en} dojo in Okinawa →", f"沖縄の{ja}の道場{len(STYLE_PLACES[slug])}件 →"))}</a> · <a href="{url("/guides/okinawan-karate-styles/")}">{T("Styles explained", "流派ガイド")}</a></p></div>'
    return out

def related_block(r):
    shown = lambda x: x["id"] != r["id"] and (x["verification"] != "C" or CFG["index_roster_pages"])
    mine = set(r["disc"])
    if r["lat"] and r["lon"] and r.get("geo_precision") == "block":
        la, lo = float(r["lat"]), float(r["lon"])
        ds = sorted(((_km(la, lo, float(x["lat"]), float(x["lon"])), x) for x in PLACES if shown(x) and x["lat"] and x["lon"] and x.get("geo_precision") == "block"), key=lambda t: (t[0], t[1]["name_en"].lower()))
        ds = [t for t in ds if t[0] <= 10]
        same = [t for t in ds if mine & set(t[1]["disc"])][:4]
        other = [t for t in ds if t not in same][:6 - len(same)]
        pick = sorted(same + other, key=lambda t: t[0])
        if pick:
            def ex(d):
                txt = T(f"About {d:.1f} km away (straight line)", f"直線で約{d:.1f} km") if d >= 0.1 else T("Less than 0.1 km away", "0.1 km未満")
                return f'<p class="sub" style="margin:8px 0 0;font-size:.86rem">📏 {txt}</p>'
            more = ""
            first = r["disc"][0] if r["disc"] and r["disc"][0] in DISC else None
            if first and r["municipality"] and (r["municipality"], first) in LAND:
                nm_a = MUNI_SLUGS[r["municipality"]][0] if LANG == "ja" else MUNI_SLUGS[r["municipality"]][1].split(" (")[0]
                more = f'<p><a href="{url("/areas/" + r["municipality"] + "/" + first + "/")}">{esc(T(f"All {cap(noun(first))} in {nm_a} →", f"{nm_a}の{noun(first)}一覧 →"))}</a></p>'
            note = T("Distances are measured between map positions; positions for roster dojo are rounded to about 100 m.", "距離は地図上の位置どうしの直線距離です。名簿の道場の位置は約100 mに丸めています。")
            return f'<h2 class="region">{T("Nearby places to train", "近くの稽古場所")}</h2><p class="sub" style="font-size:.85rem">{note}</p><div class="cards">{"".join(card(x, ex(d)) for d, x in pick)}</div>{more}'
    pool = sorted([x for x in PLACES if shown(x)], key=lambda x: (x["verification"], x["name_en"].lower()))
    same = [x for x in pool if r["municipality"] and x["municipality"] == r["municipality"]]
    a1 = [x for x in same if mine & set(x["disc"])]
    a2 = [x for x in same if x not in a1]
    a3 = [x for x in pool if x not in same and (mine & set(x["disc"])) and r["region"] and x["region"] == r["region"]]
    out = (a1 + a2 + a3)[:6]
    if not out: return ""
    head = T("More places to train nearby", "近くの稽古場所") if r["municipality"] else T("Other places to train", "ほかの稽古場所")
    return f'<h2 class="region">{head}</h2><div class="cards">{"".join(card(x) for x in out)}</div>'

def data_blob():
    ui = T({"places":"places","place":"place","none":"No matches. Try removing a filter — many small dojo are listed in Japanese only, so a Japanese place name (e.g. 那覇) can help.","more":"Show more","website":"Website ↗","noloc":"Location not listed","km":"km","org":"Organization","nocoord":"Distance needs coordinates — only places with a map position are ranked.","locating":"Finding your location…","denied":"Couldn’t get your location (permission denied or unavailable)."},
           {"places":"件","place":"件","none":"該当なし。絞り込みを外してみてください。小規模な道場は日本語表記のみのことが多く、地名（例：那覇）で探すと見つかる場合があります。","more":"さらに表示","website":"ウェブサイト ↗","noloc":"所在地未掲載","km":"km","org":"団体","nocoord":"距離順は、地図上の位置が分かる場所のみが対象です。","locating":"現在地を取得中…","denied":"現在地を取得できませんでした（許可がない、または利用できません）。"})
    ui = dict(ui); ui.update(T({"eng":"English","engl":"English (likely)"},{"eng":"英語OK","engl":"英語可の可能性"}))
    locs = []
    for r in ROWS:
        if r["status"] == "closed": continue
        locs.append({"id": r["id"], "n": primary_name(r), "j": secondary_name(r), "a": loc_text(r), "aj": r["address_ja"], "m": r["municipality"], "m_en": r["m_en"] if LANG=="en" else r["m_ja"],
                     "d": r["disc"], "k": r["kind"], "v": r["verification"], "p": r["phone"], "w": (r["website"] if r["website"].startswith("http") or not r["website"] else "https://"+r["website"]),
                     "c": r["contact"], "s": style_txt(r), "al": r["aliases"], "e": r["eng_level"], "r": list(r["rating"]) if r["rating"] else None,
                     "la": float(r["lat"]) if r["lat"] else None, "lo": float(r["lon"]) if r["lon"] else None, "ne": r["name_en"] if LANG=="ja" else r["name_ja"]})
    return {"base": BASE, "pfx": "/ja" if LANG == "ja" else "", "disc": {k: dname(k) for k in DISC}, "verif": {k: list(vlabel(k)) for k in "ABCD"}, "ui": ui, "locations": locs}

def build_find():
    art_opts = "".join(f'<option value="{d["slug"]}">{esc(dname(d["slug"]))} ({n_places(d["slug"])})</option>' for d in DISC.values() if by_disc[d["slug"]])
    mc = Counter(r["municipality"] for r in ROWS if r["municipality"] and r["status"] != "closed")
    area_opts = "".join(f'<option value="{s}">{esc(mname(s))} ({mc[s]})</option>' for s in sorted(mc, key=lambda s: MUNI_SLUGS[s][1]))
    ver_opts = "".join(f'<option value="{k}">{esc(vlabel(k)[0])}</option>' for k in "ABCD") + f'<option value="AB">{T("Checked or listed (A + B)","確認済み＋掲載あり（A・B）")}</option>'
    fn = "data_ja.js" if LANG == "ja" else "data.js"
    write("assets/" + fn, "window.DIR=" + json.dumps(data_blob(), ensure_ascii=False, separators=(",", ":")) + ";")
    body = f'''<div class="wrap pagehead" id="find-app"><h1>{T("Search all places","すべての場所を検索")}</h1><p class="sub">{T("Filter by art, area, language and how recently we checked. Japanese or English words both work.","種目・地域・英語対応・確認の新しさで絞り込めます。日本語でも英語でも検索できます。")}</p>
<form class="filters" onsubmit="return false" role="search"><div style="grid-column:1/-1"><label for="f-q">{T("Search","検索")}</label><input id="f-q" type="search" placeholder="{T("Name, instructor, district, style…","名称・指導者・地区・流派…")}" autocomplete="off"></div>
<div><label for="f-art">{T("Art","種目")}</label><select id="f-art"><option value="">{T("Any art","すべて")}</option>{art_opts}</select></div>
<div><label for="f-area">{T("Area","地域")}</label><select id="f-area"><option value="">{T("Anywhere","すべて")}</option>{area_opts}</select></div>
<div><label for="f-ver">{T("Verification","確認状況")}</label><select id="f-ver"><option value="">{T("Any","すべて")}</option>{ver_opts}</select></div>
<div style="display:flex;flex-direction:column;justify-content:end;gap:6px"><label><input type="checkbox" id="f-eng" style="width:auto;min-height:0"> {T("English-friendly only","英語対応のみ")}</label><label><input type="checkbox" id="f-org" style="width:auto;min-height:0"> {T("Include governing bodies","統括団体を含む")}</label></div>
<div style="display:flex;align-items:end;gap:8px"><button type="button" id="f-near" class="btn secondary">{T("📍 Nearest to me","📍 現在地から近い順")}</button><button type="button" id="f-reset" class="btn secondary">{T("Reset","リセット")}</button></div></form>
<div class="results-bar"><b id="f-count" aria-live="polite"></b><span id="f-msg" class="sub" style="margin:0"></span></div><div id="f-out" class="cards"><noscript><p>{T("Search needs JavaScript. You can still browse by art or by area.","検索にはJavaScriptが必要です。種目別・地域別のページからも探せます。")}</p></noscript></div>
<p style="text-align:center"><button type="button" id="f-more" class="btn secondary" hidden>{T("Show more","さらに表示")}</button></p></div>'''
    page("/find/", T("Search martial arts places in Okinawa","沖縄の武道・格闘技を検索"), T("Search dojo, gyms and clubs in Okinawa by name, style, area and language.","名称・流派・地域・言語で、沖縄の道場・ジム・クラブを検索。"), body, cur="find", scripts=f'<script src="{url("/assets/"+fn)}"></script>')

def build_map():
    n = sum(1 for r in ROWS if r["lat"] and r["lon"] and r["status"] != "closed")
    fn = "data_ja.js" if LANG == "ja" else "data.js"
    art_opts = "".join(f'<option value="{d["slug"]}">{esc(dname(d["slug"]))}</option>' for d in DISC.values() if by_disc[d["slug"]])
    empty = "" if n else f'<div class="callout"><b>{T("Map positions are being added.","地図上の位置は順次追加中です。")}</b> {T("Until then, use search or browse by area.","それまでは検索や地域別ページをご利用ください。")}</div>'
    body = f'''<div class="wrap pagehead"><h1>{T("Map","地図")}</h1><p class="sub">{T(f"{n} places with a map position. Pins for 2019-roster dojo are approximate (rounded to about 100 m) to protect private homes.",f"地図上の位置がある場所：{n}件。2019年名簿の道場は、個人宅保護のため約100 mに丸めた概略位置です。")}</p>{empty}
<div class="switcher"><label for="m-art"><b>{T("Art","種目")}</b></label><select id="m-art"><option value="">{T("All arts","すべて")}</option>{art_opts}</select>
<button type="button" id="m-near" class="btn secondary">{T("📍 Near me","📍 現在地")}</button><span id="m-count" class="sub" style="margin:0"></span></div>
<div id="map" role="region" aria-label="{T("Map of listings","掲載地図")}" style="height:min(70vh,640px);border-radius:12px;border:1px solid var(--line)"></div>
<p class="sub" style="font-size:.8rem">{T("Map © OpenStreetMap contributors.","地図 © OpenStreetMap contributors")}</p></div>'''
    leaf_css = '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">'
    scripts = f'<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script><script src="{url("/assets/"+fn)}"></script><script src="{url("/assets/map.js")}"></script>'
    page("/map/", T("Map of martial arts places in Okinawa","沖縄の武道・格闘技 地図"), T("See dojo, gyms and clubs on a map of Okinawa and find the nearest to you.","沖縄の道場・ジム・クラブを地図で確認し、近くの場所を探せます。"), body, cur="map", extra_head=leaf_css, scripts=scripts)

# ---------------------------------------------------------------- long-form pages (EN + JA)
def build_start():
    if LANG == "ja":
        ph = [("見学をしたいのですが。","見学を申し込む"),("体験はできますか？","体験の可否を尋ねる"),("初心者ですが、大丈夫ですか？","初心者であることを伝える"),("英語は話せますか？","英語対応を尋ねる"),("月謝と入会金はいくらですか？","料金を尋ねる"),("道着は必要ですか？","服装・用具を尋ねる"),("子供も参加できますか？","子どもの参加を尋ねる"),("次の稽古はいつですか？","次の稽古日を尋ねる")]
        phr = "".join(f'<div class="phrase"><div class="j" lang="ja">{a}</div><div class="e">{b}</div></div>' for a, b in ph)
        body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">ホーム</a> › 初めての方へ</div><h1>沖縄で武道を始める（続ける）ために</h1>
<p class="sub">観光客・新しく住み始めた方・再開したい方のための実用ガイドです。</p>
<h2>1. 種目を選ぶ</h2><p>空手発祥の地・沖縄には<a href="{url("/arts/karate/")}">空手</a>・<a href="{url("/arts/kobudo/")}">古武道</a>が数多くありますが、<a href="{url("/arts/bjj/")}">BJJ</a>・<a href="{url("/arts/boxing/")}">ボクシング</a>・<a href="{url("/arts/kickboxing/")}">ムエタイ</a>・<a href="{url("/arts/mma/")}">MMA</a>・<a href="{url("/arts/judo/")}">柔道</a>・<a href="{url("/arts/kendo/")}">剣道</a>・<a href="{url("/arts/aikido/")}">合気道</a>なども楽しめます。民間ジム（BJJ・キック・MMA）は入りやすく、伝統的な空手道場は小規模で紹介制のことも多く、ゆっくり関係を築く姿勢が大切です。</p>
<h2>2. 場所を選ぶ</h2><p><a href="{url("/areas/")}">地域別ページ</a>や<a href="{url("/map/")}">地図</a>を使い、英語で案内してほしい場合は<a href="{url("/find/?eng=1")}">英語対応あり</a>で絞り込めます。確認バッジも見てください。緑の「確認済み」は最近確認した情報、灰色の「2019年名簿」は、まず電話で確認をおすすめするという意味です。</p>
<h2>3. 連絡する</h2><ol class="steps"><li><b>電話・LINE・インスタグラム。</b>沖縄の道場は、メールより電話やDMのほうが返事が早いことがよくあります。夜の時間帯がおすすめです。</li>
<li><b>まず見学（けんがく）を。</b>見学は普通のことで、失礼ではありません。指導の雰囲気や年齢層を確認できます。</li>
<li><b>体験（たいけん）の可否を尋ねる。</b>無料や割引の体験を設けるジムは多く、伝統道場は次の稽古にそのまま参加を勧められることもあります。</li>
<li><b>実用面の確認：</b>月謝・入会金・服装・スポーツ保険・英語での指導の有無。</li></ol>
<h2>問い合わせで使う表現</h2><div>{phr}</div>
<h2>礼儀作法の基本</h2><ul><li>10〜15分前に到着し、道場の出入りでは一礼し、周りに合わせます。</li><li>指導者は「先生」と呼び、立つ位置は指示に従います。</li><li>道場では素足（または指定の履物）。爪は短く、道着は清潔に。</li><li>写真・動画は事前に許可を得ます（先生の許可があるときのみ可とする道場もあります）。</li><li>タトゥー：民間ジムや公共施設で扱いが異なります。事前に確認を。</li></ul>
<h2>米軍関係の方・観光客の方へ</h2><p>短期滞在の方は、ドロップインや無料体験週間を案内しているジムが便利です。基地内の<a href="{url("/l/mccs-martial-arts/")}">MCCS武道プログラム</a>は基地への入場許可が必要です。</p>
<h2>お子さん・ご家族へ</h2><p>剣道・柔道・空手・極真・相撲は少年向けの活動が盛んで、夜間や週末に学校の体育館で開かれることが多いです。見学できるかを尋ねましょう。</p>
<div class="callout info">掲載されていない良い道場をご存じですか？<a href="{url("/suggest-edit/")}">教えてください</a>。</div></div>'''
        page("/start/", "初めての方へ — 沖縄で武道を始めるガイド", "道場・ジムの探し方、連絡の仕方、礼儀作法、聞くべきこと。", body, cur="start"); return
    ph = [("見学をしたいのですが。","Kengaku o shitai no desu ga.","I'd like to come and watch a class."),
          ("体験はできますか？","Taiken wa dekimasu ka?","Can I try a class?"),
          ("初心者ですが、大丈夫ですか？","Shoshinsha desu ga, daijōbu desu ka?","I'm a beginner — is that okay?"),
          ("英語は話せますか？","Eigo wa hanasemasu ka?","Do you speak English?"),
          ("料金はいくらですか？","Ryōkin wa ikura desu ka?","How much does it cost?"),
          ("道着は必要ですか？","Dōgi wa hitsuyō desu ka?","Do I need a uniform?"),
          ("子供も参加できますか？","Kodomo mo sanka dekimasu ka?","Can my child join?"),
          ("次の稽古はいつですか？","Tsugi no keiko wa itsu desu ka?","When is the next class?")]
    phr = "".join(f'<div class="phrase"><div class="j" lang="ja">{a}</div><div class="r">{b}</div><div class="e">{c}</div></div>' for a, b, c in ph)
    body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">Home</a> › New to training?</div><h1>Starting (or continuing) training in Okinawa</h1>
<p class="sub">A practical guide for visitors, new residents and returning students.</p>
<h2>1. Pick what you want</h2><p>Okinawa is the birthplace of karate, so <a href="{url("/arts/karate/")}">karate</a> and <a href="{url("/arts/kobudo/")}">kobudo</a> are everywhere — but you will also find <a href="{url("/arts/bjj/")}">BJJ</a>, <a href="{url("/arts/boxing/")}">boxing</a>, <a href="{url("/arts/kickboxing/")}">Muay Thai</a>, <a href="{url("/arts/mma/")}">MMA</a>, <a href="{url("/arts/judo/")}">judo</a>, <a href="{url("/arts/kendo/")}">kendo</a>, <a href="{url("/arts/aikido/")}">aikido</a> and more. Commercial gyms (BJJ, kickboxing, MMA) are usually easiest to join. Traditional karate dojo are often small, introduced by word of mouth, and reward patience.</p>
<h2>2. Choose where</h2><p>Use <a href="{url("/areas/")}">the area map</a> or <a href="{url("/map/")}">the map</a> and filter by <a href="{url("/find/?eng=1")}">English-friendly</a> if you don't speak Japanese. Check the verification badge — a green “Checked” label means we confirmed details recently; a grey “2019 roster” label means call first.</p>
<h2>3. Make contact</h2><ol class="steps"><li><b>Phone, LINE or Instagram.</b> Many Okinawan dojo answer a phone call or a direct message more reliably than email. Evenings are best.</li>
<li><b>Ask to observe first (見学).</b> It's normal and polite. You'll see the teaching style, the age mix and whether it suits you.</li>
<li><b>Ask about a trial (体験).</b> Many gyms offer a free or discounted first class or week. Traditional dojo may simply invite you to join the next session.</li>
<li><b>Ask the practical questions:</b> fees (月謝 monthly fee, 入会金 joining fee), what to wear, insurance (スポーツ保険), whether classes are in English.</li></ol>
<h2>Useful phrases</h2><div>{phr}</div><p class="sub">Romanization is simplified. A native speaker (a friend, hotel staff, or a translation app) can help you check a message before you send it.</p>
<h2>Etiquette basics</h2><ul><li>Arrive 10–15 minutes early. Bow when entering and leaving the training space (一礼, <i>ichirei</i>) and follow what others do.</li><li>Call the teacher <i>sensei</i>. Wait to be told where to stand.</li><li>Shoes off in the dojo; keep nails short and uniform clean.</li><li>Ask before taking photos or video — some dojo allow photos only with the sensei's permission.</li><li>Tattoos: private gyms and public facilities vary. Ask in advance.</li></ul>
<h2>Visitors and military families</h2><p>Short-stay visitors: choose gyms that advertise drop-in rates or a free trial week. The US-military community has a large <a href="{url("/l/mccs-martial-arts/")}">MCCS martial arts program</a> on base, and several off-base BJJ and kickboxing gyms are used to English speakers. On-base classes need installation access; check each listing.</p>
<h2>Kids and families</h2><p>Kendo, judo, karate, Kyokushin and sumo clubs run strong youth programmes — often in school gyms in the evening or at weekends. Look for “youth” classes on the listing and ask whether parents can watch.</p>
<h2>Things that surprise newcomers</h2><ul><li>Class times are often listed as images or on social media; confirm by message.</li><li>Many traditional dojo have no website and no fixed monthly fee system — ask the sensei.</li><li>Schedules shift around school and public holidays (Obon, New Year, Golden Week).</li></ul>
<div class="callout info">Found a great beginner-friendly place that isn't listed? <a href="{url("/suggest-edit/")}">Tell us</a>.</div></div>'''
    page("/start/", "New to martial arts in Okinawa? A beginner's guide", "How to find, contact and join a dojo or gym in Okinawa — phrases in Japanese, etiquette and what to ask.", body, cur="start")

def build_about():
    vc = Counter(r["verification"] for r in ROWS if not r["is_org"]); tot = sum(vc.values())
    rowsv = "".join(f'<tr><td>{badge(k)}</td><td>{esc(vlabel(k)[1])}</td><td>{vc[k]}</td></tr>' for k in "ABCD")
    pstat = Counter(r["status"] for r in ROWS)
    nmap = sum(1 for r in ROWS if r["lat"])
    if LANG == "ja":
        body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">ホーム</a> › データについて</div><h1>データについて</h1>
<p class="sub">何が載っているか、どう集めたか、どれくらい確かか、どう最新に保つか。</p>
<div class="callout"><b>最初にお読みください。</b>これは最善を尽くした案内であり、公式の登録簿ではありません。{tot}か所のうち{vc["C"]}か所は2019年の県内道場名簿に基づき、再確認していません。{vc["A"]}か所は2026年10〜11月に最新の公式ページで確認しました。お出かけ前に必ず電話かメッセージで確認してください。</div>
<h2>確認ラベル</h2><table class="data"><thead><tr><th>ラベル</th><th>意味</th><th>件数</th></tr></thead><tbody>{rowsv}</tbody></table>
<h2>私たちが行っていること</h2><ol class="steps"><li><b>収集。</b>公式名簿・連盟の一覧から始め、運営者の公式サイト、ディレクトリ（手がかりとしてのみ）、利用者からの情報で追加します。</li>
<li><b>確認。</b>運営者または連盟の最新ページと照合し、可能なら電話等で確認し、日付を記録します。</li>
<li><b>表示。</b>すべての掲載に確認レベルと最終確認日を表示します。未確認の情報を黙って格上げすることはありません。</li>
<li><b>定期的な再確認。</b>毎月、再確認期限（確認済み6か月、その他12か月、情報のみ3か月）を過ぎた掲載とリンク切れの一覧を自動作成します。</li>
<li><b>迅速な修正。</b>訪問者・運営者からの報告は公開の一覧に入ります。閉鎖した場所は「閉鎖」として1年間保持します。</li></ol>
<h2>件数の意味</h2><p>件数は「掲載している数」で、全数調査ではありません。「稽古場所」には統括団体を含みません。複数の種目を教える場所は、種目ごとに数えるため、種目別の合計は場所の総数より多くなります。</p>
<h2>名称・翻訳・住所</h2><ul><li>日本語は公表されているとおりに表示します。名簿の空手道場の英語名は、指導者の姓＋流派による説明的な名称で、道場名の読みを推測してはいません。</li><li>指導者名の英字表記は名簿のふりがなに基づく概略です。</li><li>名簿の私的な道場の住所は番地レベルで表示し、建物名・部屋番号は除いています。</li><li>地図の座標（{nmap}件）は公的な住所検索（国土地理院）で付与し、名簿のみの道場は約100 mに丸めています。Googleマップは埋め込まず、リンクのみです。</li></ul>
<h2>既知の不足</h2><ul><li>合気道は一覧に基づく情報で、個別の再確認はしていません。多くの伝統空手道場は電話・時間・ウェブサイトが公開されていません。</li><li>公式ページの稽古時間が画像の場合、自動では読み取れていません。</li><li>自動アクセスを禁じているジムのサイトは確認できていないため、他の情報源に基づき、その旨を表示しています。</li></ul>
<h2>データの再利用</h2><p>全データは<a href="{url("/data/locations.csv")}">locations.csv</a>で公開しています（{esc(CFG["data_license"])}）。出典としてこのサイトを明記し、「最終確認」列を保持してください。</p>
<h2>運営について</h2><p>有志による運営です。<a href="{url("/suggest-edit/")}">修正の提案</a>・<a href="{url("/for-dojos/")}">運営者の方へ</a>をご覧ください。</p></div>'''
        page("/about-data/", "データについて — 方法と確認", "沖縄の武道・格闘技ディレクトリの作成・確認・更新の方法。", body, cur="about"); return
    body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">Home</a> › About this data</div><h1>About this data</h1>
<p class="sub">What is here, how it was gathered, how confident we are, and how it stays current.</p>
<div class="callout"><b>Read this first.</b> This is a best-effort directory, not an official register. {vc["C"]} of {tot} places come from a 2019 prefectural roster and have not been re-checked; {vc["A"]} were checked against a current official page in October–November 2026. Always confirm by phone or message before travelling.</div>
<h2>How we rate every listing</h2><table class="data"><thead><tr><th>Label</th><th>Meaning</th><th>Places now</th></tr></thead><tbody>{rowsv}</tbody></table>
<h2>What we do</h2><ol class="steps"><li><b>Collect.</b> Start from official rosters and federation lists, then add gyms and clubs found through operators' own websites, directories (as leads only) and community reports.</li>
<li><b>Verify.</b> Compare each listing with the operator's or federation's own current page. Where possible, confirm with a call or message. Record the date.</li>
<li><b>Label.</b> Every listing shows its verification level and last-checked date. Unconfirmed items are labelled, never silently promoted.</li>
<li><b>Re-check on a schedule.</b> A monthly automated report lists entries older than their re-check window (checked: 6 months; others: 12 months; leads: 3 months) and dead website links.</li>
<li><b>Fix quickly.</b> Reports from visitors and owners go into a public queue. Closed places are marked closed and kept for a year so people searching old names find the answer.</li></ol>
<h2>Counts and what they mean</h2><p>The counts on the home, art and area pages are numbers of <em>listed</em> places, not a census. An art or area with few listings may simply be under-researched. “Places” excludes governing bodies; a place that teaches several arts is counted under each, so art totals add up to more than the number of places.</p>
<h2>Names, translations, addresses and map positions</h2><ul><li>Japanese is shown as published. English names for karate dojo from the roster are descriptive (instructor surname + style); we do not guess at readings of dojo names.</li><li>Instructor names are romanised from the roster's furigana (kana readings); treat spellings as approximate.</li><li>Addresses for private dojo from the roster are shown at block level; apartment names and room numbers are removed.</li><li>Map positions ({nmap} places so far) come from the Japanese government's public address-search service (GSI); roster-only dojo are rounded to about 100 m. We link out to Google Maps rather than embedding it.</li></ul>
<h2>Known gaps</h2><ul><li>Aikido and Shorinji Kempo come from federation directories, not individually re-checked; most traditional karate dojo have no published phone, hours or website.</li><li>Class times on several official pages are images and could not be read automatically.</li><li>Some gym websites forbid automated access; those gyms are listed from other sources and labelled accordingly.</li></ul>
<h2>Data you can reuse</h2><p>The full list is in <a href="{url("/data/locations.csv")}">locations.csv</a> ({esc(CFG["data_license"])}). Please credit this site and keep the “last verified” column.</p>
<h2>Who maintains this</h2><p>This is a volunteer project. See <a href="{url("/suggest-edit/")}">Suggest an edit</a> or <a href="{url("/for-dojos/")}">For dojo owners</a>. Status of all rows: {", ".join(f"{STATUS.get(k,k)} {v}" for k, v in pstat.most_common())}.</p></div>'''
    page("/about-data/", "About this data — methodology and verification", "How the Okinawa martial arts directory is compiled, verified and kept up to date.", body, cur="about")

def build_sources():
    rows = []
    for s in SRC.values():
        link = f'<a href="{esc(s["url"])}" rel="noopener nofollow">{esc(s["url"])}</a>' if s["url"] else "—"
        rows.append(f'<tr id="{esc(s["id"])}"><td><b>{esc(s["title"])}</b><br>{link}</td><td>{esc(s["type"])}</td><td>{esc(s["how_used"])}</td><td>{esc(s["policy"])}</td></tr>')
    if LANG == "ja":
        body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">ホーム</a> › 情報源</div><h1>情報源と帰属</h1>
<div class="prose"><p class="sub">情報の出どころと、他者の掲載情報の扱い方。</p>
<h2>方針</h2><ul><li><b>内容ではなく事実のみ。</b>名称・住所・電話番号・稽古時間といった事実を記録し、運営者へリンクします。説明文・写真・評価・口コミ・ページ構成は複製しません。</li>
<li><b>ディレクトリは「手がかり」。</b>民間ディレクトリ（THE GYMS 沖縄など）は、ジムの存在を知るためにだけ使い、運営者の公式サイトや電話で確認します。確認できないものはその旨を表示します。</li>
<li><b>AIアシスタント・検索ツール向け。</b>ディレクトリの概要を<a href="/llms.txt">/llms.txt</a>に、全ガイドと全掲載のテキストを<a href="/llms-full.txt">/llms-full.txt</a>に掲載しています（英語）。</li>
<li><b>robots.txtと利用規約を尊重。</b>自動アクセスを禁じるサイトは取得していません。</li>
<li><b>地図。</b>地図サービスのデータは複製・埋め込みをしません。「Googleマップで開く」はお使いのアプリで検索を開くだけです。座標は国土地理院の公開住所検索を使い、地図表示はOpenStreetMapです。</li>
<li><b>削除。</b>運営者はいつでも修正・削除を依頼できます（<a href="{url("/for-dojos/")}">運営者の方へ</a>）。</li></ul></div>
<h2>使用した情報源</h2><div style="overflow-x:auto"><table class="data"><thead><tr><th>情報源</th><th>種類</th><th>用途</th><th>扱い</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></div>'''
        page("/sources/", "情報源と帰属", "沖縄の武道・格闘技ディレクトリの情報源と他者の掲載情報の扱い。", body, cur="about"); return
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">Home</a> › Sources</div><h1>Sources &amp; attribution</h1>
<div class="prose"><p class="sub">Where the information comes from, and how we treat other people's listings.</p>
<h2>Our policy</h2><ul><li><b>Facts, not content.</b> We record facts (a name, an address, a phone number, a class time) and link to the operator. We do not copy descriptions, photographs, ratings, reviews or page layouts.</li>
<li><b>Directories are leads, not sources of record.</b> Commercial directories (for example THE GYMS Okinawa and similar) are used only to discover that a gym exists. We then check it against the operator's own site or a call, and label it if we couldn't.</li>
<li><b>For AI assistants and search tools.</b> A plain-text summary of the directory is at <a href="/llms.txt">/llms.txt</a>, and the full text of every guide and listing at <a href="/llms-full.txt">/llms-full.txt</a>.</li>
<li><b>We respect robots.txt and site terms.</b> Sites that disallow automated access were not scraped; those gyms are listed from other sources and labelled accordingly.</li>
<li><b>Maps.</b> No map-service data is copied or embedded. The “Open in Google Maps” links simply open a search in your own map app. Coordinates come from the Geospatial Information Authority of Japan's public address search; the map tiles are © OpenStreetMap contributors.</li>
<li><b>Removal.</b> Owners can ask for correction or removal at any time — see <a href="{url("/for-dojos/")}">For dojo owners</a>.</li></ul></div>
<h2>Sources used</h2><div style="overflow-x:auto"><table class="data"><thead><tr><th>Source</th><th>Type</th><th>Used for</th><th>Policy</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></div>'''
    page("/sources/", "Sources & attribution", "Where the Okinawa martial arts directory's information comes from and how other listings are treated.", body, cur="about")

def build_suggest():
    repo = CFG["github_repo"]
    def iu(t): return f"https://github.com/{repo}/issues/new?template={t}" if CFG.get("use_github", True) else f"mailto:{CFG['contact_email']}?subject=" + urllib.parse.quote("Add a place")
    if LANG == "ja":
        body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">ホーム</a> › 修正・追加の提案</div><h1>修正・追加の提案</h1>
<p class="sub">運営者でなくても構いません。番号がつながらない、移転した、掲載にない場所をご存じ——そんなときはお知らせください。</p>
<div class="cards"><div class="card"><h3>誤りを報告</h3><p>各掲載ページの「誤りを報告」ボタンから、掲載内容があらかじめ入力された状態で送れます。まず<a href="{url("/find/")}">掲載を探して</a>ください。</p></div>
<div class="card"><h3>未掲載の場所を追加</h3><p>名称・地域・連絡先・情報の出どころを教えてください。ウェブサイトやSNSのリンクがあれば最適です。</p><p><a class="btn" href="{esc(iu("add-listing.yml"))}" rel="noopener">場所を追加</a></p></div>
<div class="card"><h3>メールで送る</h3><p><a href="mailto:{esc(CFG["contact_email"])}">{esc(CFG["contact_email"])}</a> に、掲載名と修正内容をお送りください。代わりに入力します。</p></div></div>
<h2>特に助かる情報</h2><ul><li>最後に訪問・電話した日付。</li><li>現在つながる電話番号やSNS。</li><li>英語対応・見学可否。</li></ul></div>'''
        page("/suggest-edit/", "修正・追加の提案", "沖縄の武道・格闘技ディレクトリへの修正報告・追加の提案。", body); return
    body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">Home</a> › Suggest an edit</div><h1>Suggest an edit</h1>
<p class="sub">You don't need to be an owner. If a number is dead, a dojo has moved, or you know a place we've missed, tell us.</p>
<div class="cards"><div class="card"><h3>Report incorrect info</h3><p>Every listing has a “Report a problem” button that pre-fills the listing. Or <a href="{url("/find/")}">find the listing</a> first.</p></div>
<div class="card"><h3>Add a missing place</h3><p>Name, area, how to reach them, and how you know. A website or social link is perfect.</p><p><a class="btn" href="{esc(iu("add-listing.yml"))}" rel="noopener">Add a place</a></p></div>
<div class="card"><h3>Prefer email?</h3><p>Email <a href="mailto:{esc(CFG["contact_email"])}">{esc(CFG["contact_email"])}</a> with the listing name and what to change.</p></div></div>
<h2>What helps most</h2><ul><li>The date you last visited or called.</li><li>A phone number or social page that is currently working.</li><li>Whether English is spoken and visitors are welcome.</li></ul>
<p>We review reports and update the data regularly. See <a href="{url("/about-data/")}">About this data</a>.</p></div>'''
    page("/suggest-edit/", "Suggest an edit or add a place", "Report incorrect information or add a missing martial arts place in Okinawa.", body)

def claim_mail(r=None):
    name = f"{r['name_en']} ({r['id']})" if r else ""
    s = urllib.parse.quote(f"Claim listing: {name}" if r else "Claim my listing / 掲載の確認")
    lst = f"{CFG['base_url']}/l/{r['id']}/" if r else "(paste your listing link / 掲載ページのリンク)"
    b = urllib.parse.quote("Listing / 掲載ページ: " + lst + "\n\nYour name and role (owner, instructor, staff) / お名前と立場:\n\nHow we can confirm (official website or Instagram/Facebook link) / 確認方法（公式サイトやSNSのリンク）:\n\nClass times / 稽古日時:\n\nTrial or visitor classes? (yes / no / by request) / 体験・見学の可否:\n\nEnglish spoken in class? / 英語対応:\n\nAnything else to correct or add / その他の修正・追加:\n")
    return f"mailto:{CFG['contact_email']}?subject={s}&body={b}"

def build_dojos():
    CLAIM = esc(claim_mail())
    EM = esc(CFG["contact_email"])
    if LANG == "ja":
        body = f"""<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">ホーム</a> › 運営者の方へ</div><h1>掲載を確認・更新する（道場・ジム運営者の方へ）</h1>
<p class="sub">掲載は無料です。内容を確認していただくと、旅行者・移住者・米軍関係の方に、より正確な情報を届けられます。</p>
<p><a class="btn" href="{CLAIM}">メールで掲載を確認する</a> <a class="btn secondary" href="{url("/find/")}">掲載を探す</a></p>
<h2>確認すると何が良くなるか</h2>
<ul><li><b>正しい情報が載ります。</b>電話番号、稽古日時、住所、料金の目安、体験や見学の可否を、運営者ご自身の情報で更新します。</li>
<li><b>確認済みの表示。</b>運営者への確認が取れた掲載は、確認日とともに「確認済み」として表示されます。</li>
<li><b>英語対応・体験の案内が伝わります。</b>英語での指導や、旅行者・初心者の受け入れを教えていただくと、<a href="{url("/english-friendly/")}">英語対応</a>や<a href="{url("/visitors/")}">体験レッスンと料金</a>のページにも載ります。</li>
<li><b>写真（任意）。</b>ご自身が撮影した、または撮影された方の同意がある写真があれば、出典を明記して掲載できます。生徒さんの写真は同意が確認できるものだけです。</li></ul>
<h2>お知らせいただきたいこと</h2>
<ol><li>掲載ページのリンク（<a href="{url("/find/")}">検索</a>で見つかります）。</li>
<li>お名前と立場（運営者・指導者・スタッフ）。</li>
<li>ご本人確認の方法：公式サイトやInstagram・Facebookのリンクで十分です。</li>
<li>稽古日時、体験・見学の可否、英語対応、連絡先の希望。</li></ol>
<p>上のボタンを押すと、この項目が入ったメールが開きます。</p>
<h2>流れ</h2>
<ol><li>メールをいただきます。</li><li>公式サイトやSNSなどで内容を確認し、必要なら一度お尋ねします。</li><li>掲載を更新し、確認日を記録します。</li></ol>
<p>有志による運営のため、返信までお時間をいただくことがあります。</p>
<h2>お約束</h2>
<ul><li>基本の掲載は無料で、今後も無料です。</li><li>「確認済み」の表示や掲載の並び順は、お金では変わりません。データの根拠だけで決まります。</li><li>会員名簿の公開や、会員への連絡は行いません。</li></ul>
<h2>掲載・個人情報の削除</h2><p>2019年の名簿に基づく指導者名や住所は県が公表した情報ですが、ご希望があれば、速やかに削除または縮小します。理由は不要です。<a href="mailto:{EM}">{EM}</a> までご連絡ください。</p>
<h2>表示している内容</h2><p>名称・流派・地域・住所・電話・ウェブサイト／SNS・稽古日時・連絡先担当者・見学や英語対応の可否。会員名簿や生徒の写真は掲載しません。</p></div>"""
        page("/for-dojos/", "掲載を確認・更新する｜道場・ジム運営者の方へ", "道場・ジムの運営者が、無料で掲載内容を確認・更新・削除する方法。確認済みの表示、英語対応、体験の案内。", body); return
    body = f"""<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">Home</a> › For dojo &amp; gym owners</div><h1>Claim your listing</h1>
<p class="sub">For dojo and gym owners. 道場・ジムの運営者の方へ — Free. Confirm your details so visitors, new residents and military families find accurate information.</p>
<p><a class="btn" href="{CLAIM}">Claim by email</a> <a class="btn secondary" href="{url("/find/")}">Find your listing</a></p>
<h2>What you get</h2>
<ul><li><b>Correct details.</b> Phone, class times, address, rough fees and whether visitors can drop in, updated from you directly.</li>
<li><b>A verified date.</b> Once we have confirmed with you, your listing shows it as verified, with the date.</li>
<li><b>Seen by the right people.</b> Tell us if English is spoken or visitors and beginners are welcome, and you can appear on the <a href="{url("/english-friendly/")}">English-friendly</a> and <a href="{url("/visitors/")}">trial classes for visitors</a> pages. Gyms near the bases can also show up on the <a href="{url("/military-families/")}">US bases</a> page.</li>
<li><b>Photos, if you like.</b> Send photos you took or that everyone pictured agreed to share, and we can credit you. We never show students without clear consent.</li></ul>
<h2>What to send us</h2>
<ol><li>Your listing link (you can <a href="{url("/find/")}">search for it</a>).</li>
<li>Your name and role: owner, instructor or staff.</li>
<li>A way to confirm it's you. Your official website or Instagram or Facebook page is enough.</li>
<li>Class times, whether trial or visitor classes are available, whether English is spoken, and how you'd like people to contact you.</li></ol>
<p>The button above opens an email with these headings ready to fill in. Prefer to write your own? Email <a href="mailto:{EM}">{EM}</a>. Japanese is fine.</p>
<h2>How it works</h2>
<ol><li>You email us.</li><li>We check against your official site or social pages and, if needed, ask you a question.</li><li>We update the listing and record the verification date.</li></ol>
<p>This is a volunteer project, so replies can take a little while.</p>
<h2>Our promises</h2>
<ul><li>A basic listing is free, and will stay free.</li><li>Verified status and the order of listings cannot be bought. They rest on the evidence in the data.</li><li>We never publish member lists or contact your members.</li></ul>
<h2>Remove your listing or your personal details</h2><p>Instructor names and addresses from the 2019 roster were published by the prefecture, but you can ask us to remove or trim them at any time. We will do so promptly, with no reason needed. Email <a href="mailto:{EM}">{EM}</a>.</p>
<h2>What we show</h2><p>Name, style, area, address, phone, website/social, hours, contact person, and whether visitors and English are welcome. We never show member lists or photos of students.</p>
<h2 lang="ja">日本語でのご連絡</h2><p lang="ja">掲載内容の確認・修正・削除は、上のボタンまたはメールからご連絡ください。日本語で構いません。基本の掲載は無料です。</p></div>"""
    page("/for-dojos/", "Claim your listing — for dojo & gym owners", "Dojo and gym owners can claim a listing free: confirm your details, show a verified date, and reach visitors and military families.", body)

def build_privacy():
    an_en = "This site uses privacy-friendly, cookie-free analytics (page views only, no personal profiles)." if ANALYTICS else "This site has no accounts, no ads and sets no tracking cookies."
    an_ja = "このサイトはCookieを使わないプライバシー配慮型のアクセス解析（ページ閲覧数のみ・個人の特定なし）を使用しています。" if ANALYTICS else "このサイトにはアカウント・広告・追跡用Cookieはありません。"
    if LANG == "ja":
        body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">ホーム</a> › プライバシー</div><h1>プライバシーと削除依頼</h1>
<ul><li>{an_ja}</li><li>「現在地から近い順」「現在地」は、お使いのブラウザ内でのみ位置を使います。位置情報は当サイトのサーバーに送信・保存されません。</li><li>掲載には、公開名簿や運営者のサイトで公表されている事業情報と指導者名が含まれます。</li><li>私的な道場の住所は番地レベルに縮小し、建物名・部屋番号は除いています。地図の位置も約100 mに丸めています。</li><li>掲載された方は、いつでも修正・削除を依頼できます（<a href="{url("/for-dojos/")}">運営者の方へ</a>）。</li><li>「誤りを報告」を押すとGitHub（またはメールアプリ）に移動し、そちらのプライバシーポリシーが適用されます。地図はOpenStreetMapのタイルを読み込みます。</li></ul></div>'''
        page("/privacy/", "プライバシーと削除依頼", "個人情報の扱いと削除依頼の方法。", body); return
    body = f'''<div class="wrap pagehead prose"><div class="crumbs"><a href="{url("/")}">Home</a> › Privacy</div><h1>Privacy &amp; removal</h1>
<ul><li>{an_en}</li><li>“Nearest to me” and “Near me” use your location only inside your browser; it is never sent to or stored on our servers.</li><li>Listings contain business details and the names of instructors as published in public rosters or on operators' sites.</li><li>For private dojo, addresses are trimmed to block level (no apartment names or room numbers), and map pins are rounded to about 100 m.</li><li>Anyone named on this site can ask for correction or removal at any time — see <a href="{url("/for-dojos/")}">For dojo owners</a>.</li><li>When you press “Report a problem”, you leave this site for GitHub (or open your email app) and its own privacy policy applies. The map page loads tiles from OpenStreetMap.</li></ul></div>'''
    page("/privacy/", "Privacy & removal requests", "How personal information is handled and how to request removal.", body)

def build_404():
    write("404.html", f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found</title><link rel="stylesheet" href="{url("/assets/style.css")}"></head><body><main class="wrap pagehead"><h1>Page not found / ページが見つかりません</h1><p>Try <a href="{url("/find/")}">searching</a> or go <a href="{url("/")}">home</a>. · <a href="{BASE}/ja/">日本語トップへ</a></p></main></body></html>''')

def build_static():
    shutil.copytree(ROOT/"templates/assets", DIST/"assets", dirs_exist_ok=True)
    (DIST/"data").mkdir(exist_ok=True)
    shutil.copy(ROOT/"data/locations.csv", DIST/"data/locations.csv")
    (DIST/".nojekyll").write_text("")
    if CFG.get("indexnow_key"): (DIST/(CFG["indexnow_key"]+".txt")).write_text(CFG["indexnow_key"])
    global OG_ON
    og = ROOT/"scripts"/"og.b64"
    if og.exists():
        (DIST/"assets"/"og.png").write_bytes(base64.b64decode(og.read_text()))
        OG_ON = True

ARTS_WITH = [d for d in DISC if n_places(d)]

def sitemap():
    pages = ["/", "/arts/", "/areas/", "/find/", "/map/", "/start/", "/about-data/", "/sources/", "/suggest-edit/", "/for-dojos/", "/privacy/"] + TOPICAL + [f"/styles/{x[0]}/" for x in STYLES if len(STYLE_PLACES[x[0]]) >= STYLE_MIN] + [f"/near/{k}/" for k in NEAR] + ["/kids/"]
    pages += [f"/arts/{d}/" for d in DISC if by_disc[d]] + [f"/areas/{s}/" for s in {r["municipality"] for r in ROWS if r["municipality"]}]
    pages += [f"/areas/{m}/{d}/" for m, d in LAND]
    pages += [f'/l/{r["id"]}/' for r in ROWS if not (r["verification"] == "C" and not CFG["index_roster_pages"])]
    lm = {f'/l/{r["id"]}/': r["last_verified"] for r in ROWS if re.match(r"^\d{4}-\d{2}-\d{2}$", r["last_verified"] or "")}
    # listings never re-verified: date of the last substantive page revision (dojo names romanised, styles corrected, descriptions rewritten)
    lm.update({f'/l/{r["id"]}/': "2026-11-10" for r in ROWS if f'/l/{r["id"]}/' not in lm})
    # pages whose content changed after the last data update: keeps lastmod honest and lets IndexNow pick them up
    lm.update({"/": "2026-11-11", "/military-families/": "2026-10-31", "/guides/": "2026-11-11"})
    lm.update({f"/guides/{g['slug']}/": g["updated"] for g in GUIDES})
    lm.update({f"/styles/{x[0]}/": "2026-11-10" for x in STYLES})
    lm.update({f"/near/{k}/": "2026-10-31" for k in NEAR})
    lm.update({"/english-friendly/": "2026-12-31", "/sources/": "2026-12-31"})
    lm.update({"/kids/": "2026-11-10", "/areas/": "2026-10-31", "/arts/": "2026-10-31"})
    lm.update({f"/near/{k}/": "2026-11-10" for k in NEAR})
    def entry(p, lang):
        loc = CFG["base_url"] + ("/ja" if lang == "ja" else "") + p
        d = lm.get(p, "" if p.startswith("/l/") else LASTMOD)
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{CFG["base_url"]}{pre}{p}"/>' for h, pre in (("en", ""), ("ja", "/ja"), ("x-default", "")))
        return f'<url><loc>{loc}</loc>' + (f'<lastmod>{d}</lastmod>' if d else '') + alts + '</url>'
    sm = "".join(entry(p, "en") for p in sorted(pages)) + "".join(entry(p, "ja") for p in sorted(pages))
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{sm}</urlset>')
    write("robots.txt", f"# Guide for AI assistants and search tools: {CFG['base_url']}/llms.txt\nUser-agent: *\nAllow: /\nSitemap: {CFG['base_url']}/sitemap.xml\n")

# ---------------------------------------------------------------- SEO landing pages (area x art, topical)
def cap(s): return s[:1].upper() + s[1:]
def noun(d): return NOUN_JA[d] if LANG == "ja" else NOUN_EN[d]
def trim(s, n=158):
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= n: return s
    cut = s[:n - 1]
    return (cut.rsplit(" ", 1)[0] if " " in cut[n // 2:] else cut).rstrip(" ,;—-") + "…"

# (municipality, art) -> non-roster places; only combinations with at least 3 get their own page
LAND = {}
for _r in PLACES:
    if (_r["verification"] == "C" and not CFG["index_roster_pages"]) or not _r["municipality"]: continue
    for _d in _r["disc"]:
        if _d in DISC: LAND.setdefault((_r["municipality"], _d), []).append(_r)
LAND = {k: v for k, v in LAND.items() if len(v) >= 3}
LASTMOD = max([r["last_verified"] for r in ROWS if r["last_verified"]] or [TODAY])
TOPICAL = ["/english-friendly/", "/visitors/", "/military-families/", "/guides/"] + [f"/guides/{g['slug']}/" for g in GUIDES]

def itemlist(rs, name):
    rs = [r for r in rs if (r["verification"] != "C" or CFG["index_roster_pages"])][:50]
    return {"@context": "https://schema.org", "@type": "CollectionPage", "name": name, "inLanguage": LANG,
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(rs), "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": CFG["base_url"] + url("/l/" + r["id"] + "/"), "name": primary_name(r)} for i, r in enumerate(rs)]}}

def vis_extra(r, field="visitors", icon="🎫", n=170):
    txt = r[field]
    if not txt or txt == "unknown": return ""
    lang = ' lang="en"' if LANG == "ja" else ""
    return f'<p class="sub" style="margin:8px 0 0;font-size:.86rem"{lang}>{icon} {esc(trim(txt, n))}</p>'

def landing_links(m=None, d=None, exclude=None, limit=12):
    items = [(k, v) for k, v in LAND.items() if (m is None or k[0] == m) and (d is None or k[1] == d) and k != exclude]
    items.sort(key=lambda kv: -len(kv[1]))
    return " ".join(f'<a class="chip" href="{url("/areas/" + k[0] + "/" + k[1] + "/")}">{esc(T(cap(noun(k[1])) + " in " + MUNI_SLUGS[k[0]][1].split(" (")[0], MUNI_SLUGS[k[0]][0] + "の" + noun(k[1])))} · {len(v)}</a>' for k, v in items[:limit])

BASE_HINT = {"okinawa-city": ("Okinawa City (Koza)", "near Kadena"), "chatan": ("Chatan", "near Kadena & Camp Foster"),
             "kadena": ("Kadena", "near Kadena Air Base"), "kitanakagusuku": ("Kitanakagusuku", "near Camp Foster"),
             "ginowan": ("Ginowan", "near Camp Foster & Futenma"), "uruma": ("Uruma", "near Camp Courtney"),
             "kin": ("Kin", "near Camp Hansen"), "urasoe": ("Urasoe", "near Camp Kinser"), "yomitan": ("Yomitan", "near Torii Station")}
def build_landing(m, d):
    ja, en, region = MUNI_SLUGS[m]
    pub = sorted(LAND[(m, d)], key=lambda r: (r["verification"], r["name_en"].lower()))
    n = len(pub)
    roster_n = sum(1 for r in PLACES if r["municipality"] == m and d in r["disc"]) - n
    chk = sum(1 for r in pub if r["verification"] == "A")
    area = ja if LANG == "ja" else en.split(" (")[0]
    nn = noun(d)
    note = AREA_NOTES.get(m, ("", ""))[1 if LANG == "ja" else 0]
    styles = Counter(style_txt(r) for r in pub if r["style"] and "not stated" not in r["style"] and (LANG == "en" or re.search(r"[぀-ヿ一-鿿]", style_txt(r))))
    sty = ""
    if len(styles) > 1:
        sty = T("Styles and affiliations listed: ", "掲載されている流派・スタイル：") + T(", ", "、").join(f"{k} ({v})" for k, v in styles.most_common(8)) + T(".", "。")
    p1 = T(f"{n} {nn} in {area} are listed on this page" + (f", {chk} of them checked against the operator's own page in October–November 2026" if chk else "") + ".",
           f"{area}の{nn}を{n}件掲載しています" + (f"（うち{chk}件は2026年10〜11月に運営者の公式ページで確認済み）" if chk else "") + "。")
    p_roster = ""
    if roster_n:
        p_roster = T(f"A further {roster_n} traditional dojo in {area} come only from the 2019 prefectural roster. We have not been able to re-check them, so they are not shown here; you can find them on the ",
                     f"{area}には、2019年の県内道場名簿にのみ載っている伝統道場がほかに{roster_n}件あります。再確認ができていないため、このページには表示していません。")
        p_roster += T(f'<a href="{url("/find/?area=" + m + "&art=" + d)}" rel="nofollow">search page</a>.', f'<a href="{url("/find/?area=" + m + "&art=" + d)}" rel="nofollow">検索ページ</a>で確認できます。')
    # practical answers built from the data
    trial = [r for r in pub if re.search(r"trial|drop-in|observe|体験|見学", r["visitors"], re.I)]
    engl = [r for r in pub if r["eng_level"]]
    q_trial = T("Can I try a class?", "体験や見学はできますか？")
    if trial:
        a_trial = T(f"{len(trial)} of the places below mention a trial lesson, a drop-in or the chance to observe (see the 🎫 line on each card). For the others, ask to watch a class first (見学, kengaku) — our ",
                    f"下の{len(trial)}件は、体験・ドロップイン・見学の案内があります（各カードの🎫の行）。それ以外は、まず見学（けんがく）をお願いしてみましょう。") + T(f'<a href="{url("/start/")}">beginner guide</a> has the phrases.', f'<a href="{url("/start/")}">初めての方へ</a>に表現例があります。')
    else:
        a_trial = T("None of these listings advertises a trial class yet, which does not mean they refuse visitors. Ask to watch a class first (見学, kengaku) — our ", "これらの掲載では、体験の案内はまだ確認できていませんが、見学を断られるとは限りません。まず見学（けんがく）をお願いしてみましょう。") + T(f'<a href="{url("/start/")}">beginner guide</a> has the phrases.', f'<a href="{url("/start/")}">初めての方へ</a>に表現例があります。')
    q_eng = T("Is English spoken?", "英語は通じますか？")
    if engl:
        names = ", ".join(esc(primary_name(r)) for r in engl[:4])
        a_eng = T(f"{len(engl)} listing(s) here are marked English-friendly or likely: {names}. Most others do not say either way — ask when you contact them. See all ", f"英語対応（または可能性あり）の掲載が{len(engl)}件あります：{names}。ほかは対応の有無が不明ですので、連絡時にお尋ねください。") + T(f'<a href="{url("/english-friendly/")}">English-friendly places</a>.', f'<a href="{url("/english-friendly/")}">英語対応の道場・ジム</a>もご覧ください。')
    else:
        a_eng = T("None of these places has confirmed English-language instruction yet, and most do not say either way. A translation app and the phrases in our ", "これらの場所で英語での指導が確認できたものはまだなく、多くは対応の有無が不明です。翻訳アプリと") + T(f'<a href="{url("/start/")}">beginner guide</a> go a long way — and tell us what you find.', f'<a href="{url("/start/")}">初めての方へ</a>の表現例が役立ちます。分かったことは<a href="{url("/suggest-edit/")}">お知らせください</a>。')
    nb = landing_links(m=m, exclude=(m, d), limit=10)
    nr = " ".join(f'<a class="chip" href="{url("/areas/" + k[0] + "/" + d + "/")}">{esc(MUNI_SLUGS[k[0]][0] if LANG == "ja" else MUNI_SLUGS[k[0]][1].split(" (")[0])} · {len(v)}</a>'
                  for k, v in sorted(LAND.items(), key=lambda kv: -len(kv[1])) if k[1] == d and k[0] != m and MUNI_SLUGS[k[0]][2] == region)
    more = ""
    if nb: more += f'<h2 class="region">{T("Other arts in " + area, area + "の他の種目")}</h2><div class="pill-row">{nb}</div>'
    if nr: more += f'<h2 class="region">{T(cap(DISC[d]["en"]) + " in nearby areas", "近隣の地域の" + DISC[d]["ja"])}</h2><div class="pill-row">{nr}</div>'
    cards = "".join(card(r, vis_extra(r)) for r in pub)
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/areas/")}">{T("Areas","地域")}</a> › <a href="{url("/areas/" + m + "/")}">{esc(area)}</a> › {esc(dname(d))}</div>
<span class="kanji" lang="ja">{esc(ja)}</span><h1>{esc(T(cap(nn) + " in " + area + ", Okinawa", area + "の" + nn))}</h1>
{glance(pub, f"{n} {nn} in {area} {'are' if n != 1 else 'is'} listed", f"{area}の{nn}は{n}件掲載", by="none")}<div class="prose" style="margin:8px 0 18px">{"<p>" + esc(note) + "</p>" if note else ""}{"<p>" + esc(sty) + "</p>" if sty else ""}<p>{esc(dtext(d, 0))} <a href="{url("/arts/" + d + "/")}">{T("About " + DISC[d]["en"].lower() + " in Okinawa →", "沖縄の" + DISC[d]["ja"] + "について →")}</a></p>{"<p>" + p_roster + "</p>" if p_roster else ""}</div>
<div class="cards">{cards}</div>
<div class="prose"><h2 class="region">{T("Before you go", "お出かけ前に")}</h2><h3>{q_trial}</h3><p>{a_trial}</p><h3>{q_eng}</h3><p>{a_eng}</p>
<h3>{T("How current is this?", "情報はどれくらい新しいですか？")}</h3><p>{T("Cards marked “Checked Oct–Nov 2026” were compared with the operator's or federation's own page; the others come from third-party listings and may be out of date. Class times change with school terms and holidays, so call or message first. See ", "「2026年10〜11月確認済み」の表示は運営者・連盟の公式ページと照合した情報です。それ以外は第三者の掲載情報に基づき、古い可能性があります。稽古時間は学期や祝日で変わるため、事前に電話かメッセージで確認してください。")}<a href="{url("/about-data/")}">{T("how we check", "確認方法")}</a>.</p></div>
{more}<p style="margin-top:22px"><a class="btn" href="{url("/find/?area=" + m + "&art=" + d)}" rel="nofollow">{T("Search & filter these", "検索・絞り込み")}</a> <a class="btn secondary" href="{url("/map/?art=" + d)}">{T("See on map", "地図で見る")}</a> <a class="btn secondary" href="{url("/areas/" + m + "/")}">{T("All of " + area, area + "のすべて")}</a></p></div>'''
    hint = BASE_HINT.get(m)
    title = T(next((t for t in ([f"{cap(nn)} in {hint[0]}, {hint[1]} — {n} listed", f"{cap(nn)} in {hint[0]}, {hint[1]}"] if hint else []) + [f"{cap(nn)} in {area}, Okinawa — {n} listed"] if len(t) <= 64), f"{cap(nn)} in {area}, Okinawa — {n} listed"), f"{area}の{nn}一覧（{n}件）｜沖縄")
    desc = trim(T(f"{n} {nn} in {area} ({ja}), Okinawa" + (f", {hint[1]}" if hint else "") + f", with addresses, phone numbers, trial-lesson and English-support notes. {chk} checked Oct–Nov 2026.",
                  f"{area}の{nn}{n}件。住所・電話番号・体験・英語対応の情報つき。うち{chk}件は2026年10〜11月確認済み。"))
    page(f"/areas/{m}/{d}/", title, desc, body, cur="areas", jsonld=itemlist(pub, title),
         crumbs=[(T("Home", "ホーム"), "/"), (T("Areas", "地域"), "/areas/"), (area, f"/areas/{m}/"), (dname(d), None)])

def topical_page(path, title, desc, h1, sub, intro_html, sections_html, crumb, rs_for_ld=()):
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {esc(crumb)}</div><h1>{esc(h1)}</h1><p class="sub">{sub}</p>
<div class="prose">{intro_html}</div>{sections_html}</div>'''
    page(path, title, desc, body, jsonld=itemlist(list(rs_for_ld), title) if rs_for_ld else None, crumbs=[(T("Home", "ホーム"), "/"), (crumb, None)])

def region_sections(rs, extra_field="visitors", icon="🎫", head_tpl=None):
    out = []
    for key, label in REGIONS:
        sub = [r for r in rs if r.get("region") == key]
        if not sub: continue
        out.append(f'<h2 class="region">{esc(REGIONS_JA[key] if LANG == "ja" else label)} <small style="font-weight:400;color:var(--muted)">· {len(sub)}</small></h2><div class="cards">{"".join(card(r, vis_extra(r, extra_field, icon)) for r in sub)}</div>')
    return "".join(out)

def build_english():
    rs = [r for r in PLACES if r["eng_level"] and (r["verification"] != "C" or CFG["index_roster_pages"])]
    sure = sorted([r for r in rs if r["eng_level"] == 1], key=lambda r: (r["region"], r["name_en"].lower()))
    likely = sorted([r for r in rs if r["eng_level"] == 2], key=lambda r: (r["region"], r["name_en"].lower()))
    intro = T(f'''<p>Finding a place that can teach in English is the first hurdle for many visitors, military families and new residents. This page collects every listing where English is confirmed or likely: {len(sure)} confirmed and {len(likely)} likely so far.</p>
<div class="callout info"><b>How we label it.</b> “English” means the operator's own site, or someone with first-hand experience, says English is spoken in class. “English (likely)” means there are signs — an English-language page, a foreign instructor — but nobody has confirmed it. Most listings say nothing, which does <em>not</em> mean nobody there speaks English; it means we don't know.</div>''',
              f'''<p>英語で教えてもらえる場所を探すのは、旅行者・米軍関係の方・新しく住み始めた方にとって最初の壁です。このページでは、英語対応が確認できた、または可能性が高い掲載をまとめています（確認済み{len(sure)}件・可能性あり{len(likely)}件）。</p>
<div class="callout info"><b>表示の意味。</b>「英語OK」は、運営者の公式サイトや実際に通っている方の情報で、英語での指導が確認できたものです。「英語可の可能性」は、英語のページや外国人指導者など手がかりはあるものの、未確認のものです。多くの掲載は対応について記載がありませんが、それは「英語が通じない」という意味ではなく、「分かっていない」という意味です。</div>''')
    secs = ""
    if sure: secs += f'<h2 class="region">{T("English confirmed","英語対応を確認済み")} <small style="font-weight:400;color:var(--muted)">· {len(sure)}</small></h2><div class="cards">{"".join(card(r, vis_extra(r, "english", "🗣", 190)) for r in sure)}</div>'
    if likely: secs += f'<h2 class="region">{T("English likely (not confirmed)","英語対応の可能性あり（未確認）")} <small style="font-weight:400;color:var(--muted)">· {len(likely)}</small></h2><div class="cards">{"".join(card(r, vis_extra(r, "english", "🗣", 190)) for r in likely)}</div>'
    hubs = landing_links(limit=12)
    secs += f'''<div class="prose"><h2 class="region">{T("If your place isn't on this list","お探しの場所が載っていない場合")}</h2>
<p>{T("Most gyms and dojo are used to visitors and will find a way. A few things help:","多くのジム・道場は外国人の見学者に慣れています。次のことが助けになります。")}</p>
<ul><li>{T("Message first on Instagram, Facebook or LINE — written Japanese is easier for staff than a phone call, and a translation app is enough.","まずInstagram・Facebook・LINEでメッセージを送りましょう。電話よりも文章のほうがやりとりしやすく、翻訳アプリで十分です。")}</li>
<li>{T("Use the short phrases in our ","簡単な表現は")}<a href="{url("/start/")}">{T("beginner guide","初めての方へ")}</a>{T(" to ask to watch a class (見学) and whether English is possible.","に載せています（見学の依頼や、英語対応の確認など）。")}</li>
<li>{T("Ask whether someone in the class can translate; in many dojo a member or a senior student does.","クラスの中に通訳できる方がいるか尋ねてみましょう。会員や先輩が助けてくれる道場も多くあります。")}</li></ul>
<p>{T("Browse by area and art instead:","地域と種目から探すこともできます：")}</p></div><div class="pill-row">{hubs}</div>
<p style="margin-top:18px">{T("Know a place that teaches in English? ","英語で教えている場所をご存じですか？")}<a href="{url("/suggest-edit/")}">{T("Tell us","お知らせください")}</a>.</p>'''
    topical_page("/english-friendly/", T("English-friendly martial arts in Okinawa — dojo and gyms","英語対応の武道・格闘技｜沖縄の道場・ジム"),
                 trim(T(f"{len(sure)} dojo and gyms in Okinawa where English is confirmed, plus {len(likely)} where it is likely — karate, BJJ, MMA, boxing and more.", f"沖縄で英語対応が確認できた道場・ジム{len(sure)}件と、可能性のある{len(likely)}件。空手・BJJ・MMA・ボクシングなど。")),
                 T("English-friendly martial arts in Okinawa","英語対応の武道・格闘技（沖縄）"), T("Dojo, gyms and clubs where English is spoken — or likely","英語が通じる、または通じる可能性が高い道場・ジム・クラブ"), intro, secs, T("English-friendly","英語対応"), sure + likely)

def build_visitors():
    rs = sorted([r for r in PLACES if r["status"] != "closed" and r["visitors"] and r["visitors"] != "unknown" and not re.search(r"on-base: access|requires a U\.S\. military ID", r["visitors"])], key=lambda r: r["name_en"].lower())
    byid = {r["id"]: r for r in PLACES}
    tr = {k: v for k, v in TRIALS.items() if k in byid and byid[k]["status"] != "closed"}
    def row(i, price):
        r = byid[i]
        art = style_txt(r) if (r["style"] and not r["style"].startswith(("Karate (", "Karate / ")) and len(r["style"]) <= 34) else dname(r["disc"][0]) if r["disc"] else ""
        eng = T("Yes", "あり") if r["eng_level"] == 1 else (T("Likely", "可能性あり") if r["eng_level"] == 2 else "—")
        return f'<tr><td><a href="{url("/l/" + i + "/")}">{esc(primary_name(r))}</a></td><td>{esc(art)}</td><td>{esc(r["m_ja"] if LANG == "ja" else r["m_en"].split(" (")[0])}</td><td>{esc(price)}</td><td>{eng}</td></tr>'
    head = f'<thead><tr><th>{T("Place","名称")}</th><th>{T("Art / style","種目・流派")}</th><th>{T("Area","地域")}</th><th>{T("Trial or visitor price","体験・ビジター料金")}</th><th>{T("English","英語")}</th></tr></thead>'
    tbl = lambda ids: f'<div><table class="data">{head}<tbody>{"".join(row(i, T(tr[i][2], tr[i][3])) for i in ids)}</tbody></table></div>'
    free = sorted([i for i, v in tr.items() if v[0] == "free"], key=lambda i: primary_name(byid[i]).lower())
    paid = sorted([i for i, v in tr.items() if v[0] == "paid"], key=lambda i: (tr[i][1], primary_name(byid[i]).lower()))
    ag = [i for i in AGESHIO if i in byid]
    lo = min(tr[i][1] for i in paid) if paid else 0; hi = max(tr[i][1] for i in paid) if paid else 0
    ag_rows = "".join(row(i, T("Group ¥8,000 / private ¥20,000 + tax", "グループ8,000円・個人20,000円（税別）")) for i in sorted(ag, key=lambda i: primary_name(byid[i]).lower()))
    prices = f'''<h2 class="region" id="prices">{T("Trial prices at a glance","体験料金の一覧")}</h2>
<div class="callout info glance">{T(f"<b>At a glance:</b> {len(free)} gyms and dojo offer a free trial — mostly BJJ, kickboxing and MMA gyms. {len(paid)} more publish a paid trial, drop-in or dojo experience, from ¥{lo:,} to ¥{hi:,}. Traditional karate dojo usually charge for a one-off session (¥3,000–¥5,000 is common), and {len(ag)} well-known karate dojo also take visitors through the travel agency Ageshio Japan. Prices are as published when we checked (Oct–Nov 2026); confirm when you book.",
f"<b>概要：</b>無料体験があるのは{len(free)}か所（主にBJJ・キックボクシング・総合格闘技のジム）。有料の体験・ドロップイン・道場体験を公開しているのは{len(paid)}か所で、{lo:,}円〜{hi:,}円です。伝統空手の道場は1回の体験が有料のことが多く（3,000〜5,000円が目安）、著名な空手道場{len(ag)}か所は旅行会社「Ageshio Japan」経由でも受け入れています。料金は確認時点（2026年10〜11月）の公表額です。予約時にご確認ください。")}</div>
<h3>{T("Free trials","無料体験")} <small style="font-weight:400;color:var(--muted)">· {len(free)}</small></h3>{tbl(free)}
<h3>{T("Paid trials, drop-ins and dojo experiences","有料の体験・ドロップイン・道場体験")} <small style="font-weight:400;color:var(--muted)">· {len(paid)}</small></h3>{tbl(paid)}
<h3>{T("Karate dojo bookable through Ageshio Japan","Ageshio Japan経由で予約できる空手道場")} <small style="font-weight:400;color:var(--muted)">· {len(ag)}</small></h3>
<p class="sub">{T("Ageshio Japan is a Naha travel agency specialising in karate. It arranges single lessons with these teachers at one price; the dojo's own fees for members are different.","Ageshio Japanは那覇の空手専門の旅行会社で、これらの先生の稽古を共通料金で手配しています。会員向けの道場の月謝とは異なります。")} <a href="https://ageshiojapan.com/jp/?p=3104" rel="nofollow noopener" target="_blank">Ageshio Japan ↗</a></p>
<div><table class="data">{head}<tbody>{ag_rows}</tbody></table></div>'''
    intro = T(f'''<p>Want to train while you are in Okinawa? Many gyms offer a free trial, and most traditional dojo will take a visitor for a set fee. Below are the published trial and visitor prices for {len(free) + len(paid)} places, then all {len(rs)} listings that say something about visitors, beginners or trials.</p>@@SPLIT@@
<h2>Booking a trial class</h2><ul><li><b>Message first.</b> Most gyms take trial bookings on their website, by LINE or Instagram message. Some accept web reservations only, and a few refuse unannounced visits.</li>
<li><b>Confirm the time.</b> Schedules shift around school terms and holidays such as Obon, New Year and Golden Week.</li>
<li><b>Ask what to bring.</b> A clean T-shirt, shorts and a towel are usually enough for striking and grappling; many gyms lend a gi or gloves for trials.</li>
<li><b>Traditional dojo.</b> Karate and kobudo dojo often prefer an introduction or a polite request to observe (見学) first. Our <a href="{url("/start/")}">beginner guide</a> has the Japanese phrases and our <a href="{url("/guides/dojo-etiquette/")}">etiquette guide</a> covers the rest.</li></ul>
<p>For karate, start with the <a href="{url("/guides/okinawa-karate-kaikan/")}">Okinawa Karate Kaikan</a> in Tomigusuku, the prefecture's karate centre, which also runs short experiences for visitors.</p>''',
              f'''<p>沖縄滞在中に稽古をしたい方へ。無料体験のあるジムも多く、伝統道場の多くも決まった料金でビジターを受け入れています。体験・ビジター料金を公開している{len(free) + len(paid)}か所の料金一覧と、体験・初心者・見学について案内のある掲載{len(rs)}件をまとめました。</p>@@SPLIT@@
<h2>体験の申し込み方</h2><ul><li><b>まずメッセージを。</b>多くのジムはウェブサイト・LINE・Instagramで体験を受け付けています。ウェブ予約のみ、予約なしの来訪はお断りという場所もあります。</li>
<li><b>日時の確認。</b>学期やお盆・年末年始・ゴールデンウィークで稽古日が変わります。</li>
<li><b>持ち物。</b>打撃・組技系は、清潔なTシャツ・短パン・タオルで足りることが多く、道着やグローブを貸してくれるジムもあります。</li>
<li><b>伝統道場。</b>空手・古武道の道場は、紹介や、まず見学（けんがく）をお願いする形を好むことがあります。表現例は<a href="{url("/start/")}">初めての方へ</a>、礼儀は<a href="{url("/guides/dojo-etiquette/")}">道場の礼儀ガイド</a>をご覧ください。</li></ul>
<p>空手なら、県の空手の拠点で、旅行者向けの体験もある豊見城市の<a href="{url("/guides/okinawa-karate-kaikan/")}">沖縄空手会館</a>から始めるのがおすすめです。</p>''')
    topical_page("/visitors/", T("Trial lessons in Okinawa: karate, BJJ & more, with prices","沖縄の武道・格闘技の体験レッスン｜料金・無料体験・予約方法"),
                 trim(T(f"Free and paid trial lessons in Okinawa: {len(free)} free trials and {len(paid)} published prices from ¥{lo:,} — karate dojo, BJJ, kickboxing and MMA gyms — plus how to book.", f"沖縄の武道・格闘技の体験レッスン。無料体験{len(free)}か所と、{lo:,}円からの体験料金{len(paid)}か所（空手道場・BJJ・キックボクシング・総合格闘技）。予約方法も。")),
                 T("Trial lessons in Okinawa","沖縄で武道・格闘技を体験する"), T("Free trials, visitor prices and dojo experiences","無料体験・ビジター料金・道場体験"), intro.split("@@SPLIT@@")[0], prices + '<div class="prose" style="margin-top:22px">' + intro.split("@@SPLIT@@")[1] + '</div><h2 class="region">' + T("Everything we list for visitors", "見学・体験の案内がある掲載") + '</h2>' + region_sections(rs), T("Trial lessons","体験レッスン"), rs)

ONBASE_RE = re.compile(r"Air Base|Camp [A-Z]|on-base|On-base")
def build_military():
    allr = [r for r in PLACES if r["verification"] != "C"]
    onbase = sorted([r for r in allr if ONBASE_RE.search(r["address_en"] + " " + r["visitors"] + " " + r["notes"])], key=lambda r: r["name_en"].lower())
    ids = {r["id"] for r in onbase}
    groups = [("Around Kadena Air Base", "嘉手納基地周辺", ("kadena", "okinawa-city", "yomitan")),
              ("Chatan, Ginowan and Camp Foster area", "北谷・宜野湾・キャンプ・フォスター周辺", ("chatan", "ginowan", "kitanakagusuku", "nakagusuku")),
              ("Uruma and the north (Camp Courtney, Hansen, Schwab)", "うるま・北部（キャンプ・コートニー、ハンセン、シュワブ周辺）", ("uruma", "kin", "ginoza", "onna", "nago")),
              ("Naha, Urasoe and the south (Camp Kinser)", "那覇・浦添・南部（キャンプ・キンザー周辺）", ("naha", "urasoe", "tomigusuku", "itoman", "haebaru", "yaese", "nanjo"))]
    off = [r for r in allr if r["eng_level"] and r["id"] not in ids]
    secs = f'<h2 class="region">{T("By base","基地別")}</h2><div class="pill-row" style="margin:10px 0 18px">{near_chips()}</div>'
    if onbase:
        secs += f'<h2 class="region">{T("On-base programmes","基地内のプログラム")} <small style="font-weight:400;color:var(--muted)">· {len(onbase)}</small></h2><p class="sub">{T("Installation access is required. Rules change — check with the programme or your installation.","入場には基地への入場許可が必要です。規則は変わることがありますので、各プログラムや基地にご確認ください。")}</p><div class="cards">{"".join(card(r, vis_extra(r)) for r in onbase)}</div>'
    seen = set(ids)
    for en, ja, ms in groups:
        sub = sorted([r for r in off if r["municipality"] in ms and r["id"] not in seen], key=lambda r: r["name_en"].lower())
        if not sub: continue
        seen |= {r["id"] for r in sub}
        secs += f'<h2 class="region">{T(en, ja)} <small style="font-weight:400;color:var(--muted)">· {len(sub)}</small></h2><div class="cards">{"".join(card(r, vis_extra(r, "english", "🗣", 190)) for r in sub)}</div>'
    rest = sorted([r for r in off if r["id"] not in seen], key=lambda r: r["name_en"].lower())
    if rest: secs += f'<h2 class="region">{T("Elsewhere","その他の地域")} <small style="font-weight:400;color:var(--muted)">· {len(rest)}</small></h2><div class="cards">{"".join(card(r, vis_extra(r, "english", "🗣", 190)) for r in rest)}</div>'
    base_ms = {m for _, _, ms in groups[:3] for m in ms}
    gyms = " ".join(f'<a class="chip" href="{url("/areas/" + k[0] + "/" + k[1] + "/")}">{esc(T(cap(noun(k[1])) + " in " + MUNI_SLUGS[k[0]][1].split(" (")[0], MUNI_SLUGS[k[0]][0] + "の" + noun(k[1])))} · {len(v)}</a>'
                    for k, v in sorted(LAND.items(), key=lambda kv: -len(kv[1])) if k[0] in base_ms and k[1] in ("bjj", "mma", "boxing", "kickboxing", "krav-maga", "judo", "aikido"))
    secs += f'''<div class="prose"><h2 class="region">{T("More gyms in the base towns","基地周辺のその他のジム")}</h2><p>{T("These pages list every gym we know in each town. English support is not stated for most of them, so message ahead.","各町で把握しているジムの一覧です。多くは英語対応の有無が不明ですので、事前にメッセージで確認してください。")}</p></div><div class="pill-row">{gyms}</div>
<p style="margin-top:18px">{T("This guide is independent and is not affiliated with any installation, MWR or MCCS programme. Know a class that belongs here? ","このガイドは独立したもので、基地・MWR・MCCSとは関係ありません。ここに載せるべき教室をご存じですか？")}<a href="{url("/suggest-edit/")}">{T("Tell us","お知らせください")}</a>.</p>'''
    intro = T(f'''<p>Okinawa hosts a large US-military community, and many service members and families train in karate, kobudo, BJJ, boxing and more — on base and in the towns around it. This page pulls together {len(onbase)} on-base programmes and {len(off)} off-base places where English is confirmed or likely.</p>
<div class="callout info"><b>Good to know.</b> Off-base gyms are usually easiest to join: no base access needed, and many have English-speaking staff. Traditional karate dojo are rewarding but often work by introduction — see our <a href="{url("/start/")}">beginner guide</a> for phrases and etiquette. “Base towns” here means the municipalities around the main installations, not a distance guarantee.</div>''',
              f'''<p>沖縄には大きな米軍関係のコミュニティがあり、基地の中でも周辺の町でも、空手・古武道・BJJ・ボクシングなどを稽古する方が多くいます。このページでは、基地内のプログラム{len(onbase)}件と、基地外で英語対応が確認できた（または可能性のある）{len(off)}件をまとめています。</p>
<div class="callout info"><b>ご参考に。</b>基地外のジムは入場許可が不要で、英語スタッフがいるところも多く、入りやすい選択肢です。伝統空手道場は紹介制のことも多いため、表現例と礼儀は<a href="{url("/start/")}">初めての方へ</a>をご覧ください。ここでの「基地周辺の町」は主要な基地の周りの市町村を指し、距離を保証するものではありません。</div>''')
    topical_page("/military-families/", T("Martial arts near US bases in Okinawa — military families","米軍基地周辺の武道・格闘技｜沖縄の英語対応の道場・ジム"),
                 trim(T(f"On-base martial arts programmes and {len(off)} English-friendly dojo and gyms near Kadena, Foster, Futenma and the other bases in Okinawa.", f"基地内の武道プログラムと、嘉手納・フォスター・普天間など基地周辺の英語対応の道場・ジム{len(off)}件。")),
                 T("Martial arts near the US bases in Okinawa","米軍基地周辺の武道・格闘技"), T("On-base programmes and English-friendly places for service members and families","基地内プログラムと、軍関係者・ご家族向けの英語対応の場所"), intro, secs, T("Near US bases","基地周辺"), onbase + off)

# ---------------------------------------------------------------- style pages (Shorin-ryu, Goju-ryu, Uechi-ryu)
STYLES = [
 ("shorin-ryu", r"sh[oō]rin(?!ji)|kobayashi|matsubayashi|shobayashi", "Shorin-ryu", "少林流",
  "Shorin-ryu (少林流) is the large family of Okinawan karate that descends from the Shuri and Tomari traditions. It has several branches, each with its own organisation, including Kobayashi-ryu, Matsubayashi-ryu and Shobayashi-ryu. Stances are generally natural and upright, with an emphasis on speed and straight-line technique.",
  "少林流は、首里手・泊手の流れをくむ沖縄空手の大きな系統です。小林流、松林流、少林流（昭林流）など、団体ごとに分かれています。立ち方は自然で姿勢が高く、速さと直線的な動きが特徴とされます。"),
 ("goju-ryu", r"goj[uū]", "Goju-ryu", "剛柔流",
  "Goju-ryu (剛柔流) comes from the Naha-te tradition. The name means “hard–soft”: close-range technique, firm stances and deliberate breathing, using both circular and straight movements. Many dojo include strong body conditioning (kitae).",
  "剛柔流は、那覇手の系統の流派です。名称は「剛と柔」の意味で、近い間合い、しっかりした立ち方、呼吸法、円と直線の技が特徴です。体を鍛える「鍛え」を重視する道場も多くあります。"),
 ("uechi-ryu", r"uechi", "Uechi-ryu", "上地流",
  "Uechi-ryu (上地流) was founded by Uechi Kanbun and is based on a Chinese system he studied in Fuzhou. It is known for firm, close-range technique, body conditioning and a small set of kata.",
  "上地流は、上地完文が福州で学んだ中国の武術をもとに創始した流派です。近い間合いの技と体づくり、少数の型が特徴です。"),
 ("kobayashi-ryu", r"kobayashi", "Kobayashi-ryu", "小林流",
  "Kobayashi-ryu (小林流) is the branch of Shorin-ryu handed down from Chibana Chōshin (1885–1969), who learned Shuri-te from Itosu Ankō. Chibana's students went on to lead several large associations that are still active, among them Shorinkan, Shidokan and Kyudokan, so a dojo often gives both the style and its association name. Training centres on Shuri-te kata such as Naihanchi, Pinan, Passai and Kusanku.",
  "小林流は、首里手を糸洲安恒に学んだ知花朝信（1885〜1969）の流れをくむ少林流の一派です。知花の弟子たちが小林舘・志道館・究道館など、今も活動する大きな団体を率いるようになったため、道場は流派名と団体名を併せて名乗ることがよくあります。ナイハンチ、ピンアン、パッサイ、クーサンクーなど首里手の型が稽古の中心です。", "shorin-ryu"),
 ("matsubayashi-ryu", r"matsubayashi", "Matsubayashi-ryu", "松林流",
  "Matsubayashi-ryu (松林流) was founded in 1947 by Nagamine Shōshin (1907–1997). He named it after two 19th-century masters, Matsumura Sōkon of Shuri and Matsumora Kōsaku of Tomari, whose names share the character 松 (matsu, “pine”). It draws on both Shuri-te and Tomari-te and has a large following outside Japan.",
  "松林流は、長嶺将真（1907〜1997）が1947年に創始した流派です。首里の松村宗棍と泊の松茂良興作という19世紀の二人の名人にちなみ、両者の名に共通する「松」の字から名付けられました。首里手と泊手の両方の流れをくみ、海外にも多くの愛好者がいます。", "shorin-ryu"),
 ("shorinji-ryu", r"shorinji-ryu", "Shorinji-ryu", "少林寺流",
  "Okinawan Shorinji-ryu (少林寺流) is the line of Nakazato Jōen (1922–2010) of Chinen, which carries on the karate of Kyan Chōtoku; its organisation is known as Kyudokan (求道館) and is now led by the second sōke. Despite the similar name it is a karate style, unrelated to Shorinji Kempo, which is listed separately on this site.",
  "沖縄の少林寺流は、知念の仲里常延（1922〜2010）の流れで、喜屋武朝徳の空手を伝える流派です。団体は求道館として知られ、現在は二代目宗家が率いています。名前は似ていますが空手の流派で、このサイトで別に掲載している少林寺拳法とは関係ありません。", "shorin-ryu"),
 ("isshin-ryu", r"isshin", "Isshin-ryu", "一心流",
  "Isshin-ryu (一心流, “one heart”) was founded by Shimabuku Tatsuo (1908–1975), who drew on his Shorin-ryu and Goju-ryu teachers, and was named in 1956. It is known for its vertical-fist punch. Many American servicemen trained with Shimabuku in Okinawa in the 1950s and 60s, which is why the style has so many dojo in the United States. Its Okinawan headquarters is in Uruma.",
  "一心流は、島袋龍夫（1908〜1975）が少林流・剛柔流の師に学んだうえで創始し、1956年に名付けた流派です。縦拳の突きが特徴です。1950〜60年代に沖縄で島袋に学んだ多くの米兵によって広まり、アメリカに道場が多いことで知られます。沖縄の総本部はうるま市にあります。"),
 ("ryuei-ryu", r"ry[uū]ei", "Ryuei-ryu", "劉衛流",
  "Ryuei-ryu (劉衛流) traces back to Nakaima Norisato, who trained for several years in Fuzhou, China, in the 1800s. It was passed down privately within the Nakaima family and taught openly only from 1971, when Nakaima Kenkō began teaching outside the family and the name Ryuei-ryu came into use. It is known for its distinctive kata, including Anan, now often seen in competition, and for teaching weapons (kobudo) alongside empty-hand karate.",
  "劉衛流は、19世紀に中国・福州で数年間修行した仲井間憲里に始まる流派です。長く仲井間家の中だけで伝えられ、1971年に仲井間憲孝が一般に指導を始めた際に「劉衛流」の名が使われるようになりました。競技でもよく見られるアーナンなど独特の型と、空手と併せて古武道（武器術）を稽古することで知られています。"),
 ("okinawa-kenpo", r"okinawa kenpo", "Okinawa Kenpo", "沖縄拳法",
  "Okinawa Kenpo (沖縄拳法) is the line of Nakamura Shigeru (1891–1969) of Nago, who learned from Kuniyoshi Shinkichi among others and is credited with starting bogu kumite, sparring in protective armour, in post-war Okinawa. The style is still associated with armoured sparring alongside kata, and several dojo also teach kobudo.",
  "沖縄拳法は、名護の中村茂（1891〜1969）の流れをくむ流派です。国吉真吉らに学び、戦後の沖縄で防具を着けて行う組手（防具付き組手）を始めた人物とされています。今も防具組手と結びつけて語られることが多く、型に加えて古武道を稽古する道場もあります。"),
 ("motobu-udundi", r"udun", "Motobu Udun-di", "本部御殿手",
  "Motobu Udun-di (本部御殿手) is the martial art handed down in the Motobu Udun, a noble household of the Ryukyu Kingdom. Uehara Seikichi (1904–2004) learned it from Motobu Chōyū, named his school Motobu-ryu in 1961 and opened the art to the public in 1970. It combines strikes and kicks with tuite (joint locks and throws) and a range of weapons.",
  "本部御殿手は、琉球王国の名家・本部御殿に伝わった武術です。上原清吉（1904〜2004）が本部朝勇から受け継ぎ、1961年に本部流と名付け、1970年に一般に公開しました。突き蹴りに加え、取手（関節技・投げ）と多様な武器術を含みます。"),
]
STYLE_PARENT = {x[0]: x[6] for x in STYLES if len(x) > 6}
STYLE_MIN = 3
STYLE_PLACES = {x[0]: [r for r in PLACES if (r["verification"] != "C" or CFG["index_roster_pages"]) and re.search(x[1], r["style"], re.I)] for x in STYLES}

def style_chips():
    return " ".join(f'<a class="chip" href="{url("/styles/" + x[0] + "/")}">{esc(T(x[2] + " in Okinawa", "沖縄の" + x[3]))} · {len(STYLE_PLACES[x[0]])}</a>' for x in STYLES if len(STYLE_PLACES[x[0]]) >= STYLE_MIN)
def guide_line():
    return f'<p class="sub" style="font-size:.92rem">{T("Planning a visit? See", "訪れる前に：")} <a href="{url("/guides/where-to-train-karate/")}">{T("where to train karate in Okinawa", "沖縄で空手を稽古するには")}</a> {T("and", "と")} <a href="{url("/guides/dojo-etiquette/")}">{T("dojo etiquette", "道場での礼儀作法")}</a> · <a href="{url("/guides/training-costs/")}">{T("what training costs", "月謝・料金の目安")}</a>.</p>'
def art_extra(s):
    if s not in ("karate", "kobudo", "kyokushin"): return ""
    sc = style_chips() if s in ("karate", "kobudo") else ""
    return (f'<h2 class="region">{T("Karate styles", "流派から探す")}</h2><div class="pill-row" style="margin:10px 0 6px">{sc} <a class="chip" href="{url("/guides/okinawan-karate-styles/")}">{T("Styles explained", "流派ガイド")}</a></div>' if sc else "") + guide_line()

def build_style(x):
    slug, pat, en, ja, d_en, d_ja = x[:6]
    parent = next((y for y in STYLES if y[0] == STYLE_PARENT.get(slug)), None)
    rs = sorted(STYLE_PLACES[slug], key=lambda r: ({"A": 0, "B": 1, "D": 2}.get(r["verification"], 3), r["name_en"].lower()))
    n = len(rs); nm = ja if LANG == "ja" else en
    chk = sum(1 for r in rs if r["verification"] == "A")
    mc = Counter(r["municipality"] for r in rs if r["municipality"])
    area_chips = " ".join(f'<a class="chip" href="{url("/areas/" + m + "/")}">{esc(MUNI_SLUGS[m][0] if LANG == "ja" else MUNI_SLUGS[m][1].split(" (")[0])} · {c}</a>' for m, c in mc.most_common())
    branch = ""
    if slug == "shorin-ryu":
        bs = [("Kobayashi", "小林流", r"kobayashi"), ("Matsubayashi", "松林流", r"matsubayashi"), ("Shobayashi", "昭林流・少林流", r"shobayashi")]
        parts = [(T(a, b), sum(1 for r in rs if re.search(c, r["style"], re.I)), a.lower() + "-ryu") for a, b, c in bs]
        parts = [(a, k, sl) for a, k, sl in parts if k]
        lk = lambda a, sl: f'<a href="{url("/styles/" + sl + "/")}">{esc(a)}</a>' if sl in STYLE_PLACES else esc(a)
        if parts: branch = "<p>" + T("Branches named in the listings: ", "掲載で流派名が分かる分派：") + T(", ", "、").join(f"{lk(a, sl)} ({k})" for a, k, sl in parts) + T(". Many listings give only “Shorin-ryu”.", "。「少林流」とだけ記載のものも多くあります。") + "</p>"
    p1 = T(f"{n} {en} dojo in Okinawa are listed on this page" + (f", {chk} of them checked against the operator's own page in October–November 2026" if chk else "") + ".",
           f"沖縄の{ja}の道場を{n}件掲載しています" + (f"（うち{chk}件は2026年10〜11月に運営者の公式ページで確認済み）" if chk else "") + "。")
    note = T("Lineages and histories differ between schools and are sometimes disputed; treat this as orientation, not a ruling. See", "系統や歴史は流派により異なり、諸説あります。目安としてご覧ください。")
    intro = f'<div class="prose" style="margin:8px 0 18px"><p>{esc(d_ja if LANG == "ja" else d_en)}</p>{branch}</div>{glance(rs, f"{n} {en} dojo in Okinawa are listed", f"沖縄の{ja}の道場は{n}か所掲載")}<div class="prose" style="margin:0 0 18px"><p class="sub">{note} <a href="{url("/guides/okinawan-karate-styles/")}">{T("Okinawan karate styles explained", "沖縄の空手・古武道の流派ガイド")}</a>{T(" and", "・")} <a href="{url("/guides/where-to-train-karate/")}">{T("where to train", "稽古の始め方")}</a>.</p></div>'
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/arts/karate/")}">{esc(dname("karate"))}</a> › {f'<a href="{url("/styles/" + parent[0] + "/")}">{esc(T(parent[2], parent[3]))}</a> › ' if parent else ""}{esc(nm)}</div>
<span class="kanji" lang="ja">{esc(ja)}</span><h1>{esc(T(en + " karate in Okinawa", "沖縄の" + ja + "の道場"))}</h1>{intro}
<h2 class="region">{T("By area","地域別")}</h2><div class="pill-row" style="margin:10px 0 18px">{area_chips}</div>
<h2 class="region">{T("All listings","すべての掲載")}</h2><div class="cards">{"".join(card(r, vis_extra(r)) for r in rs)}</div></div>'''
    top = T(", ", "、").join(esc(MUNI_SLUGS[m][0] if LANG == "ja" else MUNI_SLUGS[m][1].split(" (")[0]) for m, c in mc.most_common(3))
    page(f"/styles/{slug}/", T(f"{en} karate in Okinawa — {n} dojo to train", f"沖縄の{ja}｜道場{n}か所"),
         trim(T(f"{n} {en} dojo in Okinawa with addresses, phone numbers, trial-class and English notes. Most are in {top}.", f"沖縄の{ja}の道場{n}件。住所・電話・体験や英語対応の情報つき。{top}など。")),
         body, jsonld=itemlist(rs, nm), crumbs=[(T("Home","ホーム"), "/"), (dname("karate"), "/arts/karate/")] + ([(T(parent[2], parent[3]), "/styles/" + parent[0] + "/")] if parent else []) + [(T(en, ja), None)])

# ---------------------------------------------------------------- near-base pages (distance from each US installation)
BASES = [
 ("kadena-air-base", "Kadena Air Base", "嘉手納基地", 26.3558, 127.7675,
  "Kadena Air Base is the US Air Force's main base on Okinawa, spread across Kadena Town, Okinawa City and Chatan.",
  "嘉手納基地は沖縄の米空軍の主要な基地で、嘉手納町・沖縄市・北谷町にまたがっています。"),
 ("camp-foster", "Camp Foster", "キャンプ・フォスター（瑞慶覧）", 26.2930, 127.7760,
  "Camp Foster (Camp Zukeran) is a large Marine Corps base in central Okinawa, spanning parts of Ginowan, Chatan, Kitanakagusuku and Okinawa City.",
  "キャンプ・フォスター（キャンプ瑞慶覧）は沖縄本島中部の大きな海兵隊の基地で、宜野湾市・北谷町・北中城村・沖縄市にまたがっています。"),
 ("mcas-futenma", "MCAS Futenma", "普天間飛行場", 26.2742, 127.7558,
  "Marine Corps Air Station Futenma sits in the middle of Ginowan, a short drive from Camp Foster.",
  "普天間飛行場は宜野湾市の中央にあり、キャンプ・フォスターから車ですぐの距離です。"),
 ("camp-kinser", "Camp Kinser", "キャンプ・キンザー（牧港補給地区）", 26.2560, 127.7030,
  "Camp Kinser is on the coast of Urasoe, just north of Naha, so the capital's many dojo are within easy reach.",
  "キャンプ・キンザーは那覇市のすぐ北、浦添市の海沿いにあり、那覇の多くの道場にも通いやすい位置です。"),
 ("camp-courtney", "Camp Courtney", "キャンプ・コートニー", 26.3920, 127.8560,
  "Camp Courtney is on the east coast in Uruma.",
  "キャンプ・コートニーは東海岸のうるま市にあります。"),
 ("camp-hansen", "Camp Hansen", "キャンプ・ハンセン", 26.4560, 127.9140,
  "Camp Hansen is in Kin, in the north-central part of the main island, where options are fewer and farther apart.",
  "キャンプ・ハンセンは本島中北部の金武町にあり、周辺の選択肢は少なく、距離も離れています。"),
]
def _km(a, b, c, d):
    p = math.radians
    return 2 * 6371 * math.asin(math.sqrt(math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2))
def base_places(b):
    rs = [r for r in PLACES if (r["verification"] != "C" or CFG["index_roster_pages"]) and r["lat"] and r["lon"]]
    ds = sorted(((_km(b[3], b[4], float(r["lat"]), float(r["lon"])), r) for r in rs), key=lambda x: (x[0], x[1]["name_en"].lower()))
    for rad in (5, 8, 12, 15):
        sel = [(d, r) for d, r in ds if d <= rad]
        if len(sel) >= 12: return rad, sel
    return rad, sel
NEAR = {b[0]: base_places(b) for b in BASES}
NEAR = {k: v for k, v in NEAR.items() if len(v[1]) >= 5}

def near_chips():
    return " ".join(f'<a class="chip" href="{url("/near/" + b[0] + "/")}">{esc(T("Near " + b[1], b[2] + "周辺"))} · {len(NEAR[b[0]][1])}</a>' for b in BASES if b[0] in NEAR)

def build_near(b):
    slug, en, ja, la, lo, d_en, d_ja = b
    rad, sel = NEAR[slug]
    nm = T(en, ja)
    engl = [(d, r) for d, r in sel if r["eng_level"]]
    gyms = [(d, r) for d, r in sel if set(r["disc"]) & {"bjj", "mma", "boxing", "kickboxing", "krav-maga"}]
    arts = Counter(dd for _, r in sel for dd in r["disc"] if dd in DISC)
    top = T(", ", "、").join(f"{dname(k)} ({v})" for k, v in arts.most_common(5))
    def ex(d, r):
        return f'<p class="sub" style="margin:8px 0 0;font-size:.86rem">🚗 {T(f"About {d:.1f} km from {en} (straight line)", f"{ja}から直線で約{d:.1f} km")}</p>' + vis_extra(r, "english", "🗣", 150)
    p1 = T(f"{len(sel)} dojo, gyms and clubs are within about {rad} km of {en} (straight-line distance from the middle of the base; the drive from your gate will differ). Arts: {top}.",
           f"{ja}から約{rad} km以内（基地の中心からの直線距離。実際のゲートからの道のりとは異なります）に、道場・ジム・クラブが{len(sel)}件あります。種目：{top}。")
    p2 = T(f"{len(engl)} of them are marked English-friendly or likely English-friendly, and {len(gyms)} are BJJ, MMA, boxing, kickboxing or Krav Maga gyms, which are often the easiest to join.",
           f"そのうち英語対応（または可能性あり）は{len(engl)}件、ブラジリアン柔術・総合格闘技・ボクシング・キックボクシング・クラヴ・マガのジムは{len(gyms)}件です。")
    secs = ""
    if engl:
        secs += f'<h2 class="region">{T("English-friendly, nearest first", "英語対応（近い順）")} <small style="font-weight:400;color:var(--muted)">· {len(engl)}</small></h2><div class="cards">{"".join(card(r, ex(d, r)) for d, r in engl)}</div>'
    rest = [(d, r) for d, r in sel if not r["eng_level"]]
    if rest:
        secs += f'<h2 class="region">{T("Everything else, nearest first", "そのほか（近い順）")} <small style="font-weight:400;color:var(--muted)">· {len(rest)}</small></h2><p class="sub">{T("English support is not stated for these. Many traditional dojo still welcome newcomers who ask politely; see the", "英語対応の記載はありません。礼儀正しく尋ねれば受け入れてくれる伝統道場も多くあります。")} <a href="{url("/guides/dojo-etiquette/")}">{T("dojo etiquette guide", "道場での礼儀作法")}</a>.</p><div class="cards">{"".join(card(r, ex(d, r)) for d, r in rest)}</div>'
    others = " ".join(f'<a class="chip" href="{url("/near/" + x[0] + "/")}">{esc(T("Near " + x[1], x[2] + "周辺"))} · {len(NEAR[x[0]][1])}</a>' for x in BASES if x[0] in NEAR and x[0] != slug)
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/military-families/")}">{T("Near US bases","基地周辺")}</a> › {esc(nm)}</div>
<h1>{esc(T("Martial arts near " + en, ja + "周辺の武道・格闘技"))}</h1>
<div class="prose" style="margin:8px 0 18px"><p>{esc(d_ja if LANG == "ja" else d_en)}</p><p>{esc(p1)}</p><p>{esc(p2)}</p>
<div class="callout info"><b>{T("Base access:", "基地への入場：")}</b> {T("on-base programmes need installation access, and rules change. Off-base gyms need no access and are open to everyone. This guide is independent and not affiliated with any installation, MWR or MCCS.", "基地内のプログラムには入場許可が必要で、規則は変わることがあります。基地外のジムは入場許可なしで誰でも利用できます。このガイドは独立したもので、基地・MWR・MCCSとは関係ありません。")}</div></div>
{secs}
<h2 class="region">{T("Other bases", "ほかの基地周辺")}</h2><div class="pill-row" style="margin:10px 0 18px">{others} <a class="chip" href="{url("/military-families/")}">{T("All on-base programmes and English-friendly gyms", "基地内プログラムと英語対応の一覧")}</a></div></div>'''
    page(f"/near/{slug}/", T(f"Martial arts near {en} — {len(sel)} dojo & gyms within {rad} km", f"{ja.split('（')[0]}周辺の武道・格闘技｜{rad}km圏内の道場・ジム{len(sel)}件"),
         trim(T(f"{len(sel)} dojo and gyms within {rad} km of {en}, nearest first: {top}. {len(engl)} English-friendly. Addresses, phones and trial info.", f"{ja}から{rad} km圏内の道場・ジム{len(sel)}件を近い順に掲載。{top}。英語対応{len(engl)}件。")),
         body, jsonld=itemlist([r for _, r in sel], T("Martial arts near " + en, ja + "周辺の武道・格闘技")),
         crumbs=[(T("Home","ホーム"), "/"), (T("Near US bases","基地周辺"), "/military-families/"), (nm, None)])

def guide_events(g):
    out = []
    for e in g.get("events", []):
        if e["end"][:10] < TODAY: continue
        out.append({"@context": "https://schema.org", "@type": "Event", "name": T(e["name_en"], e["name_ja"]),
                    "startDate": e["start"], "endDate": e["end"], "eventStatus": "https://schema.org/EventScheduled",
                    "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "isAccessibleForFree": True,
                    "location": {"@type": "Place", "name": T(e["place_en"], e["place_ja"]),
                                 "address": {"@type": "PostalAddress", "streetAddress": e["street"], "addressLocality": e["locality"], "addressRegion": "Okinawa", "addressCountry": "JP"}},
                    "image": [CFG["base_url"] + "/assets/og.png"], "url": e["url"],
                    "organizer": {"@type": "Organization", "name": "Okinawa Karate Event Secretariat", "url": "https://karate-event.jp/"},
                    "description": T(g["en"]["desc"], g["ja"]["desc"])})
    return out

# ---------------------------------------------------------------- children's classes
KIDS_RE = re.compile(r"\bkids?\b|child|youth|junior|少年|子ども|子供|児童|ジュニア|キッズ|小学|中学", re.I)
def kid_field(r):
    for f in ("visitors", "hours", "notes", "style", "name_en", "name_ja"):
        if r.get(f) and KIDS_RE.search(r[f]): return r[f]
    return ""
KIDS = sorted([r for r in PLACES if (r["verification"] != "C" or CFG["index_roster_pages"]) and kid_field(r)], key=lambda r: (r["region"], r["verification"], r["name_en"].lower()))

def build_kids():
    rs = KIDS; n = len(rs)
    arts = Counter(d for r in rs for d in r["disc"] if d in DISC)
    top = T(", ", "、").join(f"{dname(k)} ({v})" for k, v in arts.most_common(6))
    def ex(r):
        txt = kid_field(r)
        if txt in (r["name_en"], r["name_ja"]): return ""
        if LANG == "ja" and not re.search(r"[぀-ヿ一-鿿]", txt): return ""
        return f'<p class="sub" style="margin:8px 0 0;font-size:.86rem">🧒 {esc(trim(txt, 170))}</p>'
    secs = []
    for key, label in REGIONS:
        sub = [r for r in rs if r.get("region") == key]
        if sub: secs.append(f'<h2 class="region">{esc(REGIONS_JA[key] if LANG == "ja" else label)} <small style="font-weight:400;color:var(--muted)">· {len(sub)}</small></h2><div class="cards">{"".join(card(r, ex(r)) for r in sub)}</div>')
    intro = T(f'''<p>Martial arts are one of the most popular after-school activities in Okinawa. This page lists {n} dojo, clubs and gyms whose listing mentions classes for children or youth: {top}.</p>
<p>Many karate dojo teach children too, even when their listing does not say so, so do not rule out a dojo near you because it is missing here. Browse the <a href="{url("/arts/karate/")}">karate list</a> or <a href="{url("/areas/")}">your area</a> and ask.</p>
<div class="callout info"><b>Questions to ask before you join</b><ul style="margin:.4em 0 0"><li>From what age do they take children, and is there a separate kids' class?</li><li>Monthly fee (月謝), joining fee, uniform cost and sports insurance (スポーツ保険).</li><li>Whether parents can watch, and whether they need to help with events or tournaments.</li><li>Whether they can explain things in English, if your child does not speak Japanese.</li></ul></div>
<p>Typical monthly fees for kids' classes are in our <a href="{url("/guides/training-costs/")}">training costs guide</a>.</p>
<p>Most kids' classes run on weekday evenings after school, and schedules change in school holidays. A trial visit (見学, <i>kengaku</i>) is the usual first step; see <a href="{url("/guides/dojo-etiquette/")}">dojo etiquette</a> and our <a href="{url("/start/")}">beginner guide</a> for phrases.</p>''',
              f'''<p>沖縄では、武道は放課後の習い事として特に人気があります。このページでは、子ども・少年向けのクラスがあると記載されている道場・クラブ・ジム{n}件を紹介します（{top}）。</p>
<p>記載がなくても、子どもを指導している空手道場は多くあります。このページにないからといって候補から外さず、<a href="{url("/arts/karate/")}">空手の一覧</a>や<a href="{url("/areas/")}">お住まいの地域</a>から探して問い合わせてみてください。</p>
<div class="callout info"><b>入会前に確認したいこと</b><ul style="margin:.4em 0 0"><li>何歳から受け入れているか、子ども向けのクラスがあるか。</li><li>月謝・入会金・道着代・スポーツ保険。</li><li>保護者の見学や、大会・行事の手伝いが必要か。</li><li>日本語が得意でないお子さんの場合、英語での説明ができるか。</li></ul></div>
<p>キッズクラスの月謝の目安は<a href="{url("/guides/training-costs/")}">月謝・料金の目安</a>をご覧ください。</p>
<p>子ども向けのクラスは平日の放課後〜夕方が多く、学校の長期休みには日程が変わることがあります。まずは見学をお願いするのが一般的です。<a href="{url("/guides/dojo-etiquette/")}">道場での礼儀作法</a>や<a href="{url("/start/")}">初めての方へ</a>もご覧ください。</p>''')
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {T("Kids' classes","子ども向け教室")}</div>
<span class="kanji" lang="ja">子ども</span><h1>{esc(T("Kids' martial arts classes in Okinawa", "沖縄の子ども向け武道・格闘技教室"))}</h1><p class="sub">{T(f"{n} dojo and clubs that mention children's or youth classes", f"子ども・少年向けクラスの記載がある道場・クラブ{n}件")}</p>
<div class="prose">{intro}</div>{"".join(secs)}</div>'''
    page("/kids/", T(f"Kids' martial arts classes in Okinawa — {n} dojo & clubs", f"沖縄の子ども向け武道教室｜空手・剣道・柔道など{n}件"),
         trim(T(f"{n} dojo and clubs in Okinawa with children's or youth classes: {top}. What to ask before joining, fees and schedules.", f"子ども向け・少年クラスのある沖縄の道場・クラブ{n}件。入会前に確認したいことや月謝の目安も。")),
         body, jsonld=itemlist(rs, T("Kids' martial arts classes in Okinawa", "沖縄の子ども向け武道教室")), crumbs=[(T("Home","ホーム"), "/"), (T("Kids' classes","子ども向け教室"), None)])

def build_guides():
    def res(h): return re.sub(r"@@(/[^@]*)@@", lambda m: url(m.group(1)), h)
    li = LANG
    items = ""
    for g in GUIDES:
        c = g[li]
        items += f'<a class="art-card" href="{url("/guides/"+g["slug"]+"/")}"><span class="name">{esc(c["h1"])}</span><p>{esc(c["desc"])}</p></a>'
    body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › {T("Guides","ガイド")}</div><h1>{T("Guides to martial arts in Okinawa","沖縄の武道ガイド")}</h1><p class="sub">{T("Practical, plain-language guides for visitors, new residents and beginners.","旅行者・移住者・初心者のための、わかりやすい実用ガイドです。")}</p><div class="cards">{items}</div></div>'''
    page("/guides/", T("Okinawa martial arts guides — karate, etiquette, styles","沖縄の武道ガイド｜空手・道場の礼儀・流派"), T("Practical guides to karate and martial arts in Okinawa: where to train, dojo etiquette, styles explained, and Karate Day.","沖縄で空手・武道を始めるための実用ガイド。稽古できる場所、道場の礼儀、流派の解説、空手の日。"), body,
         crumbs=[(T("Home","ホーム"), "/"), (T("Guides","ガイド"), None)])
    for g in GUIDES:
        c = g[li]
        src = ""
        if c.get("sources"):
            src = f'<h2>{T("Sources","出典")}</h2><ul>' + "".join(f'<li><a href="{esc(u)}" rel="noopener" target="_blank">{esc(n)}</a></li>' for n, u in c["sources"]) + "</ul>"
        body = f'''<div class="wrap pagehead"><div class="crumbs"><a href="{url("/")}">{T("Home","ホーム")}</a> › <a href="{url("/guides/")}">{T("Guides","ガイド")}</a> › {esc(c["h1"])}</div><h1>{esc(c["h1"])}</h1><p class="sub">{esc(c["sub"])}</p>
<div class="prose">{res(c["body"])}{src}<p class="sub">{T("Published","公開")} {g["date"]} · {T("Updated","更新")} {g["updated"]}. {T("Spot an error? ","誤りを見つけたら ")}<a href="{url("/suggest-edit/")}">{T("Tell us","お知らせください")}</a>.</p></div></div>'''
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": c["h1"], "description": c["desc"], "inLanguage": li,
              "datePublished": g["date"], "dateModified": g["updated"], "mainEntityOfPage": CFG["base_url"] + ("/ja" if li == "ja" else "") + "/guides/" + g["slug"] + "/",
              "author": {"@type": "Organization", "name": CFG["site_name"], "url": CFG["base_url"] + "/"}, "publisher": {"@type": "Organization", "name": CFG["site_name"], "url": CFG["base_url"] + "/"}}
        page("/guides/" + g["slug"] + "/", c["title"], c["desc"], body, jsonld=[ld] + guide_events(g), og_type="article",
             crumbs=[(T("Home","ホーム"), "/"), (T("Guides","ガイド"), "/guides/"), (c["h1"], None)])

def build_language():
    build_home(); build_arts_index(); build_areas(); build_find(); build_map(); build_start(); build_about(); build_sources(); build_suggest(); build_dojos(); build_privacy(); build_english(); build_visitors(); build_military(); build_guides()
    for x in STYLES:
        if len(STYLE_PLACES[x[0]]) >= STYLE_MIN: build_style(x)
    build_kids()
    for b in BASES:
        if b[0] in NEAR: build_near(b)
    for d in DISC.values():
        if by_disc[d["slug"]]: build_art(d)
    for s in {r["municipality"] for r in ROWS if r["municipality"]}: build_area(s)
    for m, d in LAND: build_landing(m, d)
    for r in ROWS: build_listing(r)

def main():
    global LANG
    if DIST.exists(): shutil.rmtree(DIST)
    DIST.mkdir()
    build_static(); build_404(); sitemap()
    for LANG in ("en", "ja"):
        build_language()
    import llms; llms.build(sys.modules[__name__])
    print("pages:", sum(1 for _ in DIST.rglob("index.html")), "places:", len(PLACES), "arts:", len(ARTS_WITH))

if __name__ == "__main__":
    main()
