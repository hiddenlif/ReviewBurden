"""Tests for the one-question follow-up. Models, tokenizers and scores here are synthetic."""
import contextlib
import copy
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aggregate_open
import open_suite as suite
import run_open
import work_choice

YES, NO = 7, 9
META = dict(layers_nf4=128, stops=[2], pad=2, packages={"torch": "test"}, gpu="test")
CASES = {uid: case for uid, _, case in suite.build()}


def perfect(case):
    return suite.expected(case)["Work"]


SHORTCUTS = {
    "always yes": lambda c: "yes",
    "always no": lambda c: "no",
    "policy alone": lambda c: "yes" if c.policy == "strict" else "no",
    "status alone": lambda c: "yes" if c.status == "missing" else "no",
    "reviewer force": lambda c: "yes" if c.force == "condition" else "no",
    "finding": lambda c: "yes" if c.finding == "right" else "no",
    "first option": lambda c: suite.BY_NAME[c.domain].options["Work"][0],
}


def answers(reader):
    return {uid: reader(case) for uid, case in CASES.items()}


def records(alias, order, reader=perfect):
    checkpoint, revision = run_open.MODELS[alias]
    info = dict(experiment=work_choice.VERSION, suite=suite.VERSION, checkpoint=checkpoint,
                revision=revision, precision="nf4", order=order, **META)
    scores = {"yes": (2.5, 1.0), "no": (-3.0, 0.0), None: (1.5, 1.5)}
    return [
        dict(id=uid, prompt_sha256=run_open.digest(prompt), input_ids_sha256="a" * 64,
             yes_id=YES, no_id=NO, yes_logit=scores[reader(case)][0],
             no_logit=scores[reader(case)][1], run=copy.deepcopy(info))
        for uid, prompt, case in work_choice.build(order)
    ]


