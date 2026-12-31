"""Builds the portfolio from content.json.

Usage: python build.py              writes index.html, defense/index.html, space/index.html
       python build.py --pdf        also prints ryan_cao_portfolio.pdf and resume.pdf with headless Chrome or Edge
       python build.py --thumbnail  also renders thumbnail.png, the 1200 x 627 link preview picture, with headless Chrome or Edge

A fact with no value in content.json (a number, a context line, a code file) is left out
of the HTML itself, not hidden by a style. A picture appears only when its file
exists in photos/. A contact link appears only when it is set and, for the
resume, only when the file exists. The Code section appears only when content.json
lists a code file. Every run first removes location data from the files in photos/.
"""
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
esc = html.escape
ARROW = "\u2192"
DOT = " \u00b7 "


def load():
    with open(os.path.join(ROOT, "content.json"), encoding="utf-8") as f:
        return json.load(f)


def contact_links(c):
    cfg = c["contact"]
    out = []
    if cfg.get("resume") and os.path.exists(os.path.join(ROOT, cfg["resume"])):
        out.append(("Resume (PDF)", cfg["resume"]))
    if cfg.get("email"):
        out.append((cfg["email"], "mailto:" + cfg["email"]))
    if cfg.get("linkedin"):
        out.append(("LinkedIn", cfg["linkedin"]))
    if cfg.get("github"):
        out.append(("GitHub", cfg["github"]))
    return out


def photo(c, key, prefix):
    ph = c["photos"].get(key)
    if ph and os.path.exists(os.path.join(ROOT, "photos", ph["file"])):
        return {"key": key, "src": prefix + "photos/" + ph["file"], "alt": ph["alt"]}
    return None


def callouts(p):
    """Diagram nodes that point at a place in a photo, grouped by photo, numbered in diagram order."""
    out = {}
    for ri, row in enumerate(p["diagram"]):
        for ni, n in enumerate(row["nodes"]):
            if n["img"] and n["at"]:
                out.setdefault(n["img"], []).append(("%d-%d" % (ri, ni), n["name"], n["at"]))
    return out


def viewer(c, p, prefix):
    cap = {m["img"]: m["caption"] for m in ([p["hero"]] if p["hero"] else []) + p["media"]}
    pts = callouts(p)
    keys = [k for k in cap if photo(c, k, prefix)]
    if not keys:
        return ""
    view = p["view"] if p["view"] in keys else keys[0]
    figs = []
    for k in keys:
        ph = photo(c, k, prefix)
        marks = "".join('<span class="co" data-n="%s" style="left:%s%%;top:%s%%">%d</span>' % (n, at[0], at[1], i + 1)
                        for i, (n, _, at) in enumerate(pts.get(k, [])))
        legend = "".join('<li data-n="%s"><b>%d</b>%s</li>' % (n, i + 1, esc(name))
                         for i, (n, name, _) in enumerate(pts.get(k, [])))
        figs.append('<figure class="view" data-img="%s"%s><div class="vw"><span class="vw-in"><img src="%s" alt="%s" loading="lazy">%s</span></div>%s<figcaption>%s</figcaption></figure>' % (
            esc(k), "" if k == view else " hidden", esc(ph["src"]), esc(ph["alt"]), marks,
            '<ul class="lg-l">%s</ul>' % legend if legend else "", esc(cap[k])))
    thumbs = ""
    if len(keys) > 1:
        items = []
        for k in keys:
            ph = photo(c, k, prefix)
            items.append('<a href="%s" data-img="%s"%s><img src="%s" alt="%s" loading="lazy"><span>%s</span></a>' % (
                esc(ph["src"]), esc(k), ' class="on"' if k == view else "", esc(ph["src"]), esc(ph["alt"]), esc(cap[k])))
        thumbs = '<div class="strip">%s</div>' % "".join(items)
    return '<div class="viewer">%s</div>%s' % ("".join(figs), thumbs)


def diagram(p):
    rows = []
    for ri, row in enumerate(p["diagram"]):
        nodes = []
        for ni, n in enumerate(row["nodes"]):
            inner = esc(n["name"]) + ("<small>%s</small>" % esc(n["sub"]) if n["sub"] else "")
            if n["img"] and n["at"]:
                node = '<button type="button" class="nd" data-img="%s" data-n="%d-%d">%s</button>' % (esc(n["img"]), ri, ni, inner)
            else:
                node = '<span class="nd">%s</span>' % inner
            arrow = '<span class="ar" aria-hidden="true">%s</span>' % ARROW if ni and row["flow"] else ""
            nodes.append(arrow + node)
        if row["label"]:
            rows.append('<div class="dg-row lb"><span class="dg-lab">%s</span><div class="dg-in">%s</div></div>' % (esc(row["label"]), "".join(nodes)))
        else:
            rows.append('<div class="dg-row">%s</div>' % "".join(nodes))
    return '<div class="dg">%s</div>' % "".join(rows)


