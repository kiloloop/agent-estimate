"""Structural validation tests for plugin and skill layout."""

import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


class TestPluginManifest:
    """Tests for .claude-plugin/plugin.json."""

    plugin_json = ROOT / ".claude-plugin" / "plugin.json"

    def test_plugin_json_exists(self):
        assert self.plugin_json.exists(), ".claude-plugin/plugin.json must exist"

    def test_plugin_json_is_valid_json(self):
        data = json.loads(self.plugin_json.read_text())
        assert isinstance(data, dict)

    def test_plugin_json_has_required_fields(self):
        data = json.loads(self.plugin_json.read_text())
        assert "name" in data, "plugin.json must have 'name'"
        assert "description" in data, "plugin.json must have 'description'"
        assert "version" in data, "plugin.json must have 'version'"

    def test_plugin_json_name_matches(self):
        data = json.loads(self.plugin_json.read_text())
        assert data["name"] == "agent-estimate"

    def test_plugin_version_matches_package(self):
        from agent_estimate.version import __version__

        data = json.loads(self.plugin_json.read_text())
        assert data["version"] == __version__, (
            f"plugin.json version ({data['version']}) must match "
            f"version.py ({__version__})"
        )

    def test_plugin_json_relies_on_default_skill_scan(self):
        """skills/<name>/SKILL.md loads by default; a 'skills' key adds a second path."""
        data = json.loads(self.plugin_json.read_text())
        assert "skills" not in data

    def test_plugin_json_uses_documented_listing_keys(self):
        data = json.loads(self.plugin_json.read_text())
        assert data["documentationUrl"].startswith("https://")
        assert data["privacyPolicyUrl"].startswith("https://")
        assert data["supportUrl"].startswith("https://")
        assert not {"privacyPolicy", "support"} & data.keys()

    def test_plugin_json_uses_only_fields_the_directory_accepted(self):
        """The directory portal blocks other fields, even some that Claude Code documents.

        Its Validate step accepted these on 2026-12-23 and blocked "network", which
        `claude plugin validate --profile directory` lets through. Validate a new field
        in the portal before adding it here.
        """
        data = json.loads(self.plugin_json.read_text())
        accepted = {
            "name", "description", "version", "author", "repository", "homepage",
            "license", "keywords", "documentationUrl", "privacyPolicyUrl", "supportUrl",
        }
        assert not data.keys() - accepted


