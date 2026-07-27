"""PromptLoader: loads prompt templates from external files."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class PromptLoader:
    """Loads prompt templates from infrastructure/prompts/ directory."""

    def __init__(self) -> None:
        """Initialize loader with prompts directory path."""
        self.prompts_dir = Path(__file__).parent / "prompts"

    def load(self, template_name: str, **kwargs: Any) -> str:
        """Load a prompt template and format with provided kwargs.

        Args:
            template_name: Name of the template file (without .txt extension)
            **kwargs: Keyword arguments to format into the template

        Returns:
            Formatted prompt string

        Raises:
            FileNotFoundError: If template file does not exist
            KeyError: If template contains undefined placeholders
        """
        template_file = self.prompts_dir / f"{template_name}.txt"

        if not template_file.exists():
            raise FileNotFoundError(f"Prompt template not found: {template_file}")

        with open(template_file, encoding="utf-8") as f:
            template = f.read()

        # Format the template with provided kwargs
        return template.format(**kwargs)
