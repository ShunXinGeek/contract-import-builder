"""Run with Python -B. Set GCM_APP_ROOT to include isolated browser tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_contract import validate

APP = os.environ.get("GCM_APP_ROOT")


class ContractTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def write(self, value, name="contract.txt"):
        path = self.folder / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
        return path

    def test_legacy(self):
        data = {"01": {"title": "01", "content": "Text", "translation_tc": "條款"},
                "entries": {"title": "Index", "content": "Text"}}
        manifest = self.write({"01": ["translation_tc"], "entries": []}, "inventory.json")
        self.assertEqual(validate(self.write(data), manifest)["translation_tc"], 1)
        data["01"]["translation"] = "条款"
        with self.assertRaises(ValueError):
            validate(self.write(data), manifest)

    def test_invalid(self):
        for key in ["", "a b", "toString", "__proto__", "hasOwnProperty", "$contract", "a&b"]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(self.write({key: {"title": "Text", "content": "text"}}), None)
        for row in [{"title": "A"}, {"content": "x", "title": " "},
                    {"title": "A", "content": "x", "other": "field"}]:
            with self.assertRaises(ValueError):
                validate(self.write({"1": row}), None)
        file = self.folder / "dup.txt"
        file.write_text('{"1":{},"1":{"title":"a","content":"b"}}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate(file, None)

    def test_inventory(self):
        row = {"sourceNumber": "SCC 3B", "sourceTitle": "Gender", "sourceLocation": "p1",
               "expectedTitle": "SCC 3B: Gender", "translations": []}
        inv = self.write({"shortName": "SCC", "entries": {"SCC3B": row}}, "source.json")
        data = {"SCC3B": {"title": row["expectedTitle"], "content": "Text"}}
        self.assertFalse(validate(self.write(data), inv)["warnings"])
        for key, title in [("SCC3B", "SCC 4: Gender"), ("SCC3", "SCC 3B: Gender")]:
            with self.assertRaises(ValueError):
                validate(self.write({key: {"title": title, "content": "text"}}), inv)
        for meta in [{"shortName": "GCC", "name": "Test"}, {"name": "Test", "shortName": "SCC", "sourceId": "x"}]:
            with self.assertRaises(ValueError):
                validate(self.write(dict(data, **{"$contract": meta})), inv)

    def test_special_headings(self):
        data = {"12": {"title": "第12條：費用", "content": "text"},
                "3": {"title": "Clause 3.1: Other", "content": "text"},
                "SCC8": {"title": "GCC Clause 8: Payment", "content": "text"},
                "SCC23": {"title": "SCC 23: Amendment to GCC Clause 8", "content": "text"}}
        warnings = validate(self.write(data), None, "SCC")["warnings"]
        self.assertEqual([msg.split(":")[0] for msg in warnings], ["3", "SCC8"])

    def test_advisories(self):
        for title in ["SCC 1 Gender", "SCC 1: SCC 1: Gender", "Assignment", "SCC 10: Wrong"]:
            data = {"SCC1": {"title": title, "content": "x"}}
            with self.subTest(title=title):
                self.assertTrue(validate(self.write(data), None, "SCC")["warnings"])
        data = {key: {"title": key, "content": "x"} for key in ["1", "SCC1", "1.1", "1.10"]}
        self.assertEqual(len(validate(self.write(data), None, "SCC")["warnings"]), 1)

    @unittest.skipUnless(APP, "set GCM_APP_ROOT for browser checks")
    def test_browser(self):
        for short, cases in {
            "FIDIC": [("8.4", "Sub-Clause 8.4: Extension", "Extension"),
                      ("20.1", "Clause 20.1: Claims", "Claims")],
            "NEC": [("60.1", "Clause 60.1 – Events", "Events"), ("Z1.2", "Z 1.2: Rules", "Rules")],
            "PC": [("PC1", "PC 1: (Not used)", "(Not used)"), ("PC2A", "PC 2A: Deleted", "Deleted")],
            "合同A": [("12", "第12条：工程变更", "工程变更"), ("15", "第15條：費用", "費用")],
            "SCC": [("SCC23", "SCC 23: Amendment to GCC Clause 3", "Amendment to GCC Clause 3"),
                    ("SCC3B", "SCC 3B: (Not used)", "(Not used)")],
            "GCC": [("3", "Clause 3: Assignment", "Assignment"), ("30", "30. Reserved", "Reserved"),
                    ("3A", "Clause 3A", ""), ("3.1", "Clause 3.1: Fees", "Fees"),
                    ("1.1", "1.1: Terms", "Terms"), ("1.10", "1.10: Dates", "Dates"),
                    ("01", "01", ""), ("8", "8 months notice", "8 months notice"),
                    ("SCHEDULE-01", "Schedule 1: Fees", "Schedule 1: Fees")],
        }.items():
            with self.subTest(short=short):
                data, rows, links, extra = {}, {}, [], []
                for key, title, tail in cases:
                    data[key] = {"title": title, "content": "<p>Text</p>"}
                    label = key if short in ("PC", "SCC") else short + " " + key
                    rows[key] = {"sourceNumber": key, "sourceLocation": "test " + key, "sourceTitle": tail,
                                 "expectedTitle": title, "translations": [],
                                 "graphTitle": label + (" · " + tail if tail else "")}
                if short == "GCC":
                    data["3"]["content"] = "<p>See Clause 30 and Clause 3.1.</p>"
                    links = [{"from": "3", "to": "30"}, {"from": "3", "to": "3.1"}]
                    data["SCHEDULE-01"]["content"] = "<p>See Clause 1.2 below</p>" + "<p>Line</p>" * 35 + "<p>1.2 Rates</p>" + "<p>Line</p>" * 35
                    links.append({"from": "SCHEDULE-01", "item": "1.2"})
                if short == "SCC":
                    related = self.write({"$contract": {"shortName": "GCC", "name": "General Conditions"},
                                          "3": {"title": "Clause 3: Assignment", "content": "Text"}}, "related.txt")
                    extra = ["--related", str(related)]
                    data["SCC23"]["content"] = "<p>GCC Clause 3 is amended.</p>"
                    links = [{"from": "SCC23", "contract": "GCC", "to": "3"}]
                if short == "PC":
                    data["$contract"] = {"shortName": "PC", "name": "Particular Conditions"}
                if short == "合同A":
                    data["12"].update(translation="简体", translation_tc="繁體")
                    rows["12"]["translations"] = ["translation", "translation_tc"]
                    data["15"]["translation_tc"] = "費用"
                    rows["15"]["translations"] = ["translation_tc"]
                    data["12"]["content"] = "<table><tr><td>费用</td></tr></table>"
                file = self.write(data)
                inv = self.write({"shortName": short, "entries": rows, "links": links}, "source.json")
                validate(file, inv)
                subprocess.run(["node", str(ROOT / "scripts/verify_import.cjs"), APP, str(file),
                                "--manifest", str(inv), *extra], check=True, timeout=90)


if __name__ == "__main__":
    unittest.main()
