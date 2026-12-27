"""Public, indexable pages for the durable catalogue only."""
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from flask import Response, abort, render_template_string

ORIGIN = "https://klipe-studio.onrender.com"
VIDEO = "http://www.google.com/schemas/sitemap-video/1.1"
SITE = "http://www.sitemaps.org/schemas/sitemap/0.9"
editorial = json.loads(Path("editorial.json").read_text())
template = Path("public.html").read_text()
description = "Des clips en français pour comprendre les réseaux sociaux, les choix du quotidien, la technologie et les histoires qui nous surprennent."


def xml(root, mime="application/xml"):
    return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), mimetype=mime)


def install(app, library):
    groups, videos = {}, {}
    for uid, meta in editorial.items():
        a = library[uid]
        entry = dict(a, **meta, url="/videos/" + meta["slug"],
                     media="/media/" + uid + ".mp4", poster="/cover/" + uid + "?v=2",
                     transcript=" ".join(c[2] for c in a["cues"]),
                     duration="%d:%02d" % divmod(int(a["length"]), 60),
                     upload="2026-12-27T01:02:42Z" if uid in list(library)[:10] else "2026-12-27T01:26:06Z")
        groups.setdefault(entry["series"], []).append(entry)
        videos[entry["slug"]] = entry

    @app.get("/videos")
    @app.get("/videos/<slug>")
    def gallery(slug=None):
        video = videos.get(slug)
        if slug and not video:
            abort(404)
        rows = groups
        title = "Klipe · Culture web, tech et histoires en vidéo"
        desc = description
        path = "/videos"
        data = {"@context": "https://schema.org", "@type": "ItemList",
                "itemListElement": [{"@type": "ListItem", "position": i,
                                     "url": ORIGIN + item["url"]}
                                    for i, item in enumerate(videos.values(), 1)]}
        if video:
            title, desc, path = video["headline"] + " | Klipe", video["post"], video["url"]
            siblings = groups[video["series"]]
            n = siblings.index(video)
            rows = {video["series"]: siblings[n+1:] + siblings[:n]}
            data = {"@context": "https://schema.org", "@type": "VideoObject",
                    "name": video["headline"], "description": desc,
                    "thumbnailUrl": ORIGIN + video["poster"], "contentUrl": ORIGIN + video["media"],
                    "uploadDate": video["upload"], "duration": f'PT{round(video["length"])}S',
                    "inLanguage": "fr", "transcript": video["transcript"],
                    "url": ORIGIN + path, "isBasedOn": video["source"],
                    "creditText": video["author"], "keywords": video["tags"]}
        return render_template_string(template, video=video, groups=rows, title=title, desc=desc,
                                      canonical=ORIGIN+path, origin=ORIGIN, schema=data,
                                      cover=ORIGIN+(video or next(iter(videos.values())))["poster"])

    @app.get("/robots.txt")
    def robots():
        return Response(f"User-agent: *\nDisallow: /api/\nDisallow: /pack\nSitemap: {ORIGIN}/sitemap.xml\n",
                        mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        root = ET.Element("urlset", {"xmlns": SITE, "xmlns:video": VIDEO})
        ET.SubElement(ET.SubElement(root, "url"), "loc").text = ORIGIN+"/videos"
        for a in videos.values():
            url = ET.SubElement(root, "url")
            ET.SubElement(url, "loc").text = ORIGIN + a["url"]
            v = ET.SubElement(url, "video:video")
            for key, value in (("thumbnail_loc", ORIGIN+a["poster"]), ("title", a["headline"]),
                               ("description", a["post"]), ("content_loc", ORIGIN+a["media"]),
                               ("duration", str(round(a["length"]))), ("publication_date", a["upload"])):
                ET.SubElement(v, "video:"+key).text = value
        return xml(root)

    @app.get("/flux.xml")
    def feed():
        root = ET.Element("rss", version="2.0")
        channel = ET.SubElement(root, "channel")
        for key, value in (("title", "Klipe"), ("link", ORIGIN+"/videos"),
                           ("language", "fr"), ("description", description)):
            ET.SubElement(channel, key).text = value
        for a in sorted(videos.values(), key=lambda a: a["upload"], reverse=True):
            item = ET.SubElement(channel, "item")
            for key, value in (("title", a["headline"]), ("category", a["series"]),
                               ("description", a["post"]+" — Extrait adapté de "+a["author"]+
                                " "+a["source"]+" · CC BY https://creativecommons.org/licenses/by/4.0/"),
                               ("guid", ORIGIN+a["url"]), ("link", ORIGIN+a["url"])):
                ET.SubElement(item, key).text = value
            size = Path("clips", a["id"]+".mp4").stat().st_size
            ET.SubElement(item, "enclosure", url=ORIGIN+a["media"], type="video/mp4", length=str(size))
        return xml(root, "application/rss+xml")