def project(c, p, num, prefix):
    s = ['<section class="sys" id="%s">' % esc(p["anchor"])]
    s.append('<div class="sys-h"><div class="sys-id"><b>SYS-%02d</b><span>%s</span></div><h2>%s</h2>' % (num, esc(p["kicker"]), esc(p["title"])))
    s.append('<p class="lede">%s</p>' % " ".join(esc(x) for x in p["lede"]))
    poster = photo(c, "usc-poster", prefix) if p["hero"] and p["hero"]["img"] == "usc-poster" else None
    if poster:
        s.append('<p class="lede"><a href="%s">Open the full-size research poster</a></p>' % esc(poster["src"]))
    s.append("</div>")
    spec = "".join('<tr><td>%s</td><td class="v">%s%s</td></tr>' % (
        esc(n["label"]), esc(n["value"]), "<small>%s</small>" % esc(n["note"]) if n["note"] else "") for n in p["nums"])
    s.append('<div class="sys-g"><div class="sys-l"><h3 class="sc-lbl">System</h3>%s%s</div>' % (diagram(p), viewer(c, p, prefix)))
    s.append('<div class="sys-r">%s<div class="dl"><b>Delivered</b>%s</div><h3 class="sc-lbl">Tools</h3><div class="chipsC">%s</div></div></div>' % (
        '<h3 class="sc-lbl">Spec</h3><table class="sp">%s</table>' % spec if spec else "",
        esc(p["delivered"]), "".join("<span>%s</span>" % esc(x) for x in p["tools"])))
    left = ""
    if p["context"]:
        left += '<h3 class="sc-lbl">Context</h3>' + "".join("<p>%s</p>" % esc(x) for x in p["context"])
    if p["process"]:
        left += '<h3 class="sc-lbl" style="margin-top:12px">Process</h3>' + "".join(
            "<p><b>%s.</b> %s</p>" % (esc(x["label"]), esc(x["text"])) for x in p["process"])
    s.append('<div class="sys-b%s">%s<div><h3 class="sc-lbl">What I did</h3><ol>%s</ol></div></div>' % (
        "" if left else " one", "<div>%s</div>" % left if left else "",
        "".join("<li><span>%s</span></li>" % esc(x) for x in p["did"])))
    mach = [m for m in p["mach"] if photo(c, m["img"], prefix)]
    if mach:
        s.append('<div class="mach">%s</div>' % "".join(
            "<div><h3>%s</h3><p>%s</p>%s</div>" % (esc(m["name"]), esc(m["text"]), "<p>%s</p>" % esc(m["role"]) if m.get("role") else "")
            for m in mach))
    s.append("</section>")
    return "\n".join(s)


