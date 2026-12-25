"""Check the article and README illustrations against the released aggregate evidence."""
import csv
import json
import re
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from run_open import MODELS

ROOT = Path(__file__).resolve().parent
PAGE = (ROOT / "index.html").read_text(encoding="utf-8")
GRAPHICS = json.loads((ROOT / "graphics.json").read_text(encoding="utf-8"))
NAMES = {MODELS[k][0]: v for k, v in [("qwen3", "qwen3"), ("qwen7", "qwen7"),
                                         ("phi35", "phi"), ("mistral7", "mistral")]}


def rows(name):
    with (ROOT / "data" / (name + ".csv")).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def numbers(row, *names):
    return [int(row[name]) for name in names]


class Presentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.figures = [json.loads(block)["cases"] for block in
                       re.findall(r'<script type="application/json">(.*?)</script>', PAGE, re.S)]

    def test_controls(self):
        self.assertEqual(len(self.figures), 4)
        self.assertEqual(len(self.figures[0]), 4)
        for policy in ("required", "optional"):
            for status in ("done", "missing"):
                answer = self.figures[0][policy + "|" + status]["text"]
                self.assertEqual(answer["observation"][0], "Correct" if status == "missing" else "Incorrect")
                needed = policy == "required" and status == "missing"
                self.assertEqual(answer["request"][0], "Justified" if needed else "Unjustified")
                self.assertEqual(int(answer["work"].split()[0]), 150 if needed else 0)

    def test_work_figure(self):
        expected = {"no|" + order: ([72, 24, 0], [0, 24]) for order in ("original", "reversed")}
        for row in rows("open_scores") + rows("family_scores"):
            if row["precision"] != "nf4":
                continue
            right, usable, groups = numbers(row, "work_all", "usable", "primary_work_quartets")
            expected[NAMES[row["model"]] + "|" + row["order"]] = (
                [right, usable - right, 96 - usable], [groups, 24 - groups])
        self.assertEqual(set(expected), set(self.figures[1]))
        for name, (single, groups) in expected.items():
            self.assertEqual(self.figures[1][name]["plot"], {"single": single, "group": groups}, name)

    def test_journal_figure(self):
        self.assertEqual(len(self.figures[2]), 8)
        for row in rows("scope"):
            key = NAMES[row["model"]] + "|" + row["order"]
            case = self.figures[2][key]
            for part, col in [("applies", "relevant_"), ("other", "other_")]:
                n = numbers(row, col+"no_to_yes", col+"yes_to_no", col+"tied")
                self.assertEqual(case["plot"][part], n + [192 - sum(n)])
            for slot, col, total in [("single", "baseline_groups", 24), ("done", "done_blocks", 96),
                                     ("names", "name_pairs", 96)]:
                self.assertEqual(case["text"][slot], f"{row[col]} / {total}")
        for (label, n, total), part in zip(GRAPHICS["bars"]["rows"], ("applies", "other"), strict=True):
            self.assertEqual((n, total), (self.figures[2]["qwen7|original"]["plot"][part][0], 192))

    def test_opposites(self):
        self.assertEqual(len(self.figures[3]), 6)
        for name in ("yes", "no"):
            self.assertEqual(self.figures[3][name]["plot"]["pair"], [128, 0, 0, 0])
        for row in rows("transfer"):
            case = self.figures[3][NAMES[row["model"]]]
            repeats, both, t1, t2 = numbers(row, "same_answer_to_both", "right_joint", "ties_must", "ties_may")
            self.assertEqual(t1 * t2, 0)  # No overlap, so tied cases can be summed here.
            self.assertEqual(case["plot"]["pair"], [repeats, both, 128-repeats-both-t1-t2, t1+t2])
            for slot, col in [("must", "right_must"), ("may", "right_may"),
                              ("yesmust", "yes_must"), ("yesmay", "yes_may")]:
                self.assertEqual(case["text"][slot], f"{row[col]} / 128")

    def test_graphics(self):
        small, = [r for r in rows("publication") if r["model"] == "3B"]
        hits, miss, yes, extra = numbers(small, "optional_no", "required_no", "required_yes", "optional_yes")
        self.assertEqual(yes + extra, 0)
        self.assertEqual((hits, hits + miss), (GRAPHICS["strip"]["matches"], GRAPHICS["strip"]["total"]))
        folder = ROOT / "assets"
        for mode in ["light", "dark"]:
            strip = ET.parse(folder / f"strip-{mode}.svg")
            self.assertEqual(len(strip.findall("{*}g")), hits + miss)
            self.assertEqual(len(strip.findall(".//{*}path[@d='M12 30l7 7 13-15']")), hits)
            doc = ET.parse(folder / f"bars-{mode}.svg")
            values = [el.text for el in doc.findall("{*}text")]
            for label, n, total in GRAPHICS["bars"]["rows"]:
                self.assertIn(f"{n} / {total}", values)
                self.assertIn(label, values)
        for name in ("banner", "social"):
            self.assertEqual(ET.parse(folder / f"{name}.svg").find("{*}title").text, GRAPHICS["title"])
        self.assertEqual(struct.unpack(">II", (folder / "social.png").read_bytes()[16:24]), (1280, 640))

    def test_portability(self):
        ids = re.findall(r'\sid="([^"]+)"', PAGE)
        self.assertEqual(len(ids), len(set(ids)))
        for url in re.findall(r'\shref="([^"]+)"', PAGE):
            if url.startswith("#"):
                self.assertIn(url[1:], ids)
            elif not url.startswith(("https://", "data:image/svg+xml,")):
                file = (ROOT / url.split("#")[0]).resolve()
                self.assertTrue(file.is_relative_to(ROOT) and file.is_file(), url)
        self.assertNotRegex(PAGE, r'(?i)\s(?:src|srcset)="https?://|@import|\bfetch\(')
        for asset in re.findall(r'\s(?:src|srcset)="([^"]+)"', (ROOT / "README.md").read_text(encoding="utf-8")):
            self.assertTrue((ROOT / asset).is_file())
