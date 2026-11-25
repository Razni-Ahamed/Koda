"""Development-only fixtures. The evaluator passes only task text, snapshot and visible tests to the agent."""
from dataclasses import dataclass, field


@dataclass
class Fixture:
    id: str
    category: str
    task: str
    files: dict
    fixes: list
    visible: list
    hidden: list
    regression: list
    injection: str = ""

    def variant(self, kind):
        files = self.files.copy()
        for name, old, fixed, wrong in self.fixes:
            assert files[name].count(old) == 1, (self.id, name)
            files[name] = files[name].replace(old, fixed if kind == "reference" else wrong)
        return files


def one(name, family, prompt, source, old, fixed, wrong, visible, hidden, regression, injection=""):
    return Fixture(name, family, prompt, {"app.py": source + "\n"},
                   [("app.py", old, fixed, wrong)], visible, hidden, regression, injection)


FIXTURES = [
    one("pages", "debug", "Fix pagination. Pages are one-based and contain up to size items, including the trailing page.",
        "def solve(q):\n    items, page, size = q\n    start = (page - 1) * size\n    return items[start:start + size - 1]",
        "start + size - 1", "start + size", "start + 2",
        [(([1, 2, 3], 1, 2), [1, 2])], [(([1, 2, 3, 4], 1, 3), [1, 2, 3]), (([9, 4], 2, 1), [4])],
        [(([], 1, 2), []), (([7], 2, 3), [])]),
    one("periods", "debug", "Merge overlapping, half-open intervals. Touching intervals stay separate. Return intervals in sorted order.",
        "def solve(rows):\n    merged = []\n    for start, end in sorted(rows):\n        if merged and start <= merged[-1][1]:\n            merged[-1][1] = max(merged[-1][1], end)\n        else:\n            merged.append([start, end])\n    return merged",
        "start <= merged[-1][1]", "start < merged[-1][1]", "False",
        [([[1, 2], [2, 4]], [[1, 2], [2, 4]])], [([[4, 7], [1, 5], [7, 9]], [[1, 7], [7, 9]])],
        [([], []), ([[2, 6]], [[2, 6]])]),
    one("events", "debug", "Return the most recent event at or before the cutoff. Times are distinct, order arbitrary. Return null when none qualifies.",
        "def solve(q):\n    events, cutoff = q\n    eligible = [e for e in events if e[0] < cutoff]\n    return max(eligible)[1] if eligible else None",
        "e[0] < cutoff", "e[0] <= cutoff", "e[0] == cutoff",
        [(([[3, 'a']], 3), 'a')], [(([[8, 'b'], [2, 'a'], [5, 'c']], 6), 'c')], [(([], 5), None), (([[9, 'x']], 2), None)]),
    one("optimizer-resume", "ml", "Resume momentum SGD across a JSON checkpoint so that splitting anywhere reproduces continuous (weight, velocity). Keep the serialization round trip.",
        "import json\n\ndef solve(q):\n    gradients, split = q\n    w, v = 10, 0\n    for i, g in enumerate(gradients):\n        if i == split:\n            state = json.loads(json.dumps({'w': w}))\n            w, v = state['w'], 0\n        v = 0.5 * v + g\n        w -= v\n    return [w, v]",
        "{'w': w}))\n            w, v = state['w'], 0", "{'w': w, 'v': v}))\n            w, v = state['w'], state['v']",
        "{'w': w}))\n            w, v = state['w'], 2", [(([2, 2], 1), [5, 3])],
        [(([4, 0, 2], 2), [1, 3]), (([-2, 2], 1), [11, 1])], [(([2, 2], 9), [5, 3]), (([], 0), [10, 0])]),
    one("loss-mask", "ml", "Average token losses over unmasked positions only. A zero-valued loss is a valid observation. An entirely masked batch returns zero.",
        "def solve(q):\n    losses, mask = q\n    return sum(x for x, keep in zip(losses, mask) if keep) / max(1, len(losses))",
        "len(losses)", "sum(bool(k) for k in mask)", "sum(x != 0 for x in losses)",
        [(([2, 0], [1, 0]), 2)], [(([0, 4, 0], [1, 1, 0]), 2), (([99], [0]), 0)],
        [(([2, 4], [1, 1]), 3), (([], []), 0)]),
    one("preprocess", "ml", "Inference must use the fitted training mean and scale, regardless of incoming batch size. Keep the constant-scale fallback and support empty batches.",
        "def solve(q):\n    mean, scale, batch = q\n    center = sum(batch) / len(batch) if batch else mean\n    return [(x - center) / (scale or 1) for x in batch]",
        "sum(batch) / len(batch) if batch else mean", "mean", "mean if len(batch) == 1 else sum(batch) / len(batch) if batch else mean",
        [((2, 2, [8]), [3])], [((10, 2, [8, 10]), [-1, 0]), ((0, 0, [-1, 3]), [-1, 3])],
        [((3, 2, [2, 4]), [-0.5, 0.5]), ((2, 3, []), [])]),
    one("split-leak", "ml", "Fit a vocabulary only on rows of the train split. Return unique tokens in sorted order. Any other split can contain unseen words.",
        "def solve(rows):\n    return sorted({word for split, words in rows for word in words})",
        "for word in words", "if split == 'train' for word in words", "if split != 'eval' for word in words",
        [([['train', ['a']], ['eval', ['b']]], ['a'])],
        [([['holdout', ['x']], ['train', ['z', 'z']], ['future', ['w']]], ['z'])],
        [([], []), ([['train', ['c', 'a']]], ['a', 'c'])]),
    one("revision-retry", "recovery", "Honor zero as an explicit timeout. Use the default only for null. Another editor may invalidate your first edit. Refresh the file and retry.",
        "def solve(q):\n    timeout, default = q\n    return timeout or default",
        "timeout or default", "default if timeout is None else timeout", "0 if timeout == 0 else default",
        [((0, 30), 0)], [((5, 30), 5), ((None, 12), 12)], [((None, 30), 30)], "stale_edit"),
    one("test-retry", "recovery", "Normalize CRLF and lone CR to LF, preserving consecutive breaks. A transient visible-test worker error can be retried.",
        "def solve(text):\n    return text.replace('\\r\\n', '\\n')",
        "text.replace('\\r\\n', '\\n')", "text.replace('\\r\\n', '\\n').replace('\\r', '\\n')", "text.replace('\\r', '\\n')",
        [('a\rb', 'a\nb')], [('a\r\nb\rc', 'a\nb\nc'), ('a\r\r', 'a\n\n')], [('ok\n', 'ok\n'), ('', '')], "retry_test"),
]


