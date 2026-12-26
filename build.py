"""Builds the portfolio from content.json.

Usage: python build.py          writes index.html, defense/index.html, space/index.html
       python build.py --pdf    also prints ryan_cao_portfolio.pdf and resume.pdf with headless Chrome or Edge

An entry whose value is null (a number or fact Ryan has not supplied) is left out
of the HTML itself, not hidden by a style. A picture appears only when its file
exists in photos/. A contact link appears only when it is set and, for the
resume, only when the file exists.
"""
import html
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
esc = html.escape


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
    return out


def project(p, prefix):
    kv = [(n["label"], n["value"]) for n in p["numbers"] if n["value"] is not None]
    pr = p["process"]
    process = pr if all(pr.get(k) for k in ("v1", "failed", "fix")) else None
    pics = [v for v in p["visuals"] if os.path.exists(os.path.join(ROOT, "photos", v["file"]))]

    s = ['<section class="project" id="%s">' % esc(p["anchor"])]
    s.append('<p class="kicker">%s</p>' % esc(p["kicker"]))
    s.append("<h2>%s</h2>" % esc(p["title"]))
    s.append('<p class="summary">%s</p>' % esc(p["summary"]))
    side = ""
    if p["did"]:
        side += "<h3>What I did</h3><ul>%s</ul>" % "".join("<li>%s</li>" % esc(d) for d in p["did"])
    if p["skills"]:
        side += '<h3>Skills</h3><p class="chips">%s</p>' % "".join("<span>%s</span>" % esc(k) for k in p["skills"])
    if process:
        side += ("<h3>Process</h3><ol><li><b>Version 1.</b> %s</li><li><b>What failed.</b> %s</li>"
                 "<li><b>The fix.</b> %s</li></ol>") % (esc(process["v1"]), esc(process["failed"]), esc(process["fix"]))
    if side or pics:
        s.append('<div class="grid%s">' % ("" if pics and side else " no-pics" if not pics else " no-side"))
        if side:
            s.append('<div class="side">%s</div>' % side)
        if pics:
            s.append('<div class="vis n%d">%s</div>' % (len(pics), "".join(
                '<figure><img src="%sphotos/%s" alt="%s" loading="lazy"></figure>' % (prefix, esc(v["file"]), esc(v["alt"]))
                for v in pics)))
        s.append("</div>")
    if kv:
        s.append('<ul class="stats">%s</ul>' % "".join("<li><b>%s</b>%s</li>" % (esc(k), esc(v)) for k, v in kv))
    s.append("</section>")
    return "\n".join(s)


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
</head>
<body>
<main>
<header class="cover">
<h1>{name}</h1>
<p class="tagline">{tag}</p>
<p class="headline">{head}</p>
<p class="contact">{cl}</p>
</header>
{body}
<footer class="closing">
{closing}
</footer>
</main>
</body>
</html>
"""


def page(c, lead, prefix, url_path):
    cl = "".join('<a%s href="%s">%s</a>' % (
        ' class="primary"' if i == 0 else "",
        esc(h if h.startswith(("mailto:", "http")) else prefix + h), esc(t))
        for i, (t, h) in enumerate(contact_links(c)))
    lead_order = c["orders"][lead]
    order = lead_order + [k for k in c["projects"] if k not in lead_order and k != "me250"] + ["me250"]
    body = "\n".join(project(c["projects"][k], prefix) for k in order)
    closing = "".join("<h3>%s</h3><p>%s</p>" % (esc(x["label"]), esc(x["text"])) for x in c["closing"])
    return TEMPLATE.format(
        title=esc(c["site"]["title"]), desc=esc(c["site"]["description"]),
        canon=esc(c["site"]["origin"] + url_path), p=prefix, name=esc(c["name"]),
        tag=esc(c["tagline"]), head=esc(c["headline"]), cl=cl, body=body, closing=closing)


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
