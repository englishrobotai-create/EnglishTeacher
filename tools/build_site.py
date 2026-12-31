"""Build the English Teacher website from the project's existing video lessons."""
from legal_pages import PAGES
from lesson_seo import describe, related, slug

import html
import sys
from datetime import date, datetime
import json
import re
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from publish_lessons import ISTANBUL, slot_time

OUT = ROOT / "_site"
BASE = "https://englishrobotai-create.github.io/EnglishTeacher/"
SOCIAL = {
    "Instagram": "https://www.instagram.com/english_teacher_learnin9/",
    "TikTok": "https://www.tiktok.com/@english_teacher_learnin9",
    "YouTube": "https://www.youtube.com/channel/UCn59OQGyIixTod-kPc1OEkA",
    "Facebook": "https://www.facebook.com/profile.php?id=61597340510093",
    "Pinterest": "https://tr.pinterest.com/englishrobotai/",
}
h = html.escape
ORG = {"@type": "Organization", "name": "English Teacher", "url": BASE,
       "logo": BASE + "artwork/teacher.png", "sameAs": list(SOCIAL.values())}

SERIES = {
    "phrase": ("seriler/konusma-kaliplari/", "Günlük İngilizce konuşma kalıpları",
            "Bir teklifi geri çevirmekten plan yapmaya, günlük konuşmalarda kullanabileceğiniz ifadeleri Türkçe karşılıkları ve kısa İngilizce örneklerle dinleyin."),
    "words": ("seriler/5-ingilizce-kelime/", "5 İngilizce kelime",
           "Her videoda aynı konuyla ilgili beş kelime öğrenin. Ulaşım, alışveriş ve seyahat gibi durumlarda kullanacağınız kelimeleri Türkçe anlamlarıyla inceleyin."),
    "teacher": ("seriler/gunun-kelimesi/", "Öğretmenle günün kelimesi",
                "Bir kelimenin farklı durumlarda nasıl kullanıldığını kısa cümlelerle dinle."),
    "quiz": ("seriler/ingilizce-testi/", "İngilizce testi",
             "Üç kısa soruyu yanıtla. Sonra doğru cümleleri dinleyip tekrar et."),
    "ab": ("seriler/a-mi-b-mi/", "A mı B mi?",
           "İki seçenekten birini seç. Cevabı açarak aralarındaki farkı öğren."),
}
LABELS = {"phrase": "Konuşma kalıpları", "words": "5 İngilizce kelime",
          "teacher": "Günün kelimesi", "quiz": "İngilizce testi", "ab": "A mı B mi?"}
SOURCES = {"lessons": None, "webcam-lessons": "teacher", "quiz-lessons": "quiz", "morning-ab": "ab"}


def available(now):
    # Keep the original archive first so existing URLs always win slug collisions.
    for folder, kind in SOURCES.items():
        for src in sorted((ROOT / folder).glob("*.json")):
            if not src.with_suffix(".mp4").is_file():
                continue
            day = date.fromisoformat(src.stem[:10])
            hour = int(src.stem[11:] or 15)
            when = datetime.combine(day, slot_time(day, hour), ISTANBUL)
            if when <= now:
                yield src, kind, when


def practice(d, rows):
    if d["kind"] == "ab":
        choices = "".join(f'<li lang="en">{h(option)}</li>' for option in d["choices"])
        return (f'<ul>{choices}</ul><details class="solution"><summary>Cevabı göster</summary>'
                f'<strong>{h(d["key"])} · {h(d["phrase"])}</strong><p>{h(d["explanation"])}</p></details>')
    heading = {"words": "Kelimeler", "quiz": "Doğru cevaplar"}.get(d["kind"], "Örnek cümleler")
    block = f'<ul>{rows}</ul>'
    if d["kind"] == "quiz":
        block = f'<details class="solution"><summary>{heading}</summary>{block}</details>'
    else:
        block = f'<h2>{heading}</h2>{block}'
    return block


