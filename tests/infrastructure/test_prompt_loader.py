"""Test PromptLoader."""

import pytest
from mentor.infrastructure.prompt_loader import PromptLoader


class TestPromptLoader:
    """Test PromptLoader functionality."""

    def test_load_architecture_reviewer_prompt(self) -> None:
        """PromptLoader can load and format architecture_reviewer template."""
        loader = PromptLoader()
        prompt = loader.load("architecture_reviewer", context="{'test': 'data'}")
        assert "You are an expert software architect" in prompt
        assert "{'test': 'data'}" in prompt

    def test_load_code_reviewer_prompt(self) -> None:
        """PromptLoader can load and format code_reviewer template."""
        loader = PromptLoader()
        prompt = loader.load("code_reviewer", context="{'test': 'data'}")
        assert "You are an expert code reviewer" in prompt
        assert "{'test': 'data'}" in prompt

    def test_load_concept_teacher_prompt(self) -> None:
        """PromptLoader can load and format concept_teacher template."""
        loader = PromptLoader()
        prompt = loader.load(
            "concept_teacher",
            topic="polymorphism",
            context="{'test': 'data'}",
        )
        assert "You are a senior engineer teaching polymorphism" in prompt
        assert "{'test': 'data'}" in prompt

    def test_load_refactoring_planner_prompt(self) -> None:
        """PromptLoader can load and format refactoring_planner template."""
        loader = PromptLoader()
        prompt = loader.load(
            "refactoring_planner",
            target="legacy_module.py",
            context="{'test': 'data'}",
        )
        assert "You are an expert refactoring planner" in prompt
        assert "legacy_module.py" in prompt
        assert "{'test': 'data'}" in prompt

    def test_load_missing_template_raises(self) -> None:
        """PromptLoader raises FileNotFoundError for missing templates."""
        loader = PromptLoader()
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent_template", context="data")
