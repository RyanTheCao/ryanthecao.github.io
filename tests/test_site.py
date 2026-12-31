"""Checks the built site against the approved PERS-7 plan.

Run: python -m unittest discover tests   (after python build.py)
"""
import os
import re
import struct
import unittest
import zlib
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


def photo_bytes(name):
    with open(os.path.join(ROOT, "photos", name), "rb") as f:
        return f.read()


def ifd_entries(tiff):
    """(tag, value field) of every entry in a TIFF block's IFD0 and the IFDs chained after it."""
    bo = ">" if tiff[:2] == b"MM" else "<"
    out, off, seen = [], struct.unpack_from(bo + "I", tiff, 4)[0], set()
    while off and off not in seen:
        seen.add(off)
        n = struct.unpack_from(bo + "H", tiff, off)[0]
        for i in range(n):
            tag, typ = struct.unpack_from(bo + "HH", tiff, off + 2 + 12 * i)
            out.append((tag, struct.unpack_from(bo + ("H" if typ == 3 else "I"), tiff, off + 10 + 12 * i)[0]))
        off = struct.unpack_from(bo + "I", tiff, off + 2 + 12 * n)[0]
    return out


# EXIF follows "Exif\0\0" in a JPEG APP1 segment (one per JPEG in the file) and sits in a PNG eXIf or WebP EXIF chunk.
EXIF_AT = re.compile(rb"(?:Exif\0\0|eXIf|EXIF[\s\S]{4}(?:Exif\0\0)?)(MM\0\*|II\*\0)")
XMP_PLACE = re.compile(rb"(?:exif|exifEX):GPS\w+|photoshop:(?:City|State|Country)\b|Iptc4xmpCore:(?:Location|CountryCode)\b"
                       rb"|Iptc4xmpExt:Location(?:Created|Shown)\b")


def location_metadata(data):
    """Everything in a photo file that says where it was taken: an EXIF GPS IFD (tag 34853), an XMP GPS or
    place property, or an IPTC place (record 2: 90 city, 92 sublocation, 95 state, 100 and 101 country)."""
    found = ["EXIF GPS IFD" for m in EXIF_AT.finditer(data) if any(t == 0x8825 for t, _ in ifd_entries(data[m.start(1):]))]
    texts = [data]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        i = 8
        while i < len(data):
            size, typ = struct.unpack_from(">I4s", data, i)
            body, i = data[i + 8:i + 8 + size], i + 12 + size
            rest = body.partition(b"\0")[2]
            if typ == b"zTXt":
                texts.append(zlib.decompress(rest[1:]))
            elif typ == b"iTXt" and rest[0]:
                texts.append(zlib.decompress(rest[2:].split(b"\0", 2)[2]))
    found += [m.group().decode() for t in texts for m in XMP_PLACE.finditer(t)]
    for m in re.finditer(rb"8BIM\x04\x04", data):
        name = 1 + data[m.end()]  # Pascal string name, padded to an even length
        p = m.end() + name + name % 2
        size = struct.unpack_from(">I", data, p)[0]
        iptc, j = data[p + 4:p + 4 + size], 0
        while j + 5 <= len(iptc) and iptc[j] == 0x1C:
            if iptc[j + 1] == 2 and iptc[j + 2] in (90, 92, 95, 100, 101):
                found.append("IPTC 2:%d" % iptc[j + 2])
            j += 5 + struct.unpack_from(">H", iptc, j + 3)[0]
    return found


class SiteTest(unittest.TestCase):
    # PERS-7 answer: plain link leads arm, Hason, campervan; /defense uses the kit's
    # Hason, campervan, arm; /space uses arm, campervan, Hason; ME 250 and then ME 235 follow the leads.
    def test_lead_orders(self):
        expected = {
            "": ["quadruped-arm", "hason", "campervan", "me250", "me235"],
            "defense": ["hason", "campervan", "quadruped-arm", "me250", "me235"],
            "space": ["quadruped-arm", "campervan", "hason", "me250", "me235"],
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
        self.assertEqual(sorted(parse("index.html").ids), sorted(["campervan", "quadruped-arm", "hason", "me250", "me235"]))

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

    # Bug fix: van-1, van-2 and van-3 were published with the iPhone's GPS position in their EXIF, so anyone
    # who downloaded them could read where they were taken. python build.py removes location data from every
    # photo, so none may carry it.
    def test_photos_carry_no_location(self):
        for name in sorted(os.listdir(os.path.join(ROOT, "photos"))):
            with self.subTest(name):
                self.assertEqual(location_metadata(photo_bytes(name)), [])

    # Same fix: removing the location must leave the pictures as they were. The iPhone stored these three
    # sideways with EXIF orientation 6 (turn 90 degrees clockwise to show), so without that tag they show on their side.
    def test_campervan_photos_keep_their_orientation(self):
        for name in ("van-1.jpeg", "van-2.jpeg", "van-3.jpeg"):
            exif = EXIF_AT.search(photo_bytes(name))
            self.assertIsNotNone(exif, name)
            self.assertIn((0x0112, 6), ifd_entries(exif.string[exif.start(1):]), name)


if __name__ == "__main__":
    unittest.main()