def breadcrumbs(trail):
    items = [{"@type": "ListItem", "position": n, "name": name, "item": BASE + path}
             for n, (path, name) in enumerate(trail, 1)]
    links = [f'<a href="{BASE}{path}">{h(name)}</a>' for path, name in trail[:-1]]
    links.append(f'<span aria-current="page">{h(trail[-1][1])}</span>')
    return '<nav class="crumbs" aria-label="Sayfa yolu">' + ' › '.join(links) + '</nav>', {
        "@type": "BreadcrumbList", "itemListElement": items}

ICONS = {
 "phrase":"M5 18L3 21V7Q3 4 6 4H18Q21 4 21 7V15Q21 18 18 18Z M8 9H16M8 13H13",
 "words":"M3 5Q7 3 12 6Q17 3 21 5V20Q17 18 12 21Q7 18 3 20Z M12 6V21",
 "teacher":"M12 2L15 9L22 10L17 15L18 22L12 18L6 22L7 15L2 10L9 9Z",
 "quiz":"M9 5H5V22H19V5H15M9 3H15V7H9Z M8 14L11 17L16 11",
 "ab":"M7 4H4V20H7 M17 4H20V20H17 M10 10C10 6 16 7 14 11L12 13M12 16V16.3",
 "save":"M5 5Q5 3 7 3H17Q19 3 19 5V21L12 16L5 21Z",
 "search":"M18 10A8 8 0 1 1 2 10A8 8 0 0 1 18 10M16 16L22 22",
 "all":"M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z",
 "play":"M6 4L20 12L6 20Z",
 "arrow":"M4 12H20M14 6L20 12L14 18",
 "sound":"M3 10V14M7 6V18M11 2V22M15 7V17M19 5V19M23 10V14"}
def icon(key):
    return f'<svg class="i i-{key}" aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="{ICONS[key]}"/></svg>'
def bookmark(d):
    return f'<button hidden class="save" data-id="{d["path"]}" aria-pressed="false" aria-label="{h(d["headline"])} dersini kaydet">{icon("save")}</button>'

def layout(path, title, desc, body, schema, image="artwork/social.jpg"):
    prefix = "../../" if path else "./"
    brand = f'<a class="brand" href="{prefix}"><span>{icon("words")}</span>English Teacher</a>'
    links = "".join(f'<a rel="me" href="{h(url)}">{name} <span aria-hidden="true">↗</span></a>' for name,url in SOCIAL.items())
    legal_links = "".join(f'<a href="{prefix}yasal/{slug}/">{h(page[0])}</a>' for slug, page in PAGES.items())
    all_series = "".join(f'<a href="{prefix}{url}">{LABELS[key]}</a>' for key,(url,_,_) in SERIES.items())
    series_links = f'<a href="{prefix}" class="{"current" if not path else ""}">Ana sayfa</a><a href="{prefix}#dersler">Dersler</a><a href="{prefix}{SERIES["quiz"][0]}">Testler</a>'
    archive_link = f'<a hidden class="saved" aria-label="Kaydettiklerim" href="{prefix}#kayitlar">{icon("save")} Kaydettiklerim</a>'
    structured = json.dumps({"@context":"https://schema.org","@graph":schema},ensure_ascii=False).replace("<",r"\u003c")
    return f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{h(title)}</title>