def code_section(c):
    if not c.get("code"):
        return ""
    return '<section class="sc-code" id="code"><h2 class="sc-lbl">Code</h2>%s</section>' % "".join(
        '<div class="f"><em>%s</em><span>%s</span><span>%s</span></div>' % (esc(f["file"]), esc(f["language"]), esc(f["text"]))
        for f in c["code"])


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
{preview}<link rel="stylesheet" href="{p}style.css">
<link rel="stylesheet" href="{p}print.css" media="print">
<script src="{p}site.js" defer></script>
</head>
<body>
<nav class="sc-nav"><a class="lg" href="#top"><i></i>RYAN CAO</a><span class="r">{nav}</span></nav>
<main id="top">
<header class="sc-hero">
<div>
<h1>{name}</h1>
<p class="tag">{tag}</p>
<p class="hl">{head}</p>
<p class="contact">{cl}</p>
</div>
<div class="sc-ro">{stats}</div>
</header>
<div class="sc-tools">{tools}</div>
{body}
{code}
<footer class="closing">
{closing}
</footer>
</main>
</body>
</html>
"""


def preview_tags(c):
    """Link preview picture tags. LinkedIn, X and chat apps fetch og:image from the live site,
    so the URL is absolute; it is left out until thumbnail.png has been rendered."""
    t = c["thumbnail"]
    if not os.path.exists(os.path.join(ROOT, t["file"])):
        return ""
    url, alt = esc(c["site"]["origin"] + "/" + t["file"]), esc(t["alt"])
    return "".join(s + "\n" for s in (
        '<meta property="og:image" content="%s">' % url,
        '<meta property="og:image:width" content="%d">' % THUMB_SIZE[0],
        '<meta property="og:image:height" content="%d">' % THUMB_SIZE[1],
        '<meta property="og:image:alt" content="%s">' % alt,
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:image" content="%s">' % url,
        '<meta name="twitter:image:alt" content="%s">' % alt))


def page(c, lead, prefix, url_path):
    links = contact_links(c)
    href = lambda h: esc(h if h.startswith(("mailto:", "http")) else prefix + h)
    cl = "".join('<a%s href="%s">%s</a>' % (' class="primary"' if i == 0 else "", href(h), esc(t)) for i, (t, h) in enumerate(links))
    lead_order = c["orders"][lead]
    nav = '<a href="#%s">Systems</a>' % esc(c["projects"][lead_order[0]]["anchor"])
    nav += '<a href="#code">Code</a>' if c.get("code") else ""
    nav += "".join('<a%s href="%s">%s</a>' % (' class="p"' if t.startswith("Resume") else "", href(h), esc(t))
                   for t, h in links if t.startswith(("Resume", "LinkedIn", "GitHub")))
    order = lead_order + [k for k in c["projects"] if k not in lead_order and k not in ("me250", "me235")] + ["me250", "me235"]
    body = "\n".join(project(c, c["projects"][k], i + 1, prefix) for i, k in enumerate(order))
    stats = "".join("<div><b>%s</b><span>%s</span></div>" % (esc(s["value"]), esc(s["label"])) for s in c["stats"])
    tools = "".join("<div><b>%s</b>%s</div>" % (esc(g["label"].upper()), DOT.join(esc(x) for x in g["items"])) for g in c["toolgroups"])
    closing = "".join("<h3>%s</h3><p>%s</p>" % (esc(x["label"]), esc(x["text"])) for x in c["closing"])
    return TEMPLATE.format(
        title=esc(c["site"]["title"]), desc=esc(c["site"]["description"]),
        canon=esc(c["site"]["origin"] + url_path), preview=preview_tags(c), p=prefix, name=esc(c["name"]),
        tag=esc(c["tagline"]), head=esc(c["headline"]), cl=cl, nav=nav, stats=stats, tools=tools,
        body=body, code=code_section(c), closing=closing)


# LinkedIn's minimum share image size (1.91:1, under 5 MB); X and chat apps crop it about the centre.
THUMB_SIZE = (1200, 627)

THUMB_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
:root{{--acc:#5b8cff;--hd:Bahnschrift,"Segoe UI",system-ui,sans-serif;--mono:"Cascadia Mono",Consolas,monospace;--sans:"Segoe UI",system-ui,sans-serif;--ink:#e1e7f2;--muted:#93a0bb;--faint:#8d9ab5;--line:#22304f}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden}}
body{{display:flex;flex-direction:column;font:16px/1.4 var(--sans);color:var(--ink);background-color:#0a1020;background-image:linear-gradient(rgba(91,140,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(91,140,255,.07) 1px,transparent 1px);background-size:24px 24px}}
header{{display:flex;align-items:center;height:58px;padding:0 44px;background:#0a1020;border-bottom:1px solid #1e2a46}}
.lg{{display:flex;align-items:center;gap:10px;color:#fff;font:600 17px var(--mono);letter-spacing:.02em}}
.lg i{{width:13px;height:13px;background:var(--acc)}}
.note{{margin-left:auto;color:#fff;background:#2f5fd0;border-radius:5px;padding:3px 14px;font:15px var(--mono)}}
main{{flex:1;display:grid;grid-template-columns:510px 1fr;gap:34px;padding:32px 44px 40px}}
.id{{display:flex;flex-direction:column}}
h1{{font:600 104px/1 var(--hd);color:#fff;letter-spacing:.01em}}
.line{{color:var(--muted);font-size:23px;margin-top:14px}}
.focus{{font-size:31px;line-height:1.3;margin-top:16px}}
.ro{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:auto}}
.ro div{{border:1px solid var(--line);background:rgba(15,24,48,.92);border-radius:8px;padding:9px 14px}}
.ro b{{display:block;font:600 34px/1.1 var(--hd);color:#fff}}
.ro span{{font:13px var(--mono);color:var(--faint);text-transform:uppercase;letter-spacing:.06em}}
.tiles{{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:12px}}
.tile{{display:flex;flex-direction:column;border:1px solid var(--line);background:rgba(13,21,42,.95);border-radius:8px;overflow:hidden}}
.tile p{{display:flex;gap:8px;align-items:center;padding:7px 10px;font:13px var(--mono);color:#c3cde0;border-bottom:1px solid #1b2643;white-space:nowrap}}
.tile p b{{color:var(--acc);border:1px solid var(--acc);border-radius:4px;padding:0 6px;font-weight:600}}
.ph{{flex:1;position:relative;overflow:hidden;background:#070b16}}
.ph img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.ph.cad{{background:#dde2eb}}
.ph.cad img{{inset:0 auto;left:50%;width:auto;translate:-50% 0;-webkit-mask-image:linear-gradient(90deg,transparent,#000 7%,#000 93%,transparent)}}
</style>
</head>
<body>
<header><span class="lg"><i></i>{site}</span><span class="note">{note}</span></header>
<main>
<div class="id">
<h1>{name}</h1>
<p class="line">{line}</p>
<p class="focus">{focus}</p>
<div class="ro">{stats}</div>
</div>
<div class="tiles">{tiles}</div>
</main>
</body>
</html>
"""