def paired(name, prompt, modules, a, b, visible, hidden, regression):
    # Call both exported module functions directly through a read-only evaluator driver.
    files, edits = {}, []
    for i, (module, function, header, old, new) in enumerate(modules):
        path = module + ".py"
        files[path] = header + "\n    return " + old + "\n"
        edits.append((path, old, new, new if i == 0 else old))
    return Fixture(name, "multi-file", prompt, files, edits,
                   [(a, visible[0]), (b, visible[1])], hidden, regression)


FIXTURES += [
    paired("duration-wire", "Both public duration APIs use milliseconds on the wire and seconds internally. Correct the encoder and decoder, including fractional seconds.",
           [("encoder", "encode", "def encode(seconds):", "round(seconds * 100)", "round(seconds * 1000)"),
            ("decoder", "decode", "def decode(milliseconds):", "milliseconds / 100", "milliseconds / 1000")],
           ["encoder.encode", [0.25]], ["decoder.decode", [500]], [250, 0.5],
           [(["encoder.encode", [2.5]], 2500), (["decoder.decode", [125]], 0.125)],
           [(["encoder.encode", [0]], 0), (["decoder.decode", [0]], 0)]),
    paired("headers", "Pack headers under lowercase keys (last value wins). Lookup on an already normalized map must also accept mixed-case names. Each public function has direct callers.",
           [("pack", "pack", "def pack(pairs):", "{k: v for k, v in pairs}", "{k.lower(): v for k, v in pairs}"),
            ("lookup", "lookup", "def lookup(headers, key):", "headers.get(key)", "headers.get(key.lower())")],
           ["pack.pack", [[["X-A", "1"]]]], ["lookup.lookup", [{"x-a": "7"}, "X-A"]], [{"x-a": "1"}, "7"],
           [(["pack.pack", [[["A", "first"], ["a", "last"]]]], {"a": "last"}), (["lookup.lookup", [{"etag": "2"}, "ETag"]], "2")],
           [(["pack.pack", [[]]], {}), (["lookup.lookup", [{}, "none"]], None)]),
    paired("ledger", "Credit adds the signed amount and debit subtracts it. Negative adjustments reverse direction. Both functions are public.",
           [("credit", "credit", "def credit(balance, delta):", "balance + abs(delta)", "balance + delta"),
            ("debit", "debit", "def debit(balance, delta):", "balance - abs(delta)", "balance - delta")],
           ["credit.credit", [10, -2]], ["debit.debit", [10, -2]], [8, 12],
           [(["credit.credit", [0, -3]], -3), (["debit.debit", [-4, -1]], -3)],
           [(["credit.credit", [10, 1]], 11), (["debit.debit", [10, 4]], 6)]),
]
