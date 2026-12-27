"""Checks the built site against the approved PERS-7 plan.

Run: python -m unittest discover tests   (after python build.py)
"""
import os
import re
import struct
import unittest
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHONE_FREE = ["resume/resume.html"]
PAGES = {"": "index.html", "defense": "defense/index.html", "space": "space/index.html"}


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


class Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.meta = [], [], {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a and tag == "section":
            self.ids.append(a["id"])
        for k in ("href", "src"):
            if k in a:
                self.refs.append(a[k])
        if tag == "meta" and "content" in a:
            self.meta[a.get("property") or a.get("name")] = a["content"]


def parse(rel):
    p = Collect()
    p.feed(read(rel))
    return p


class SiteTest(unittest.TestCase):
    # PERS-7 answer: plain link leads arm, Hason, campervan; /defense uses the kit's
    # Hason, campervan, arm; /space uses arm, campervan, Hason; ME 250 follows the leads.
    def test_lead_orders(self):
        expected = {
            "": ["quadruped-arm", "hason", "campervan", "me250"],
            "defense": ["hason", "campervan", "quadruped-arm", "me250"],
            "space": ["quadruped-arm", "campervan", "hason", "me250"],
        }
        for key, rel in PAGES.items():
            self.assertEqual(parse(rel).ids, expected[key], rel)

    # PERS-7 assumptions: no bracketed unknowns, no Hason 1,000% figure, no "client sites",
    # no GD&T / ANSYS / MATLAB claims, Exodus stays off.
    def test_banned_text_absent(self):
        for rel in PAGES.values():
            text = read(rel)
            self.assertNotRegex(text, r"[\[\]]", rel)
            for banned in ("1,000", "1000%", "client sites", "GD&amp;T", "GD&T", "ANSYS", "MATLAB", "Exodus"):
                self.assertNotIn(banned, text, rel)

    # PERS-7 assumption: USC is a pre-college summer internship in 2023.
    def test_usc_labelled_pre_college(self):
        text = read("index.html")
        self.assertIn("Pre-college summer internship (2023) · USC Viterbi", text)
        self.assertIn("Jun to Aug 2023", text)

    # RYGI-4 answer (written in): no 1000% figure, no placeholder for facts Ryan could not supply
    # (arm mass saved, stress, power numbers), no em dash; no code file was sent, so no Code section.
    def test_unsupplied_facts_absent(self):
        for rel in PAGES.values():
            text = read(rel)
            for absent in ("\u2014", "Arm mass saved", "Peak stress", "Battery bank</td>", 'id="code"', "gripper_servo"):
                self.assertNotIn(absent, text, rel)

    # RYGI-4 answers: poster and USC photos shown now, Hason machines with Ryan's role, outdoor leg test left out,
    # no GitHub link.
    def test_photos_and_links_as_answered(self):
        text = read("index.html")
        for shown in ("photos/usc-poster.jpg", "photos/hason-press.jpg", "photos/hason-punch.jpg",
                      "I installed and operated this press", "Ram ProMaster 2500"):
            self.assertIn(shown, text)
        self.assertNotIn("github.com", text)

    # PERS-7 contact answer: no phone number on the public pages.
    def test_no_phone_number(self):
        for rel in list(PAGES.values()) + PHONE_FREE:
            self.assertNotRegex(read(rel), r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", rel)

    # PERS-7 checks before publishing: every local link and picture resolves.
    def test_local_references_resolve(self):
        for rel in PAGES.values():
            base = os.path.dirname(os.path.join(ROOT, rel))
            for ref in parse(rel).refs:
                if re.match(r"(https?:|mailto:|#)", ref):
                    continue
                self.assertTrue(os.path.exists(os.path.normpath(os.path.join(base, ref))), (rel, ref))

    # PERS-7 builder spec: anchors #campervan, #quadruped-arm, #hason, #me250.
    def test_anchor_names(self):
        self.assertEqual(sorted(parse("index.html").ids), sorted(["campervan", "quadruped-arm", "hason", "me250"]))

    # Ryan's ask: a thumbnail for the portfolio link in his LinkedIn Featured section. LinkedIn reads
    # og:image from the live page, X reads twitter:image; both must name the same absolute URL of a
    # 1200 x 627 PNG (LinkedIn's minimum share image size) that the site publishes.
    def test_link_preview_thumbnail(self):
        for rel in PAGES.values():
            meta = parse(rel).meta
            self.assertEqual(meta.get("og:image"), "https://ryanthecao.github.io/thumbnail.png", rel)
            self.assertEqual(meta.get("twitter:image"), "https://ryanthecao.github.io/thumbnail.png", rel)
            self.assertEqual(meta.get("twitter:card"), "summary_large_image", rel)
        with open(os.path.join(ROOT, "thumbnail.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", head[16:24]), (1200, 627))


if __name__ == "__main__":
    unittest.main()
