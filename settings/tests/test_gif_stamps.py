"""The stale-GIF check, settings/gifs/stamps.py, on a copy of the GIF sources
with one thing changed by hand per test."""

import importlib.util
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location("stamps", REPO / "settings/gifs/stamps.py")
stamps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stamps)


@pytest.fixture
def tree(tmp_path):
    for d in ("src/core", "tests/core", "settings/gifs/shots", "settings/gifs/out"):
        shutil.copytree(REPO / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("model.py", "timeline.py", "render.py", "stamps.json"):
        shutil.copy(REPO / "settings/gifs" / f, tmp_path / "settings/gifs" / f)
    for gif in ("threecol.gif", "threecol-settings.gif"):
        (tmp_path / "docs").mkdir(exist_ok=True)
        (tmp_path / "docs" / gif).write_bytes(b"GIF89a")
    return tmp_path


def append(path, text):
    with open(path, "a") as f:
        f.write(text)


def test_passes_on_the_tree_as_it_is(tree):
    assert stamps.problems(tree) == []
    assert stamps.stale(tree) == []


def test_a_changed_shot_makes_only_its_gif_stale(tree):
    append(tree / "settings/gifs/shots/widths.py", "# changed\n")

    assert stamps.problems(tree) == ["widths: stale, its shot or the engine changed since it was built; "
                                     "run settings/gifs/build.sh"]
    assert stamps.stale(tree) == ["widths"]


def test_a_changed_engine_makes_every_gif_stale(tree):
    append(tree / "settings/gifs/render.py", "# changed\n")

    shots = sorted(p.stem for p in (tree / "settings/gifs/shots").glob("*.py"))
    assert "readme_tour" in shots and "widths" in shots
    assert stamps.stale(tree) == shots


def test_a_new_shot_is_stale_until_built(tree):
    (tree / "settings/gifs/shots/new_shot.py").write_text("# a new shot\n")

    assert stamps.stale(tree) == ["new_shot"]
    assert "new_shot: stale, its shot or the engine changed since it was built; run settings/gifs/build.sh" \
        in stamps.problems(tree)


def test_a_missing_gif_is_stale(tree):
    (tree / "settings/gifs/out/widths.gif").unlink()

    assert stamps.stale(tree) == ["widths"]


def test_a_stamped_gif_is_fresh_again(tree):
    append(tree / "settings/gifs/shots/widths.py", "# changed\n")
    stamps.stamp(tree, "widths")

    assert stamps.problems(tree) == []


def test_a_change_in_the_core_fails_until_the_model_is_checked(tree):
    append(tree / "src/core/Workspace.cpp", "// changed\n")

    assert stamps.problems(tree) == [
        "src/core or tests/core changed since the GIF model was checked against them. Update "
        "settings/gifs/model.py and test_model.py if behaviour changed, then run settings/gifs/build.sh --model-checked"]
    assert stamps.stale(tree) == []  # the GIFs come from the model, which hasn't changed

    stamps.stamp_model(tree)
    assert stamps.problems(tree) == []


def test_a_new_core_test_file_counts_as_a_change(tree):
    (tree / "tests/core/NewTest.cpp").write_text("// new\n")

    assert len(stamps.problems(tree)) == 1


def test_an_app_gif_over_the_size_limit(tree):
    (tree / "settings/gifs/out/widths.gif").write_bytes(b"G" * 705_001)

    assert stamps.problems(tree) == ["widths: settings/gifs/out/widths.gif is 706 KB, over the 705 KB limit"]


def test_an_app_gif_at_the_size_limit_passes(tree):
    (tree / "settings/gifs/out/widths.gif").write_bytes(b"G" * 705_000)

    assert stamps.problems(tree) == []


def test_the_readme_gifs_have_no_size_limit(tree):
    (tree / "docs/threecol.gif").write_bytes(b"G" * 800_000)

    assert stamps.problems(tree) == []


def test_where_each_shot_goes():
    assert stamps.target("readme_tour") == (1600, "docs/threecol.gif")
    assert stamps.target("readme_settings") == (1600, "docs/threecol-settings.gif")
    assert stamps.target("widths") == (800, "settings/gifs/out/widths.gif")
