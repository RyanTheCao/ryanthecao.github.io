"""Builds the portfolio from content.json.

Usage: python build.py          writes index.html, defense/index.html, space/index.html
       python build.py --pdf    also prints ryan_cao_portfolio.pdf and resume.pdf with headless Chrome or Edge

A fact with no value in content.json (a number, a context line, a code file) is left out
of the HTML itself, not hidden by a style. A picture appears only when its file
exists in photos/. A contact link appears only when it is set and, for the
resume, only when the file exists. The Code section appears only when content.json
lists a code file.
"""
import html
import json
import os
import shutil
import subprocess
import sys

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
<link rel="stylesheet" href="{p}style.css">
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


def page(c, lead, prefix, url_path):
    links = contact_links(c)
    href = lambda h: esc(h if h.startswith(("mailto:", "http")) else prefix + h)
    cl = "".join('<a%s href="%s">%s</a>' % (' class="primary"' if i == 0 else "", href(h), esc(t)) for i, (t, h) in enumerate(links))
    lead_order = c["orders"][lead]
    nav = '<a href="#%s">Systems</a>' % esc(c["projects"][lead_order[0]]["anchor"])
    nav += '<a href="#code">Code</a>' if c.get("code") else ""
    nav += "".join('<a%s href="%s">%s</a>' % (' class="p"' if t.startswith("Resume") else "", href(h), esc(t))
                   for t, h in links if t.startswith(("Resume", "LinkedIn", "GitHub")))
    order = lead_order + [k for k in c["projects"] if k not in lead_order and k != "me250"] + ["me250"]
    body = "\n".join(project(c, c["projects"][k], i + 1, prefix) for i, k in enumerate(order))
    stats = "".join("<div><b>%s</b><span>%s</span></div>" % (esc(s["value"]), esc(s["label"])) for s in c["stats"])
    tools = "".join("<div><b>%s</b>%s</div>" % (esc(g["label"].upper()), DOT.join(esc(x) for x in g["items"])) for g in c["toolgroups"])
    closing = "".join("<h3>%s</h3><p>%s</p>" % (esc(x["label"]), esc(x["text"])) for x in c["closing"])
    return TEMPLATE.format(
        title=esc(c["site"]["title"]), desc=esc(c["site"]["description"]),
        canon=esc(c["site"]["origin"] + url_path), p=prefix, name=esc(c["name"]),
        tag=esc(c["tagline"]), head=esc(c["headline"]), cl=cl, nav=nav, stats=stats, tools=tools,
        body=body, code=code_section(c), closing=closing)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def print_pdf(src, pdf):
    browser = next((b for b in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.path.exists(b)), shutil.which("chrome"))
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=" + os.path.join(ROOT, pdf),
                    "file:///" + os.path.join(ROOT, src).replace("\\", "/")], check=True)


def main():
    c = load()
    pdf = "--pdf" in sys.argv
    # The resume is printed first because the pages link to resume.pdf only once it exists.
    if pdf:
        print_pdf("resume/resume.html", "resume.pdf")
    write("index.html", page(c, "robotics", "", "/"))
    write("defense/index.html", page(c, "defense", "../", "/defense/"))
    write("space/index.html", page(c, "space", "../", "/space/"))
    if pdf:
        print_pdf("index.html", "ryan_cao_portfolio.pdf")


if __name__ == "__main__":
    main()
