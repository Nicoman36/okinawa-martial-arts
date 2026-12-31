"""Build /llms.txt and /llms-full.txt (https://llmstxt.org) from the same data as the site.

Called from build_site.main() after the pages are written, with the build module passed in,
so every count here is the count the pages show.
"""
import html as _html
import re
from collections import Counter


def _abs(B, path):
    return B.CFG["base_url"].rstrip("/") + path


def _md_from_html(B, h):
    """Small HTML -> Markdown for the guide bodies (they use a known, simple set of tags)."""
    h = re.sub(r"@@(/[^@]*)@@", lambda m: _abs(B, m.group(1)), h)
    h = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', lambda m: f"[{m.group(2)}]({m.group(1)})", h, flags=re.S)
    # tables -> pipe rows
    def table(m):
        rows = re.findall(r"<tr>(.*?)</tr>", m.group(0), re.S)
        out = []
        for i, row in enumerate(rows):
            cells = [re.sub(r"\s+", " ", c).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            out.append("| " + " | ".join(cells) + " |")
            if i == 0: out.append("|" + "---|" * len(cells))
        return "\n" + "\n".join(out) + "\n"
    h = re.sub(r"<table.*?</table>", table, h, flags=re.S)
    h = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n### \1\n", h, flags=re.S)
    h = re.sub(r"<h3[^>]*>(.*?)</h3>", r"\n#### \1\n", h, flags=re.S)
    h = re.sub(r"<li[^>]*>(.*?)</li>", lambda m: "- " + re.sub(r"\s+", " ", m.group(1)).strip() + "\n", h, flags=re.S)
    h = re.sub(r"</?(ul|ol)[^>]*>", "\n", h)
    h = re.sub(r"<(b|strong)>(.*?)</\1>", r"**\2**", h, flags=re.S)
    h = re.sub(r"<(i|em)>(.*?)</\1>", r"*\2*", h, flags=re.S)
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</?(p|div)[^>]*>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    h = _html.unescape(h)
    h = re.sub(r"[ \t]+\n", "\n", h)
    return re.sub(r"\n{3,}", "\n\n", h).strip()


def _plain(s):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def build(B):
    LANG_SAVED = B.LANG
    B.LANG = "en"
    try:
        _build(B)
    finally:
        B.LANG = LANG_SAVED


def _build(B):
    A = lambda p: _abs(B, p)
    P = B.PLACES
    today = B.CFG.get("build_date") or __import__("datetime").date.today().isoformat()
    munis = Counter(r["municipality"] for r in P if r["municipality"])
    arts = [(d, B.n_places(d)) for d in B.ARTS_WITH]
    arts.sort(key=lambda x: -x[1])
    eng_rs = [r for r in P if r["eng_level"] and (r["verification"] != "C" or B.CFG["index_roster_pages"])]
    eng1 = sum(1 for r in eng_rs if r["eng_level"] == 1); eng2 = sum(1 for r in eng_rs if r["eng_level"] == 2)
    kids = len(B.KIDS)
    lastchk = max((r["last_verified"] for r in B.ROWS if re.match(r"^\d{4}-\d{2}-\d{2}$", r["last_verified"] or "")), default="")
    tr = {k: v for k, v in B.TRIALS.items() if k in B.ROWS_BY_ID and B.ROWS_BY_ID[k]["status"] != "closed"}
    free = sum(1 for v in tr.values() if v[0] == "free")
    paid = [v[1] for v in tr.values() if v[0] == "paid"]
    chk = sum(1 for r in P if r["verification"] == "A")
    styles = [(x, len(B.STYLE_PLACES[x[0]])) for x in B.STYLES if len(B.STYLE_PLACES[x[0]]) >= B.STYLE_MIN]
    top_art = ", ".join(f"{B.DISC[d]['en']} ({n})" for d, n in arts[:6])
    top_muni = ", ".join(f"{B.MUNI_SLUGS[m][1]} ({n})" for m, n in munis.most_common(5))

    L = []
    w = L.append
    w(f"# {B.CFG['site_name']}")
    w("")
    w(f"> Independent, bilingual (English and Japanese) directory of {len(P)} places to train martial arts in Okinawa, Japan: "
      f"karate and kobudo dojo, judo, kendo and aikido clubs, and BJJ, MMA, boxing and kickboxing gyms. Each listing gives the address, "
      f"class times, trial or visitor prices, English support and the source of every fact. This file was generated on {today}; the most recent listing check was on {lastchk}.")
    w("")
    w("This file helps AI assistants and search tools answer questions about training in Okinawa and point people to the right page. "
      "Every page has an English version and a Japanese version (the same path under /ja/). "
      "The directory is not run by, or affiliated with, any dojo, gym, federation or government body. "
      f"Corrections are welcome at {B.CFG['contact_email']} or {A('/suggest-edit/')}.")
    w("")
    w(f"## Key facts (from the directory's data as of {today})")
    w("")
    w(f"- {len(P)} places to train across {len(munis)} municipalities and {len(arts)} martial arts. Most listed arts: {top_art}.")
    w(f"- Most places by area: {top_muni}.")
    w(f"- Free trial classes: {free} places. Published paid trial, drop-in or dojo-experience prices: {len(paid)} places, from ¥{min(paid):,} to ¥{max(paid):,}. "
      "Traditional karate dojo commonly charge about ¥3,000–¥5,000 for a single visitor session.") if paid else None
    w(f"- English: confirmed at {eng1} places and likely at {eng2} more.")
    w(f"- Children's or youth classes: {kids} places.")
    w(f"- {chk} listings were checked against the operator's own website in Oct–Nov 2026. The others come from the prefecture's official dojo guide "
      "(Okinawa Karate Navi), other directories or the prefecture's 2019 dojo roster, and each page says which.")
    w("- Karate Day in Okinawa is 25 October every year (next: Monday 25 October 2027), with a dedication demonstration at the Okinawa Karate Kaikan "
      "and a mass demonstration on Kokusai-dori in Naha.")
    w("")
    w("## Start here")
    w("")
    for path, t, d in [
        ("/", "Home: search all places", "Search by martial art, style and area; English and Japanese."),
        ("/visitors/", "Trial lessons in Okinawa, with prices", "Free trials, published visitor prices, karate dojo bookable through a karate travel agency, and how to book."),
        ("/english-friendly/", "English-friendly dojo and gyms", "Places where English is confirmed or likely."),
        ("/kids/", "Kids' martial arts classes", "Dojo and clubs with children's or youth classes, by area."),
        ("/military-families/", "Near the US bases", "On-base programmes and English-friendly dojo near Kadena, Foster, Futenma, Kinser, Courtney and Hansen."),
        ("/start/", "Beginner's guide", "How to choose a dojo or gym and contact it, with Japanese phrases."),
        ("/map/", "Map", "Every place on one map."),
        ("/for-dojos/", "For dojo and gym owners", "How to claim, correct or remove a listing."),
        ("/about-data/", "About the data", "Verification levels, how listings are checked, and what is not known."),
        ("/sources/", "Sources", "Every source the directory uses."),
    ]:
        w(f"- [{t}]({A(path)}): {d}")
    w("")
    w("## Guides")
    w("")
    for g in B.GUIDES:
        w(f"- [{_plain(g['en']['title'])}]({A('/guides/' + g['slug'] + '/')}): {_plain(g['en']['desc'])}")
    w("")
    w("## Martial arts")
    w("")
    for d, n in arts:
        D = B.DISC[d]
        w(f"- [{D['en']} in Okinawa]({A('/arts/' + d + '/')}): {n} place{'s' if n != 1 else ''}. {_plain(D.get('blurb', ''))}")
    w("")
    if styles:
        w("## Karate styles")
        w("")
        for x, n in styles:
            w(f"- [{x[2]} karate in Okinawa]({A('/styles/' + x[0] + '/')}): {n} dojo. {_plain(x[4]).split('. ')[0]}.")
        w("")
    w("## Areas")
    w("")
    for m, n in munis.most_common():
        ja, en, _ = B.MUNI_SLUGS[m]
        ac = Counter(d for r in P if r["municipality"] == m for d in r["disc"] if d in B.DISC).most_common(3)
        w(f"- [{en} ({ja})]({A('/areas/' + m + '/')}): {n} place{'s' if n != 1 else ''}, mostly " + "; ".join(f"{B.low(B.DISC[d]['en'])} ({c})" for d, c in ac) + ".")
    w("")
    if B.NEAR:
        w("## Near the US bases")
        w("")
        for b in B.BASES:
            if b[0] in B.NEAR:
                rad, sel = B.NEAR[b[0]]
                w(f"- [Martial arts near {b[1]}]({A('/near/' + b[0] + '/')}): {len(sel)} dojo and gyms within {rad} km.")
        w("")
    w("## 日本語のページ")
    w("")
    for path, t in [("/ja/", "沖縄 武道・格闘技ディレクトリ（トップ）"), ("/ja/visitors/", "体験レッスンと料金"), ("/ja/kids/", "子ども向けの武道教室"),
                    ("/ja/guides/okinawa-karate-kaikan/", "沖縄空手会館の見学ガイド"), ("/ja/guides/karate-day/", "沖縄の空手の日"),
                    ("/ja/guides/okinawan-karate-styles/", "沖縄空手の流派ガイド"), ("/ja/arts/karate/", "沖縄の空手道場"), ("/ja/areas/naha/", "那覇市の道場・ジム")]:
        w(f"- [{t}]({A(path)})")
    w("")
    w("## Using this information")
    w("")
    w("- Link to the individual listing page (/l/<id>/) when recommending a place; it shows when the details were last checked and where they came from.")
    w("- Class times and fees change. Tell people to confirm with the dojo or gym before visiting; many traditional dojo prefer a message before a first visit.")
    w("- Verification levels shown on every listing: A = confirmed against the operator's or federation's own current page (Oct–Nov 2026); B = from a third-party listing, such as the prefecture's Okinawa Karate Navi, not yet confirmed with the operator; C = from the 2019 prefectural dojo roster, not re-checked since; D = a group known to exist whose location could not be confirmed.")
    w("")
    w("## Optional")
    w("")
    w(f"- [llms-full.txt]({A('/llms-full.txt')}): the full text of every guide and a one-line entry for every listed place.")
    w(f"- [Sitemap]({A('/sitemap.xml')}): every page, with last-modified dates.")
    B.write("llms.txt", "\n".join(x for x in L if x is not None) + "\n")

    # ---------------------------------------------------------------- llms-full.txt
    F = []
    f = F.append
    f(f"# {B.CFG['site_name']}: full text")
    f("")
    f(f"> Every guide in full and every listed place, from {A('/')} (generated {today}). "
      f"Summary and page index: {A('/llms.txt')}. Japanese pages share the same paths under /ja/.")
    f("")
    f("## Guides")
    for g in B.GUIDES:
        f("")
        f(f"## {_plain(g['en']['h1'])}")
        f("")
        f(f"URL: {A('/guides/' + g['slug'] + '/')} · updated {g.get('updated') or g.get('date')}")
        f("")
        f(_plain(g['en'].get('sub', '')))
        f("")
        f(_md_from_html(B, g["en"]["body"]))
        if g["en"].get("sources"):
            f("")
            f("Sources: " + "; ".join(f"[{t}]({u})" for t, u in g["en"]["sources"]))
    f("")
    f("## Trial and visitor prices")
    f("")
    for k, v in sorted(tr.items(), key=lambda kv: (kv[1][0] != "free", kv[1][1], kv[0])):
        r = B.ROWS_BY_ID[k]
        f(f"- [{r['name_en']}]({A('/l/' + k + '/')}) ({r['m_en'].split(' (')[0]}): {v[2]}")
    f("")
    f("## All listed places, by area")
    f("")
    f("Format: name (Japanese name) — what is taught — English support — kids' classes if any — verification level. Follow the link for the address, class times, fees, contact details and sources.")
    for m, n in munis.most_common():
        ja, en, _ = B.MUNI_SLUGS[m]
        f("")
        f(f"### {en} ({ja}): {n}")
        f("")
        for r in sorted((r for r in P if r["municipality"] == m), key=lambda r: r["name_en"].lower()):
            what = r["style"] if (r["style"] and not r["style"].startswith(("Karate (", "Karate / "))) else ", ".join(B.DISC[d]["en"] for d in r["disc"] if d in B.DISC)
            eng = {1: "English: yes", 2: "English: likely"}.get(r["eng_level"], "English: not stated")
            extra = " — kids' classes" if r in B.KIDS else ""
            jn = f" ({r['name_ja']})" if r.get("name_ja") and r["name_ja"] != r["name_en"] else ""
            f(f"- [{r['name_en']}]({A('/l/' + r['id'] + '/')}){jn} — {what} — {eng}{extra} — level {r['verification']}")
    nolo = [r for r in P if not r["municipality"]]
    if nolo:
        f("")
        f(f"### Location not listed: {len(nolo)}")
        f("")
        for r in sorted(nolo, key=lambda r: r["name_en"].lower()):
            f(f"- [{r['name_en']}]({A('/l/' + r['id'] + '/')}) — level {r['verification']}")
    B.write("llms-full.txt", "\n".join(F) + "\n")
