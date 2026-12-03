"""The README's Lua blocks parse, and its Monitor overrides example writes the
three kinds of rule in the order they win in (#132)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

README = Path(__file__).resolve().parents[2] / "README.md"
BLOCK = re.compile(r"```lua\n(.*?)```", re.S)


def part(heading: str) -> str:
    """The README's text under a heading, up to the next heading of its level or higher."""
    text = README.read_text()
    level = heading.split(" ")[0]
    start = text.index(heading + "\n")
    end = re.compile(rf"^#{{1,{len(level)}}} ", re.M).search(text, start + len(heading))
    return text[start : end.start() if end else len(text)]


def kind(workspace: str) -> str:
    if workspace.startswith("m[desc:"):
        return "monitor"
    if workspace.startswith("r[") and " m[desc:" in workspace:
        return "monitor workspace"
    return "workspace"


@pytest.mark.skipif(not shutil.which("luac"), reason="needs luac")
@pytest.mark.parametrize("n, block", list(enumerate(BLOCK.findall(README.read_text()))))
def test_each_readme_lua_block_parses(n, block):
    done = subprocess.run(["luac", "-p", "-"], input=block, capture_output=True, text=True)

    assert done.returncode == 0, done.stderr


def test_the_monitor_overrides_example_writes_each_kind_weakest_first():
    lua = "".join(BLOCK.findall(part("### Monitor overrides")))
    rules = re.findall(r'workspace\s*=\s*"([^"]*)"', lua)

    assert [kind(r) for r in rules] == ["workspace", "monitor", "monitor workspace"]
