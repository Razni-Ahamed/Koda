"""Repository tools exposed to the model. Test execution is provided by the caller."""

import json
from pathlib import PurePosixPath
import re


def tool(name, description, /, **fields):
    properties = {
        key: {"description": detail, "type": "integer" if key == "start_line" else "string"}
        for key, detail in fields.items()
    }
    return {
        "type": "function", "function": {"name": name, "description": description, "parameters": {
            "type": "object", "properties": properties, "required": list(fields),
            "additionalProperties": False,
        }},
    }


TOOLS = [
    tool("list_dir", "List direct entries in a repository directory.",
         path="Relative directory path, or . for the repository root"),
    tool("search_text", "Find a literal string in repository text files, ignoring case.",
         path="Relative directory or file, or . for the whole repository", query="Literal text"),
    tool("read_file", "Read up to 64 lines and return a cursor for the next page.",
         path="Relative file path", start_line="First line to read, numbered from 1"),
    tool("edit_file", "Replace one unique exact occurrence in a source file you have read.",
         path="Relative source file path", old="Exact existing text", new="Replacement text"),
    tool("run_tests", "Run repository tests and return the exit code and bounded output.",
         selector="Use tests for the suite, or a relative tests/ path with optional pytest node ID"),
]
# Opt-in: lets the model write its own checks. Never graded and never copied into the candidate patch.
WRITE_TEST = tool("write_test", "Create or replace your own pytest file test_koda_check_<name>.py in the test "
                  "directory, then run it with run_tests.",
                  name="Lowercase letters, digits or underscores, at most 40 characters",
                  content="Complete Python source of the test file")
SCHEMAS = {
    spec["function"]["name"]: spec["function"]["parameters"]["properties"] for spec in TOOLS + [WRITE_TEST]
}
TEXT_BYTES = 256 * 1024
CHECK_BYTES = 32 * 1024


