"""The plugin-only branch: what the Claude plugin directory reads."""

import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

from agent_estimate.version import __version__

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "build_plugin_branch", ROOT / "scripts" / "build_plugin_branch.py"
)
builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder)


@pytest.fixture
def plugin(tmp_path: Path) -> Path:
    out = tmp_path / "plugin"
    builder.build(out)
    return out


def test_holds_only_the_plugin(plugin: Path) -> None:
    files = {p.relative_to(plugin).as_posix() for p in plugin.rglob("*") if p.is_file()}
    assert files == {
        ".claude-plugin/plugin.json",
        "LICENSE",
        "README.md",
        "skills/estimate/SKILL.md",
    }


def test_carries_the_library_version(plugin: Path) -> None:
    manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["version"] == __version__


def test_skill_front_matter_is_strict_yaml(plugin: Path) -> None:
    front_matter = (plugin / "skills/estimate/SKILL.md").read_text().split("\n---", 1)[0][3:]
    assert set(yaml.safe_load(front_matter)) == {"name", "description"}


def test_links_work_outside_the_library_tree(plugin: Path) -> None:
    for path in plugin.rglob("*.md"):
        targets = re.findall(r"\]\(([^)]+)\)", path.read_text())
        assert targets, path
        assert all(target.startswith("https://") for target in targets), path


def test_text_names_no_environment_variable_or_script_download(plugin: Path) -> None:
    for path in plugin.rglob("*"):
        if path.is_file():
            text = path.read_text()
            assert not text.startswith("#!"), path
            assert not re.search(r"\$\{?[A-Z][A-Z0-9_]{2,}|gh auth token|curl |wget ", text), path


def test_refuses_a_folder_with_files_in_it(tmp_path: Path) -> None:
    (tmp_path / "keep.txt").write_text("mine")
    with pytest.raises(ValueError, match="not empty"):
        builder.build(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["keep.txt"]