def thumbnail_html(c):
    t = c["thumbnail"]
    tiles = []
    for tile in t["tiles"]:
        ph = c["photos"].get(tile["img"])
        if not ph or not os.path.exists(os.path.join(ROOT, "photos", ph["file"])):
            continue
        # focus is a point in the photo, in percent of its width and height; object-position puts it at the
        # same point of the tile and the zoom scales about it, so a crop can leave out a person or a wall.
        x, y = tile["focus"]
        tiles.append('<div class="tile"><p><b>SYS-%02d</b>%s</p><div class="ph%s"><img src="%s" alt="" style="object-position:%s%% %s%%;transform:scale(%s);transform-origin:%s%% %s%%"></div></div>' % (
            len(tiles) + 1, esc(tile["label"]), " cad" if tile.get("fit") == "contain" else "", esc("file:///" + os.path.join(ROOT, "photos", ph["file"]).replace("\\", "/")),
            x, y, tile["zoom"], x, y))
    stats = "".join("<div><b>%s</b><span>%s</span></div>" % (esc(s["value"]), esc(s["label"])) for s in c["stats"])
    return THUMB_TEMPLATE.format(
        w=THUMB_SIZE[0], h=THUMB_SIZE[1], site=esc(c["site"]["origin"].split("://", 1)[-1]), note=esc(t["note"]),
        name=esc(c["name"]), line=esc(t["line"]), focus=esc(t["focus"]), stats=stats, tiles="".join(tiles))


def browser():
    return next((b for b in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.path.exists(b)), shutil.which("chrome"))


