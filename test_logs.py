"""Tests for log checks and the detail report in aggregate_open.py. All logs are synthetic."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import aggregate_open
import open_suite as suite
import run_open
from test_open_runs import MACHINE

PERFECT = suite.reference_replies(suite.expected)
IDS = [uid for uid, _, _ in suite.build()]
SECRET = "PRIVATE REPLY TEXT"


def settings(model="qwen3", precision="nf4", order="original", **changes):
    checkpoint, revision = run_open.MODELS[model]
    return {**dict(suite=suite.VERSION, checkpoint=checkpoint, revision=revision,
                   precision=precision, order=order, limit=run_open.LIMIT), **MACHINE,
            "layers_nf4": 1 if precision == "nf4" else 0, **changes}


def records(info, replies=PERFECT):
    return [dict(id=uid, run=info, reply=replies[uid], tokens=[info.get("stops", [2])[0]] if info.get("stops") else [2],
                 prompt_sha256=run_open.digest(run_open.stimulus(text, info["order"])))
            for uid, text, _ in suite.build()]


class Logs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def save(self, rows, name="log", end=""):
        path = self.folder / name
        path.write_text("".join(json.dumps(r) + "\n" for r in rows) + end, encoding="utf-8")
        return path

    def grid(self, conditions, changes=None):
        """Save one log per condition. changes maps a condition to altered settings."""
        return [self.save(records(settings(*c, **(changes or {}).get(c, {}))), "-".join(c))
                for c in sorted(conditions)]

    def command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                aggregate_open.main([str(a) for a in args])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def refuse(self, path, message):
        """Both readers and the command must refuse this log for the stated reason."""
        for reader in (aggregate_open.read_run, aggregate_open.detail):
            with self.assertRaisesRegex(ValueError, message):
                reader(path)
        code, out, err = self.command("--detail", path)
        self.assertEqual((code, out), (2, ""))
        self.assertRegex(err, message)
        self.assertNotIn("Traceback", err)
        self.assertNotIn(SECRET, err)


class Settings(Logs):
    def test_layer_count_must_match_precision(self):
        for precision, layers in (("nf4", 0), ("bf16", 5), ("nf4", None), ("nf4", True),
                                  ("nf4", -1), ("bf16", False), ("nf4", "1")):
            with self.subTest(precision=precision, layers=layers):
                info = settings(precision=precision, layers_nf4=layers)
                self.refuse(self.save(records(info)), "4-bit layer count")
        for precision in ("nf4", "bf16"):
            path = self.save(records(settings(precision=precision)))
            self.assertEqual(aggregate_open.read_run(path), ("qwen3", precision, "original", PERFECT))

    def test_every_recorded_setting_is_required(self):
        good = settings()
        for name in good:
            with self.subTest(missing=name):
                info = {k: v for k, v in good.items() if k != name}
                rows = records(good)
                self.refuse(self.save([dict(r, run=info) for r in rows]), "line 1: ")
        for info in (None, [], "text", settings(packages={}), settings(stops=[]),
                     settings(limit=64), settings(suite="other"), settings(revision="other")):
            with self.subTest(info=info):
                self.refuse(self.save([dict(r, run=info) for r in records(good)]), "line 1: ")

    def test_settings_cannot_change_within_a_run(self):
        rows = records(settings())
        rows[40] = dict(rows[40], run=settings(gpu="another"))
        self.refuse(self.save(rows), "line 41: run settings differ")

    def test_paired_orders_share_settings(self):
        target = ("phi35", "nf4", "reversed")
        for change in (dict(packages={"torch": "another"}), dict(gpu="another"),
                       dict(cuda="another"), dict(python="another"), dict(stops=[2, 3]),
                       dict(pad=9), dict(layers_nf4=2), dict(added_field=None)):
            with self.subTest(change=change):
                paths = self.grid(aggregate_open.FOLLOWUP, {target: change})
                message = f"orders of phi35 nf4 differ in: {next(iter(change))}$"
                with self.assertRaisesRegex(ValueError, message):
                    aggregate_open.load_grid(paths)

    def test_models_and_precisions_can_differ(self):
        for grid in (aggregate_open.PLANNED, aggregate_open.FOLLOWUP):
            changes = {c: dict(pad=len(c[0] + c[1]), stops=[len(c[0]), 7]) for c in grid}
            runs = aggregate_open.load_grid(self.grid(grid, changes))
            self.assertEqual([r[:3] for r in runs], sorted(grid))
            self.assertTrue(all(len(r) == 4 and r[3] == PERFECT for r in runs))


class Detail(Logs):
    def test_cap_requires_no_terminal_token(self):
        rows = records(settings())
        rows[0]["tokens"] = [1] * run_open.LIMIT
        rows[1]["tokens"] = [1] * (run_open.LIMIT - 1) + [2]
        self.assertEqual(aggregate_open.detail(self.save(rows))["capped"], 1)
        for tokens in ([], [1], [2, 2], [1] * (run_open.LIMIT + 1)):
            rows[0]["tokens"] = tokens
            with self.assertRaises(ValueError):
                aggregate_open.read_run(self.save(rows))

    def test_complete_log(self):
        for order in ("original", "reversed"):
            info = settings(order=order)
            code, out, err = self.command("--detail", self.save(records(info)))
            result = json.loads(out)
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(result["run"], info)
            self.assertEqual(result["records"], dict(expected=96, recorded=96, answered=96,
                                                     failed=0, omitted=0, complete=True))
            self.assertEqual(result["scores"], json.loads(json.dumps(suite.score(PERFECT))))
            self.assertEqual((result["failures"], result["omitted_ids"]), ([], []))

    def test_omitted_and_failed_rows_are_misses(self):
        rows = records(settings(order="reversed"))[:40]
        rows[-1] = dict(rows[-1], reply=None, error="RuntimeError")
        path = self.save(rows)
        result = aggregate_open.detail(path)
        self.assertEqual(result["records"], dict(expected=96, recorded=40, answered=39,
                                                 failed=1, omitted=56, complete=False))
        self.assertEqual(result["failures"], [dict(id=IDS[39], error="RuntimeError")])
        self.assertEqual(result["omitted_ids"], IDS[40:])
        scores = result["scores"]
        self.assertEqual(scores["replies"], dict(usable=39, malformed=0, missing=57))
        self.assertEqual((scores["work_all"]["right"], scores["work_all"]["of"]), (39, 96))
        self.assertEqual(scores["primary_work_quartets"]["of"], 24)
        with self.assertRaisesRegex(ValueError, "40 of 96 records"):
            aggregate_open.read_run(path)

    def test_failure_in_a_full_log(self):
        rows = records(settings())
        rows[-1] = dict(rows[-1], reply=None, error="OutOfMemoryError")
        path = self.save(rows)
        self.assertFalse(aggregate_open.detail(path)["records"]["complete"])
        with self.assertRaisesRegex(ValueError, "failed run"):
            aggregate_open.read_run(path)

    def test_gap_is_reported(self):
        rows = records(settings())
        result = aggregate_open.detail(self.save(rows[:10] + rows[12:]))
        self.assertEqual(result["omitted_ids"], IDS[10:12])

    def test_reply_text_is_never_printed(self):
        replies = dict(PERFECT, **{IDS[0]: SECRET})
        code, out, err = self.command("--detail", self.save(records(settings(), replies)))
        self.assertEqual(code, 0)
        self.assertNotIn(SECRET, out + err)
        self.assertEqual(json.loads(out)["scores"]["replies"]["malformed"], 1)


class Damaged(Logs):
    def test_cut_off_line_is_never_dropped(self):
        rows = records(settings(), dict(PERFECT, **{IDS[20]: SECRET}))
        whole = json.dumps(rows[20])
        for end in (whole[:-1], whole[:len(whole) // 2], "{"):
            with self.subTest(length=len(end)):
                self.refuse(self.save(rows[:20], end=end), "line 21: damaged or cut-off")
        # A last record without a final newline is still whole.
        result = aggregate_open.detail(self.save(rows[:20], end=whole))
        self.assertEqual(result["records"]["recorded"], 21)

    def test_wrong_rows(self):
        rows = records(settings())
        other_order = records(settings(order="reversed"))[5]["prompt_sha256"]
        for n, change, message in (
                (5, dict(prompt_sha256="0" * 64), "line 6: prompt hash"),
                (5, dict(prompt_sha256=other_order), "line 6: prompt hash"),
                (5, dict(id=IDS[4]), "line 6: repeated id"),
                (5, dict(id="unknown"), "line 6: unknown id"),
                (5, dict(id=[]), "line 6: unknown id"),
                (5, dict(reply=None), "line 6: neither"),
                (5, dict(reply=7), "line 6: neither"),
                (5, dict(error="RuntimeError"), "line 6: invalid failure"),
                (5, dict(reply=None, error=SECRET), "line 6: invalid failure"),
                (5, dict(reply=None, error=None), "line 6: invalid failure"),
                (5, dict(reply=None, error=""), "line 6: invalid failure")):
            with self.subTest(change=str(change)[:40]):
                changed = rows[:n] + [dict(rows[n], **change)] + rows[n + 1:]
                self.refuse(self.save(changed), message)
                self.refuse(self.save(changed[:20]), message)
        self.refuse(self.save(rows[:6] + rows[5:]), "line 7: repeated id")
        self.refuse(self.save(rows[::-1]), "line 2: repeated id or wrong row order")

    def test_other_files(self):
        self.refuse(self.save([]), "no records")
        self.refuse(self.save([], end="\n"), "line 1: damaged")
        self.refuse(self.save([[1], "text"]), "line 1: not a run_open.py record")
        choice = [dict(id=r["id"], run=r["run"], prompt_sha256=r["prompt_sha256"], yes_logit=1.0)
                  for r in records(settings())]
        self.refuse(self.save(choice), "line 1: not a run_open.py record")
        path = self.folder / "binary"
        path.write_bytes(b"\xff\xfe\x00")
        self.refuse(path, "not a UTF-8")


class CommandLine(Logs):
    def test_csv_is_unchanged(self):
        header = (run_open.ROOT / "data" / "open_scores.csv").read_text(encoding="utf-8").split("\n")[0]
        for grid in (aggregate_open.PLANNED, aggregate_open.FOLLOWUP):
            code, out, err = self.command(*self.grid(grid))
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(out.split("\n")[0], header)
            rows = list(csv.DictReader(io.StringIO(out)))
            self.assertEqual({r["work_all"] for r in rows}, {"96"})
            self.assertEqual(len(rows), len(grid))

    def test_clean_errors(self):
        path = self.save(records(settings()))
        for args in ((), ("--detail", path, path), ("--detail",), (path,),
                     (self.folder / "absent",), ("--detail", self.folder / "absent"),
                     ("--detail", self.folder)):
            with self.subTest(args=len(args)):
                code, out, err = self.command(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