class TestSkillStructure:
    """Tests for the plugin skill and the separately shipped Codex skill."""

    skill_dir = ROOT / "skills" / "estimate"
    skill_yaml = skill_dir / "skill.yaml"
    intent_md = skill_dir / "shared" / "INTENT.md"
    claude_skill_md = skill_dir / "SKILL.md"
    codex_skill_md = ROOT / "integrations" / "codex" / "SKILL.md"
    old_src_skill_md = ROOT / "src" / "agent_estimate" / "skill" / "SKILL.md"
    old_agent_skill_md = ROOT / ".agent" / "skills" / "estimate" / "SKILL.md"

    def test_skill_yaml_exists(self):
        assert self.skill_yaml.exists(), "skills/estimate/skill.yaml must exist"

    def test_skill_yaml_is_valid(self):
        data = yaml.safe_load(self.skill_yaml.read_text())
        assert data["id"] == "estimate"
        assert "compatible_runtimes" in data

    def test_skill_yaml_is_not_marked_staging(self):
        data = yaml.safe_load(self.skill_yaml.read_text())
        assert data["public_status"] == "public"

    def test_shared_intent_exists(self):
        assert self.intent_md.exists(), "skills/estimate/shared/INTENT.md must exist"

    def test_claude_skill_md_exists(self):
        assert self.claude_skill_md.exists(), "skills/estimate/SKILL.md must exist"

    def test_claude_skill_md_has_yaml_frontmatter(self):
        content = self.claude_skill_md.read_text()
        assert content.startswith("---"), "Claude SKILL.md must start with YAML frontmatter"
        second_fence = content.index("---", 3)
        frontmatter = content[3:second_fence].strip()
        assert "name:" in frontmatter, "frontmatter must contain 'name:'"
        assert "description:" in frontmatter, "frontmatter must contain 'description:'"

    def test_claude_skill_frontmatter_name_is_estimate(self):
        content = self.claude_skill_md.read_text()
        second_fence = content.index("---", 3)
        frontmatter = content[3:second_fence].strip()
        for line in frontmatter.splitlines():
            if line.startswith("name:"):
                value = line.split(":", 1)[1].strip()
                assert value == "estimate", f"skill name must be 'estimate', got '{value}'"
                return
        pytest.fail("'name:' not found in frontmatter")

    def test_codex_skill_md_exists(self):
        assert self.codex_skill_md.exists(), "integrations/codex/SKILL.md must exist"

    def test_codex_skill_md_has_yaml_frontmatter(self):
        content = self.codex_skill_md.read_text()
        assert content.startswith("---"), "Codex SKILL.md must start with YAML frontmatter"
        second_fence = content.index("---", 3)
        frontmatter = content[3:second_fence].strip()
        assert "name:" in frontmatter, "frontmatter must contain 'name:'"
        assert "description:" in frontmatter, "frontmatter must contain 'description:'"

    def test_codex_skill_frontmatter_name_is_estimate(self):
        content = self.codex_skill_md.read_text()
        second_fence = content.index("---", 3)
        frontmatter = content[3:second_fence].strip()
        for line in frontmatter.splitlines():
            if line.startswith("name:"):
                value = line.split(":", 1)[1].strip()
                assert value == "estimate", f"codex skill name must be 'estimate', got '{value}'"
                return
        pytest.fail("'name:' not found in codex frontmatter")

    def test_codex_skill_includes_core_cli_commands(self):
        content = self.codex_skill_md.read_text()
        assert "agent-estimate estimate" in content
        assert "agent-estimate validate" in content
        assert "agent-estimate calibrate" in content

    def test_codex_skill_documents_json_as_supported(self):
        content = self.codex_skill_md.read_text()
        assert "--format json" in content
        assert "NOT YET IMPLEMENTED" not in content

    def test_shared_intent_documents_current_cli_surface(self):
        content = self.intent_md.read_text()
        assert "agent-estimate session" in content
        assert "--review-mode none|standard|complex|3-round" in content
        for flag in ("--type", "--spec-clarity", "--warm-context", "--agent-fit"):
            assert flag in content

    def test_both_skills_share_skill_name(self):
        claude = self.claude_skill_md.read_text()
        codex = self.codex_skill_md.read_text()
        assert "name: estimate" in claude
        assert "name: estimate" in codex

    def test_every_skills_folder_holds_exactly_one_skill_md(self):
        """The plugin directory scans skills/<name>/SKILL.md, one level deep."""
        folders = [path for path in (ROOT / "skills").iterdir() if path.is_dir()]
        expected = sorted(folder / "SKILL.md" for folder in folders)
        assert sorted((ROOT / "skills").rglob("SKILL.md")) == expected

    def test_claude_skill_can_be_invoked_by_the_model(self):
        frontmatter = yaml.safe_load(self.claude_skill_md.read_text().split("---")[1])
        assert "disable-model-invocation" not in frontmatter
        assert "Use when" in frontmatter["description"]
        assert len(frontmatter["description"]) <= 1536

    def test_skills_leave_package_installs_to_the_readme(self):
        for skill_md in (self.claude_skill_md, self.codex_skill_md):
            assert "pip install" not in skill_md.read_text()

    def test_old_src_skill_md_removed(self):
        assert not self.old_src_skill_md.exists(), (
            "src/agent_estimate/skill/SKILL.md must be removed — "
            "canonical location is skills/estimate/SKILL.md"
        )

    def test_old_agent_skill_md_removed(self):
        assert not self.old_agent_skill_md.exists(), (
            ".agent/skills/estimate/SKILL.md must be removed — "
            "canonical location is integrations/codex/SKILL.md"
        )