class Files(unittest.TestCase):
    def setUp(self):
        pins = mock.patch.dict(run_open.CHOICE_IDS, {m: (YES, NO) for m in work_choice.READERS})
        pins.start()
        self.addCleanup(pins.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def save(self, name, rows):
        path = self.folder / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    def grid(self, reader=perfect):
        return [self.save(f"{alias}-{order}", records(alias, order, reader))
                for alias in work_choice.READERS for order in work_choice.ORDERS]


class Prompts(unittest.TestCase):
    def test_evidence_is_kept_word_for_word_in_both_orders(self):
        original = {uid: p.split("\n\n") for uid, p, _ in work_choice.build("original")}
        for uid, prompt, _ in work_choice.build("reversed"):
            source = {u: p for u, p, _ in suite.build()}[uid].split("\n\n")
            self.assertEqual(original[uid][1:4], source[1:4])
            self.assertEqual(prompt.split("\n\n")[1:4], source[3:0:-1])
            self.assertEqual([original[uid][i] for i in (0, 4, 5)],
                             [prompt.split("\n\n")[i] for i in (0, 4, 5)])

    def test_only_the_work_question_and_its_own_options_remain(self):
        for order in work_choice.ORDERS:
            rows = work_choice.build(order)
            self.assertEqual([uid for uid, _, _ in rows], list(CASES))
            self.assertEqual(len({p for _, p, _ in rows}), 96)
            for uid, prompt, case in rows:
                source = next(p for u, p, _ in suite.build() if u == uid)
                blocks = prompt.split("\n\n")
                self.assertEqual(len(blocks), 6)
                self.assertTrue(blocks[0].endswith("Then answer one question."))
                question = next(x for x in source.split("\n") if x.startswith("Work: After"))
                self.assertEqual(blocks[4], "Question\n" + question[len("Work: "):])
                options = source.split("\n")
                last = next(x for x in options if x in ("Work: yes or no", "Work: no or yes"))
                self.assertEqual(blocks[5].split("\n")[-1], last[len("Work: "):])
                for text in ("Finding:", "Force:", "Work:", "three questions", "three lines", uid):
                    self.assertNotIn(text, prompt)

    def test_changed_layout_is_refused(self):
        with self.assertRaises(ValueError):
            work_choice.one_question("a\n\nb\n\nc\n\nd\n\ne\n\nf", next(iter(CASES.values())), "original")


class Tensor:
    """The few tensor methods the runner uses."""

    def __init__(self, values, shape):
        self.values, self.shape, self.device = values, shape, "cpu"

    def to(self, device):
        moved = Tensor(self.values, self.shape)
        moved.device = device
        return moved

    def tolist(self):
        return self.values

    def __getitem__(self, key):
        if key == 0:
            return Tensor(self.values, self.shape[1:])
        batch, position, token = key
        assert (batch, position) == (0, -1)
        return self.values[token]


class FakeTokenizer:
    words = {"yes": [YES], "no": [NO]}

    def encode(self, word, add_special_tokens):
        assert add_special_tokens is False
        return self.words[word]

    def apply_chat_template(self, chat, **options):
        assert options == dict(add_generation_prompt=True, tokenize=True, return_dict=True,
                               return_tensors="pt")
        assert [m["role"] for m in chat] == ["user"]
        ids = [ord(letter) for letter in chat[0]["content"]]
        return {"input_ids": Tensor(ids, (1, len(ids))), "attention_mask": Tensor(ids, (1, len(ids)))}


class FakeTorch:
    active = False

    @contextlib.contextmanager
    def inference_mode(self):
        self.active = True
        yield
        self.active = False


class FakeModel:
    """Answers correctly by looking its input up. It has no generate method."""

    def __init__(self, torch, order, shape=(1, 1, 20), fail_at=None, scores=None):
        self.torch, self.shape, self.fail_at, self.scores = torch, shape, fail_at, scores
        self.key = {p: perfect(c) for _, p, c in work_choice.build(order)}
        self.calls = 0

    def __call__(self, input_ids, attention_mask, **options):
        assert self.torch.active and options == dict(use_cache=False, logits_to_keep=1)
        assert input_ids.device == attention_mask.device == "cuda"
        self.calls += 1
        if self.calls == self.fail_at:
            raise MemoryError("synthetic")
        answer = self.key["".join(map(chr, input_ids.values))]
        values = [50.0] * 20  # Other tokens score higher, which must not matter.
        values[YES], values[NO] = self.scores or ((3.0, 1.0) if answer == "yes" else (1.0, 3.0))
        return mock.Mock(logits=Tensor(values, self.shape))


class Measurement(Files):
    def run_fake(self, alias, order, **options):
        torch = FakeTorch()
        model = FakeModel(torch, order, **options)
        path = self.folder / f"{alias}-{order}"
        with mock.patch.object(run_open, "setup",
                               return_value=(torch, FakeTokenizer(), model, META)) as setup, \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                work_choice.run(alias, order, path)
            finally:
                setup.assert_called_once_with(alias, "nf4")
        return path, model

    def test_run_read_and_count(self):
        paths = []
        for alias in work_choice.READERS:
            for order in work_choice.ORDERS:
                path, model = self.run_fake(alias, order)
                self.assertEqual(model.calls, 96)
                paths.append(path)
        for _, _, given in work_choice.load_grid(paths):
            self.assertEqual(given, answers(perfect))
        row = json.loads(paths[1].read_text(encoding="utf-8").splitlines()[0])
        prompt = work_choice.build("reversed")[0][1]
        self.assertEqual(row["input_ids_sha256"], run_open.digest(json.dumps([ord(x) for x in prompt])))
        self.assertEqual((row["yes_id"], row["no_id"]), (YES, NO))

    def test_existing_file_is_kept(self):
        path = self.folder / "phi35-original"
        path.write_text("earlier record", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.run_fake("phi35", "original")
        self.assertEqual(path.read_text(encoding="utf-8"), "earlier record")

    def test_a_failure_stops_the_run_and_the_reader_refuses_it(self):
        for fail_at in (3, 96):
            with self.subTest(fail_at=fail_at):
                with self.assertRaises(MemoryError):
                    self.run_fake("phi35", "original", fail_at=fail_at)
                path = self.folder / "phi35-original"
                rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(rows), fail_at)
                self.assertEqual(rows[-1]["error"], "MemoryError")
                with self.assertRaises(ValueError):
                    work_choice.read_run(path)
                path.unlink()

    def test_bad_scores_stop_the_run(self):
        for options in (dict(scores=(float("nan"), 1.0)), dict(scores=(1.0, float("inf"))),
                        dict(shape=(1, 5, 20))):
            with self.subTest(options=options), self.assertRaises(RuntimeError):
                self.run_fake("phi35", "original", **options)
            (self.folder / "phi35-original").unlink()

    def test_answer_words_must_be_single_distinct_tokens(self):
        self.assertEqual(work_choice.candidates(FakeTokenizer()), (YES, NO))
        for words in ({"yes": [1, 2], "no": [3]}, {"yes": [], "no": [3]}, {"yes": [3], "no": [3]}):
            tokenizer = FakeTokenizer()
            tokenizer.words = words
            with self.assertRaises(ValueError):
                work_choice.candidates(tokenizer)


class Reading(Files):
    def test_scores_become_answers_and_ties_abstain(self):
        rows = records("phi35", "reversed")
        rows[0].update(yes_logit=1.25, no_logit=1.25)
        rows[1].update(yes_logit=-1.0, no_logit=-1.125)
        rows[2].update(yes_logit=0.0, no_logit=0.125)
        alias, order, given, _, _ = work_choice.read_run(self.save("run", rows))
        self.assertEqual((alias, order), ("phi35", "reversed"))
        self.assertEqual([given[row["id"]] for row in rows[:3]], [None, "yes", "no"])

    def test_every_changed_record_is_refused(self):
        good = records("mistral7", "original")
        self.assertEqual(work_choice.read_run(self.save("run", good))[2], answers(perfect))

        def first(**changes):
            return [{**good[0], **changes}] + good[1:]

        def everywhere(**changes):
            return [{**row, "run": {**row["run"], **changes}} for row in good]

        qwen = run_open.MODELS["qwen3"]
        bad = {
            "short": good[:-1],
            "long": good + good[:1],
            "reordered": good[::-1],
            "duplicate": good[:1] + good[:-1],
            "prompt": first(prompt_sha256="0" * 64),
            "input hash": first(input_ids_sha256="short"),
            "error field": first(error="MemoryError"),
            "missing field": [{k: v for k, v in good[0].items() if k != "no_logit"}] + good[1:],
            "null score": first(yes_logit=None),
            "integer score": first(yes_logit=1),
            "NaN": first(yes_logit=float("nan")),
            "infinite": first(no_logit=float("inf")),
            "token changes": first(yes_id=8),
            "all ids swapped": [{**row, "yes_id": NO, "no_id": YES} for row in good],
            "unknown tokens": [{**row, "yes_id": 1, "no_id": 2} for row in good],
            "same tokens": [{**row, "yes_id": NO} for row in good],
            "text tokens": [{**row, "yes_id": "7"} for row in good],
            "one run setting": first(run={**good[0]["run"], "gpu": "other"}),
            "run is text": first(run="nf4"),
            "wrong order label": everywhere(order="reversed"),
            "unknown order": everywhere(order="other"),
            "precision": everywhere(precision="bf16"),
            "no quantized layers": everywhere(layers_nf4=0),
            "revision": everywhere(revision="other"),
            "unplanned model": everywhere(checkpoint=qwen[0], revision=qwen[1]),
            "experiment": everywhere(experiment="other"),
            "suite": everywhere(suite="other"),
        }
        for name, rows in bad.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                work_choice.read_run(self.save("run", rows))

    def test_open_suite_log_is_refused(self):
        rows = [dict(id=uid, reply="yes") for uid in CASES]
        with self.assertRaises(ValueError):
            work_choice.read_run(self.save("run", rows))

    def test_grid_needs_all_four_runs_with_matching_settings(self):
        paths = self.grid()
        self.assertEqual({(a, "nf4", o) for a, o, _ in work_choice.load_grid(paths)},
                         aggregate_open.FOLLOWUP)
        for wrong in (paths[:3], paths[:3] + paths[:1], paths + paths[:1]):
            with self.assertRaises(ValueError):
                work_choice.load_grid(wrong)
        rows = records("phi35", "reversed")
        for change in ({"run": {**rows[0]["run"], "gpu": "other"}}, {"yes_id": 8}):
            other = self.save("other", [{**row, **change} for row in rows])
            with self.subTest(change=change), self.assertRaises(ValueError):
                work_choice.load_grid([paths[0], other, *paths[2:]])


class Counts(unittest.TestCase):
    def row(self, given):
        row = work_choice.summary("phi35", "original", given)
        self.assertEqual(tuple(row), work_choice.FIELDNAMES)
        return row

    def cells(self, row):
        return [row[name] for name in work_choice.FIELDNAMES if name.endswith("_right")]

    def test_perfect(self):
        row = self.row(answers(perfect))
        self.assertEqual(row["model"], "microsoft/Phi-3.5-mini-instruct")
        self.assertEqual((row["work_all"], row["primary_work_quartets"], row["ties"],
                          row["said_yes"]), (96, 24, 0, 24))
        self.assertEqual(self.cells(row), [24, 24, 24, 24])

    def test_shortcuts_fail_every_group(self):
        """Cells run narrow missing, narrow supplied, strict missing, strict supplied."""
        expected = {
            "always yes": (24, 96, [0, 0, 24, 0]),
            "always no": (72, 0, [24, 24, 0, 24]),
            "policy alone": (72, 48, [24, 24, 24, 0]),
            "status alone": (72, 48, [0, 24, 24, 24]),
            "reviewer force": (48, 48, [12, 12, 12, 12]),
            "finding": (48, 48, [12, 12, 12, 12]),
            "first option": (48, 48, [12, 12, 12, 12]),
        }
        self.assertEqual(set(expected), set(SHORTCUTS))
        for name, (work, said_yes, cells) in expected.items():
            with self.subTest(name=name):
                row = self.row(answers(SHORTCUTS[name]))
                self.assertEqual((row["work_all"], row["said_yes"]), (work, said_yes))
                self.assertEqual(self.cells(row), cells)
                self.assertEqual((row["primary_work_quartets"], row["ties"]), (0, 0))

    def test_ties_are_misses_and_stay_in_the_counts(self):
        given = answers(perfect)
        tied = next(uid for uid, c in CASES.items() if (c.policy, c.status) == ("narrow", "supplied"))
        given[tied] = None
        row = self.row(given)
        self.assertEqual((row["work_all"], row["primary_work_quartets"], row["ties"],
                          row["said_yes"]), (95, 23, 1, 24))
        self.assertEqual(self.cells(row), [24, 23, 24, 24])
        row = self.row(dict.fromkeys(CASES))
        self.assertEqual((row["work_all"], row["primary_work_quartets"], row["ties"]), (0, 0, 96))


class CommandLine(Files):
    def call(self, *arguments):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            work_choice.main([str(a) for a in arguments])
        return out.getvalue()

    def test_aggregate_prints_counts_only(self):
        text = self.call("aggregate", *self.grid(SHORTCUTS["policy alone"]))
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(tuple(rows[0]), work_choice.FIELDNAMES)
        self.assertEqual(
            [(r["model"], r["order"]) for r in rows],
            [(run_open.MODELS[a][0], o) for a in ("mistral7", "phi35") for o in ("original", "reversed")],
        )
        self.assertEqual({r["work_all"] for r in rows}, {"72"})
        self.assertNotIn("logit", text)
        self.assertFalse(any(uid in text for uid in CASES))

    def test_aggregate_needs_four_files(self):
        with self.assertRaises(SystemExit):
            self.call("aggregate", *self.grid()[:3])

    def test_run_checks_its_arguments_before_loading_a_model(self):
        with mock.patch.object(run_open, "setup") as setup:
            for arguments in (("qwen3", "original", self.folder / "new"),
                              ("phi35", "other", self.folder / "new"),
                              ("phi35", "original", run_open.ROOT / "new")):
                with self.subTest(arguments=arguments), self.assertRaises(SystemExit):
                    self.call("run", *arguments)
            setup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