class Workspace:
    def __init__(self, root, test_runner, editable_prefix="src", test_prefix="tests", allow_test_writes=False):
        self.root = root.resolve()
        self.test_runner = test_runner
        self.editable = self.root / editable_prefix
        self.tests = self.root / test_prefix
        self.allow_test_writes = allow_test_writes
        self.read = set()
        self.edits = {}
        self.checks = []
        self.verified = False

    def path(self, name):
        relative = PurePosixPath(name)
        if (
            not name or relative.is_absolute() or "\\" in name or ":" in name or "\x00" in name
            or any(part in {"..", ".git"} for part in relative.parts)
        ):
            raise ValueError("Use a relative path inside the repository.")
        path = self.root.joinpath(*relative.parts).resolve(strict=True)
        if not path.is_relative_to(self.root):
            raise ValueError("Path leaves the repository.")
        return path

    def text(self, path):
        if not path.is_file() or path.stat().st_size > TEXT_BYTES:
            raise ValueError("Expected a text file below 256 KiB.")
        contents = path.read_text(encoding="utf-8")
        if "\0" in contents:
            raise ValueError("Expected a UTF-8 text file.")
        return contents

    def relative(self, path):
        return path.relative_to(self.root).as_posix()

    def list_dir(self, path):
        folder = self.path(path)
        entries = [item.name + ("/" if item.is_dir() else "") for item in sorted(folder.iterdir())
                   if not item.is_symlink() and item.name != ".git"]
        return {"path": self.relative(folder), "entries": entries[:64], "truncated": len(entries) > 64}

    def search_text(self, path, query):
        scope = self.path(path)
        if not 1 <= len(query) <= 160 or "\n" in query:
            raise ValueError("Use 1–160 characters of literal text on a single line.")
        needle = query.casefold()
        matches = []
        candidates = sorted(scope.rglob("*")) if scope.is_dir() else [scope]
        for candidate in candidates:
            if not candidate.is_file() or candidate.is_symlink():
                continue
            if not candidate.resolve().is_relative_to(self.root) or ".git" in candidate.parts:
                continue
            try:
                contents = self.text(candidate)
            except (OSError, ValueError):
                continue
            for number, line in enumerate(contents.splitlines(), 1):
                if needle in line.casefold():
                    if len(matches) == 18:
                        return {"matches": matches, "truncated": True}
                    matches.append({"path": self.relative(candidate), "line": number, "text": line[:180]})
        return {"matches": matches, "truncated": False}

    def read_file(self, path, start_line):
        file = self.path(path)
        contents = self.text(file)
        lines = contents.splitlines(keepends=True)
        if not 1 <= start_line <= max(1, len(lines)):
            raise ValueError(f"Start line must be between 1 and {max(1, len(lines))}.")
        window = []
        chars = 0
        for line in lines[start_line - 1:start_line + 63]:
            if chars + len(line) > 3600:
                if not window:
                    raise ValueError("This line exceeds the read limit.")
                break
            window.append(line)
            chars += len(line)
        self.read.add(file)
        next_line = start_line + len(window)
        return {"path": self.relative(file), "start_line": start_line, "text": "".join(window),
                "next_line": next_line if next_line <= len(lines) else None}

    def edit_file(self, path, old, new):
        file = self.path(path)
        if not file.is_relative_to(self.editable) or file.is_relative_to(self.tests) or file.suffix != ".py":
            raise ValueError("Only Python source files outside the test directory can be edited.")
        if file not in self.read:
            raise ValueError("Read the current file before editing it.")
        contents = self.text(file)
        if not old or contents.count(old) != 1 or old == new:
            raise ValueError("Supply one unique exact span and different replacement text.")
        updated = contents.replace(old, new, 1)
        if "\0" in updated or len(updated.encode("utf-8")) > TEXT_BYTES:
            raise ValueError("Replacement exceeds the file limits.")
        file.write_text(updated, encoding="utf-8", newline="\n")
        self.edits[self.relative(file)] = updated
        self.verified = False
        self.read.discard(file)
        return {"edited": self.relative(file)}

    def write_test(self, name, content):
        if not self.allow_test_writes:
            raise ValueError("Unknown tool or invalid argument schema.")
        if not re.fullmatch(r"[a-z0-9_]{1,40}", name):
            raise ValueError("Use 1–40 lowercase letters, digits or underscores for the name.")
        if not content.strip() or "\0" in content or len(content.encode("utf-8")) > CHECK_BYTES:
            raise ValueError("Supply non-empty UTF-8 test source below 32 KiB.")
        file = self.tests / f"test_koda_check_{name}.py"
        file.write_text(content, encoding="utf-8", newline="\n")
        if self.relative(file) not in self.checks:
            self.checks.append(self.relative(file))
        return {"written": self.relative(file)}

    def run_tests(self, selector):
        path, _, node = selector.partition("::")
        selected = self.path(path)
        if not selected.is_relative_to(self.tests) or (node and not selected.is_file()):
            raise ValueError(f"Select a pytest path under {self.relative(self.tests)}/.")
        safe_selector = self.relative(selected) + (f"::{node}" if node else "")
        result = self.test_runner(self.root, [safe_selector])
        self.verified = result["exit_code"] == 0
        return result

    def dispatch(self, name, args):
        try:
            if isinstance(args, str):
                args = json.loads(args)
            schema = SCHEMAS.get(name)
            if schema is None or not isinstance(args, dict) or args.keys() != schema.keys():
                raise ValueError("Unknown tool or invalid argument schema.")
            for key, spec in schema.items():
                expected = int if spec["type"] == "integer" else str
                if type(args[key]) is not expected:
                    raise ValueError(f"Invalid type for {key}.")
            return getattr(self, name)(**args)
        except (OSError, ValueError) as exc:
            message = str(exc).replace(str(self.root), "<repo>")
            return {"error": message[:240]}