def render_thumbnail(c):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "thumbnail.html")
        with open(src, "w", encoding="utf-8") as f:
            f.write(thumbnail_html(c))
        # A scale factor of 1 keeps the PNG at exactly THUMB_SIZE on a high-DPI screen.
        subprocess.run([browser(), "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--user-data-dir=" + os.path.join(tmp, "profile"),
                        "--window-size=%d,%d" % THUMB_SIZE,
                        "--screenshot=" + os.path.join(ROOT, c["thumbnail"]["file"]),
                        "file:///" + src.replace("\\", "/")], check=True)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def print_pdf(src, pdf):
    subprocess.run([browser(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=" + os.path.join(ROOT, pdf),
                    "file:///" + os.path.join(ROOT, src).replace("\\", "/")], check=True)


# Location data in photos. Phones write where a photo was taken into its EXIF GPS block, and photo editors
# copy it, or a place name, into XMP and IPTC. The site publishes photos/ as is, so the build removes all of it.
# Only that metadata, and anything appended after the image, is removed: the image data, colour profile,
# orientation and other EXIF tags keep their bytes, so each picture draws exactly as before. A photo without
# location data is not rewritten.
GPS_IFD = 0x8825
TIFF_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
XMP_LOCATION = re.compile(rb"(exif|exifEX):GPS|photoshop:(City|State|Country)\b|Iptc4xmpCore:(Location|CountryCode)\b"
                          rb"|Iptc4xmpExt:Location(Created|Shown)\b")
# IPTC record 2 datasets: city, sublocation, province or state, country code, country name.
IPTC_LOCATION = {90, 92, 95, 100, 101}


def tiff_without_gps(t):
    """An EXIF (TIFF) block without its GPS IFD, at the same length. Maker notes and the thumbnail point into
    the block by absolute offset, so nothing moves: the GPS entry leaves its IFD (the later entries shift up
    over it) and the GPS IFD and its values are overwritten with zeros."""
    if t[:4] not in (b"MM\0*", b"II*\0"):
        raise ValueError("EXIF block has no TIFF header")
    bo = ">" if t[:2] == b"MM" else "<"
    out = bytearray(t)

    def zero(start, size):
        end = min(start + size, len(out))
        out[start:end] = bytes(max(end - start, 0))

    off, seen = struct.unpack_from(bo + "I", t, 4)[0], set()
    while off and off not in seen:
        seen.add(off)
        n = struct.unpack_from(bo + "H", t, off)[0]
        entries = [t[off + 2 + 12 * i:off + 14 + 12 * i] for i in range(n)]
        nxt = struct.unpack_from(bo + "I", t, off + 2 + 12 * n)[0]
        keep = []
        for e in entries:
            if struct.unpack_from(bo + "H", e)[0] != GPS_IFD:
                keep.append(e)
                continue
            gps = struct.unpack_from(bo + "I", e, 8)[0]
            m = struct.unpack_from(bo + "H", t, gps)[0]
            for i in range(m):
                typ, count, value = struct.unpack_from(bo + "HII", t, gps + 4 + 12 * i)
                size = TIFF_TYPE_SIZE[typ] * count
                if size > 4:
                    zero(value, size)
            zero(gps, 6 + 12 * m)
        if len(keep) < n:
            out[off:off + 6 + 12 * n] = (struct.pack(bo + "H", len(keep)) + b"".join(keep)
                                         + struct.pack(bo + "I", nxt)).ljust(6 + 12 * n, b"\0")
        off = nxt
    return bytes(out)


def iptc_has_location(irb):
    """Whether Photoshop image resources (an APP13 segment's body) hold an IPTC place name."""
    i = 0
    while irb[i:i + 4] == b"8BIM":
        rid = struct.unpack_from(">H", irb, i + 4)[0]
        name = 1 + irb[i + 6]
        p = i + 6 + name + (name & 1)
        size = struct.unpack_from(">I", irb, p)[0]
        data, j = irb[p + 4:p + 4 + size], 0
        while rid == 0x0404 and j + 5 <= len(data) and data[j] == 0x1C:
            if data[j + 1] == 2 and data[j + 2] in IPTC_LOCATION:
                return True
            j += 5 + struct.unpack_from(">H", data, j + 3)[0]
        i = p + 4 + size + (size & 1)
    return False


XMP_HEADERS = (b"http://ns.adobe.com/xap/1.0/\0", b"http://ns.adobe.com/xmp/extension/\0")


def jpeg_without_location(d):
    """Walks each JPEG in the file (a phone can append a depth map or gain map as a second one). Whatever
    follows the last one never draws but can be a motion photo's video with its own location, so it goes."""
    out, i, changed = [], 0, False
    while d[i:i + 2] == b"\xff\xd8":
        segs, xmp, i = [b"\xff\xd8"], [], i + 2
        while True:
            if d[i] != 0xFF:
                raise ValueError("no JPEG marker at byte %d" % i)
            m = d[i + 1]
            if m == 0xFF:
                segs.append(b"\xff")
                i += 1
                continue
            if m == 0xD9:
                segs.append(b"\xff\xd9")
                i += 2
                break
            end = i + 2 + struct.unpack_from(">H", d, i + 2)[0]
            if m == 0xDA:
                # Image data runs to the next marker; FF 00 is an escaped FF, FF D0-D7 a restart, FF FF a fill byte.
                while True:
                    end = d.index(b"\xff", end)
                    if d[end + 1] == 0 or 0xD0 <= d[end + 1] <= 0xD7 or d[end + 1] == 0xFF:
                        end += 1
                    else:
                        break
            seg, body = d[i:end], d[i + 4:end]
            if m == 0xE1 and body.startswith(b"Exif\0\0"):
                seg = seg[:10] + tiff_without_gps(body[6:])
            elif m == 0xE1 and body.startswith(XMP_HEADERS):
                xmp.append(len(segs))
            elif m == 0xED and body.startswith(b"Photoshop 3.0\0") and iptc_has_location(body[14:]):
                seg = b""
            changed |= seg != d[i:end]
            segs.append(seg)
            i = end
        # An extended XMP packet is split over several segments, so they are searched, and dropped, together.
        if XMP_LOCATION.search(b"".join(segs[k] for k in xmp)):
            segs = [s for k, s in enumerate(segs) if k not in xmp]
            changed = True
        out += segs
    if not out:
        raise ValueError("not a JPEG")
    return b"".join(out) if changed or i < len(d) else d


def png_text(typ, body):
    rest = body.partition(b"\0")[2]
    if typ == b"zTXt":
        return zlib.decompress(rest[1:])
    if typ == b"iTXt":
        # Compression flag and method, then a language tag and a translated keyword before the text.
        text = rest[2:].split(b"\0", 2)[2]
        return zlib.decompress(text) if rest[0] else text
    return rest


def png_without_location(d):
    out, i = [d[:8]], 8
    while True:
        size, typ = struct.unpack_from(">I4s", d, i)
        chunk, body = d[i:i + 12 + size], d[i + 8:i + 8 + size]
        i += 12 + size
        if typ == b"eXIf":
            body = tiff_without_gps(body)
            chunk = chunk[:8] + body + struct.pack(">I", zlib.crc32(typ + body))
        elif typ in (b"tEXt", b"zTXt", b"iTXt") and XMP_LOCATION.search(png_text(typ, body)):
            chunk = b""
        out.append(chunk)
        if typ == b"IEND":
            return b"".join(out)


def webp_without_location(d):
    chunks, i, end, dropped_xmp = [], 12, 8 + struct.unpack_from("<I", d, 4)[0], False
    while i < end:
        typ, size = struct.unpack_from("<4sI", d, i)
        body = d[i + 8:i + 8 + size]
        i += 8 + size + (size & 1)
        if typ == b"EXIF":
            head = 6 if body.startswith(b"Exif\0\0") else 0
            body = body[:head] + tiff_without_gps(body[head:])
        elif typ == b"XMP " and XMP_LOCATION.search(body):
            dropped_xmp = True
            continue
        if typ == b"VP8X" and dropped_xmp:
            # The first VP8X byte flags which chunks follow; 0x04 is XMP.
            body = bytes([body[0] & ~0x04]) + body[1:]
        chunks.append(struct.pack("<4sI", typ, len(body)) + body + b"\0" * (len(body) & 1))
    body = b"".join(chunks)
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


def strip_location(path):
    """Rewrites a photo without its location data; returns whether the file changed."""
    with open(path, "rb") as f:
        d = f.read()
    try:
        if d[:2] == b"\xff\xd8":
            new = jpeg_without_location(d)
        elif d[:8] == b"\x89PNG\r\n\x1a\n":
            new = png_without_location(d)
        elif d[:4] == b"RIFF" and d[8:12] == b"WEBP":
            new = webp_without_location(d)
        else:
            raise ValueError("not a JPEG, PNG or WebP file")
    except (ValueError, KeyError, IndexError, struct.error, zlib.error) as err:
        # Publishing a photo whose metadata cannot be read could publish its location.
        sys.exit("%s: cannot remove location data (%s); export it again without location" % (path, err))
    if new == d:
        return False
    with open(path, "wb") as f:
        f.write(new)
    return True


def strip_photos():
    folder = os.path.join(ROOT, "photos")
    for name in sorted(os.listdir(folder)):
        if strip_location(os.path.join(folder, name)):
            print("removed location data from photos/" + name)


def main():
    c = load()
    pdf = "--pdf" in sys.argv
    # Before anything reads photos/: the thumbnail is rendered from them.
    strip_photos()
    # The resume is printed first because the pages link to resume.pdf only once it exists.
    if pdf:
        print_pdf("resume/resume.html", "resume.pdf")
    # Rendered before the pages, which carry og:image only once thumbnail.png exists.
    if "--thumbnail" in sys.argv:
        render_thumbnail(c)
    write("index.html", page(c, "robotics", "", "/"))
    write("defense/index.html", page(c, "defense", "../", "/defense/"))
    write("space/index.html", page(c, "space", "../", "/space/"))
    if pdf:
        print_pdf("index.html", "ryan_cao_portfolio.pdf")


if __name__ == "__main__":
    main()