<meta name="description" content="{h(desc)}"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large,max-video-preview:-1">
<link rel="canonical" href="{BASE}{path}"><link rel="icon" href="{prefix}artwork/teacher.png"><link rel="stylesheet" href="{prefix}studio.css?v=2"><meta name="theme-color" content="#fafaf7">
<meta property="og:type" content="{'video.other' if path.startswith('ders/') else 'website'}"><meta property="og:site_name" content="English Teacher"><meta property="og:locale" content="tr_TR"><meta property="og:url" content="{BASE}{path}"><meta property="og:title" content="{h(title)}"><meta property="og:description" content="{h(desc)}"><meta property="og:image" content="{BASE}{image}"><meta property="og:image:alt" content="{h(title)}"><meta name="twitter:card" content="summary_large_image"><script type="application/ld+json">{structured}</script><script defer src="{prefix}studio.js?v=2"></script></head>
<body><a class="skip" href="#icerik">İçeriğe geç</a><header class="masthead" id="ust"><div class="mast-inner">{brand}
<nav class="desktop-menu" aria-label="Ders menüsü">{series_links}</nav>{archive_link}
<details class="mobile-menu"><summary><span class="sr">Menü</span><span class="menu-lines" aria-hidden="true"></span></summary>
<nav aria-label="Mobil menü"><a href="{prefix}#dersler">Tüm dersler</a>{all_series}<a href="#sosyal">Sosyal hesaplar</a></nav></details></div></header><main id="icerik">{body}</main>
<footer class="colophon" id="sosyal"><div class="foot-inner"><div class="foot-main">
<div class="foot-brand">{brand}<p>Günlük İngilizce video dersleri</p><a class="foot-email" href="mailto:englishrobotai@gmail.com">englishrobotai@gmail.com</a></div>
<div><h2 id="foot-series">Dersler</h2><nav aria-labelledby="foot-series"><a href="{prefix}#dersler">Ders arşivi</a>{all_series}</nav></div>
<div><h2 id="foot-social">Sosyal hesaplar</h2><nav class="social-list" aria-labelledby="foot-social">{links}</nav></div>
</div><div class="foot-base"><nav aria-label="Yasal bilgiler">{legal_links}</nav><a href="#ust" class="to-top">Başa dön <span aria-hidden="true">↑</span></a></div></div></footer></body></html>'''

def build():
    OUT.mkdir(exist_ok=True)
    shutil.copytree(ROOT/"artwork", OUT/"artwork",dirs_exist_ok=True)
    shutil.copy(ROOT/"studio.css",OUT)
    shutil.copy(ROOT/"studio.js",OUT)
    (OUT/"lessons").mkdir(exist_ok=True)
    lessons = []
    legacy = json.loads((ROOT / "tools/legacy_urls.json").read_text())
    reserved = set(legacy.values())
    paths = set()
    for_old = {}

    for src, kind, when in available(datetime.now(ISTANBUL)):
        video = src.with_suffix(".mp4")
        d = json.loads(src.read_text(encoding="utf-8-sig"))
        d["kind"] = kind or ("words" if d.get("words") else "phrase")
        d["when"] = when
        d["headline"] = d["translation"] if kind == "ab" else d["phrase"]
        d["subtitle"] = "İngilizcesi hangisi?" if kind == "ab" else d["translation"]
        d["lang"] = "tr" if kind == "ab" else "en"
        name, heading, answer, desc = describe(d, src.stem)
        if not name or name in reserved or name in paths:
            example = (d.get("examples") or d.get("words") or [{}])[0].get("english", "")
            suffix = slug(example)[:45].rstrip("-")
            name = name + "-" + (suffix or "ornekler")
            heading += " · " + (example or d["translation"])
        if name in paths or name in reserved:
            name += "-" + src.stem
        if any(item["heading"] == heading for item in lessons):
            heading += when.strftime(" · %d.%m.%Y")
        if any(item["description"] == desc for item in lessons):
            desc = heading + " " + desc
        paths.add(name)
        path = f"ders/{name}/"
        d.update(heading=heading, answer=answer, description=desc)
        if src.stem in legacy:
            for_old[legacy[src.stem]] = path
        thumb = f"artwork/{src.stem}.jpg"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-ss",str((d.get("cover_offset_ms") or 1000)/1000),"-i",str(video),"-frames:v","1","-vf","scale=720:-2",str(OUT/thumb)],check=True)
        duration = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(video)]))
        shutil.copy(video,OUT/"lessons")
        lessons.append(dict(d,path=path,thumb=thumb,video=f"lessons/{video.name}",
                            seconds=round(duration),date=when.isoformat()))
    lessons.sort(key=lambda d:d["when"], reverse=True)
    if not lessons: raise ValueError("No video lessons")
    def label(d): return LABELS[d["kind"]]
    def card(d, prefix=""):
        key=d["kind"]
        search = " ".join(str(pair.get(k,"")) for pair in (d.get("words") or d.get("examples") or []) for k in ("english","turkish"))
        return f'''<article class="card {key}" data-type="{key}" data-search="{h(search)}"><a href="{prefix}{d["path"]}"><div class="cardtop">{icon(key)}{label(d)}</div><h3 lang="{d["lang"]}">{h(d["headline"])}</h3><p>{h(d["subtitle"])}</p><div class="cardbottom"><b>{icon("play")}</b>{d["seconds"]} sn</div></a>{bookmark(d)}</article>'''
    cards="".join(card(d) for d in lessons)
    series_links = "".join(f'<a href="{path}">{h(name)} {icon("arrow")}</a>' for path, name, _ in SERIES.values())
    hero=f'''<section class="hero"><img src="artwork/classroom.webp" width="1080" height="700" alt="" fetchpriority="high"><div class="intro"><div class="eyebrow">{icon("sound")} GÜNLÜK VİDEO DERSLERİ</div><h1>Hayatın içinden<br><em>İngilizce.<svg viewBox="0 0 300 16" aria-hidden="true"><path d="M3 14Q127 -3 297 9" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/></svg></em></h1><p>Kısa videolarla dinle, Türkçe anlamını öğren <br>ve kendini test et.</p><a class="cta" href="{lessons[0]["path"]}">{icon("play")} Son dersi izle</a><a class="explore" href="#dersler">Dersleri keşfet {icon("arrow")}</a></div></section>'''
    buttons = ''.join(f'<button data-kind="{key}" aria-pressed="false">{icon(key)}{h(name)}</button>' for key,name in LABELS.items())
    archive=f'''<section id="dersler"><div class="sectiontitle"><h2>Dersler</h2><span id="count" aria-live="polite">{len(lessons)} ders</span><label hidden class="search">{icon("search")}<input type="search" id="search" aria-label="Türkçe veya İngilizce ara" placeholder="Kelime veya ifade ara…"></label></div><div class="filters" hidden><button data-kind="all" aria-pressed="true">{icon("all")}Tümü</button>{buttons}</div><p hidden id="empty"></p><div class="grid">{cards}</div><button hidden id="more">Daha fazla ders göster</button><nav class="series-links" aria-label="Ders serileri">{series_links}</nav></section>'''
    (OUT/"index.html").write_text(layout("","Günlük İngilizce dersleri, kelimeler ve testler | English Teacher","Türkçe açıklamalı kısa İngilizce videolarla günlük konuşma kalıplarını ve kelimeleri öğren. Sesli A/B soruları ve üç soruluk testlerle kendini dene.",hero+archive,[ORG,{"@type":"WebSite","@id":BASE+"#website","name":"English Teacher","inLanguage":"tr","url":BASE}]))
    ns="http://www.sitemaps.org/schemas/sitemap/0.9"
    vns="http://www.google.com/schemas/sitemap-video/1.1"
    ET.register_namespace("",ns); ET.register_namespace("video",vns)
    sitemap=ET.Element(f"{{{ns}}}urlset")
    def add_url(path):
        entry=ET.SubElement(sitemap,f"{{{ns}}}url")
        ET.SubElement(entry,f"{{{ns}}}loc").text=BASE+path
        return entry
    add_url("")
    for word, (path, title, desc) in SERIES.items():
        members = [item for item in lessons if item["kind"] == word]
        if not members:
            continue
        crumb, crumb_schema = breadcrumbs([("", "Ana sayfa"), (path, title)])
        body = (f'{crumb}<section class="series"><h1>{h(title)}</h1><p>{h(desc)}</p>'
                + '<div class="grid">' + "".join(card(item, "../../") for item in members) + '</div></section>')
        schema = {"@type": "CollectionPage", "name": title, "url": BASE + path,
                  "mainEntity": {"@type": "ItemList", "itemListElement": [
                      {"@type": "ListItem", "position": n, "url": BASE + item["path"], "name": item["headline"]}
                      for n, item in enumerate(members, 1)]}}
        folder = OUT / path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(layout(path, title + " | English Teacher", desc, body, [schema, crumb_schema]))
        add_url(path)
    for legal_slug, (title, desc, content) in PAGES.items():
        path = f"yasal/{legal_slug}/"
        page = f'<article class="legal"><a class="back" href="../../">← Ana sayfa</a><h1>{h(title)}</h1><p class="date">Son güncelleme · 7 Aralık 2026</p>{content}</article>'
        schema = {"@type": "WebPage", "name": title, "url": BASE + path, "inLanguage": "tr"}
        folder = OUT / path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(layout(path, title + " | English Teacher", desc, page, [schema]))
        add_url(path)
    for previous, target in for_old.items():
        folder = OUT / "ders" / previous
        folder.mkdir(parents=True, exist_ok=True)
        url = h(BASE + target)
        (folder / "index.html").write_text(
            f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Ders taşındı</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0;url={url}">'
            f'</head><body><a href="{url}">Derse git</a></body></html>')
    for idx,d in enumerate(lessons):
        title=d["heading"]+" | English Teacher"
        desc=d["description"]
        rows="".join(f'<li><strong lang="en">{h(pair["english"])}</strong><span>{h(pair["turkish"])}</span></li>' for pair in (d.get("words") or d.get("examples") or []))
        note = f'<h2>Nasıl kullanılır?</h2><p>{h(d["note"])}</p>' if d["note"] else ""
        more = related(d, lessons)
        collection, series_name, _ = SERIES[d["kind"]]
        crumb, crumb_schema = breadcrumbs([("", "Ana sayfa"), (collection, series_name), (d["path"], d["headline"])])
        body=f"""{crumb}<section class="watch">
<video controls playsinline preload="metadata" width="1080" height="1920" poster="../../{d['thumb']}" src="../../{d['video']}" aria-label="{h(d['heading'])}"></video>
<div><div class="eyebrow">{icon(d["kind"])} {label(d)} · {d['seconds']} sn {bookmark(d)}</div><h1>{h(d['heading'])}</h1>
<p class="trans">{h(d['answer'])}</p>{note}{practice(d,rows)}
<nav aria-label="İlgili dersler"><h2>İlgili dersler</h2><ul>{more}</ul></nav></div></section>"""
        schema={"@type":"VideoObject","@id":BASE+d["path"]+"#video","inLanguage":["tr","en"],"mainEntityOfPage":BASE+d["path"],"name":d["heading"],"description":desc,"thumbnailUrl":BASE+d["thumb"],"uploadDate":d["date"],"duration":f'PT{d["seconds"]}S',"contentUrl":BASE+d["video"],"url":BASE+d["path"],"publisher":ORG}
        page_schema = {"@type":"WebPage","@id":BASE+d["path"],"name":d["heading"],
                       "url":BASE+d["path"],"inLanguage":"tr","mainEntity":{"@id":schema["@id"]},
                       "isPartOf":{"@id":BASE+"#website"}}
        folder=OUT/d["path"];folder.mkdir(parents=True,exist_ok=True)
        (folder/"index.html").write_text(layout(d["path"],title,desc,body,[schema,crumb_schema,page_schema],d["thumb"]))
        v=ET.SubElement(add_url(d["path"]),f"{{{vns}}}video")
        for k,val in {"thumbnail_loc":schema["thumbnailUrl"],"title":schema["name"],"description":desc,"content_loc":schema["contentUrl"],"publication_date":schema["uploadDate"],"duration":str(d["seconds"])}.items():
            ET.SubElement(v,f"{{{vns}}}{k}").text=val
    # A plain text directory for readers and tools that consume Markdown.
    lines = ["# English Teacher", "", "> Türkçe açıklamalı İngilizce video dersleri, örnek cümleler ve testler.", ""]
    for key, (url, title, _) in SERIES.items():
        lines.extend(["## " + title, "", f"- [Tüm dersler]({BASE}{url})"])
        lines.extend(f"- [{d['heading']}]({BASE}{d['path']})" for d in lessons if d["kind"] == key)
        lines.append("")
    (OUT / "llms.txt").write_text("\n".join(lines),encoding="utf8")
    (OUT / "404.html").write_text(
        '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex"><title>Sayfa bulunamadı | English Teacher</title>'
        f'<link rel="stylesheet" href="{BASE}studio.css"><main class="legal"><h1>Sayfa bulunamadı</h1>'
        f'<p>Bu adreste bir ders yok. <a href="{BASE}#dersler">Ders arşivini aç</a></p></main></html>')
    ET.ElementTree(sitemap).write(OUT/"sitemap.xml",encoding="utf-8",xml_declaration=True)
    (OUT/"pages.txt").write_text("".join(node.text+"\n" for node in sitemap.findall(f"{{{ns}}}url/{{{ns}}}loc")), encoding="utf-8")
if __name__=="__main__": build()
