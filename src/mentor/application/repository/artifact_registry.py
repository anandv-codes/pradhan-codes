from __future__ import annotations

from typing import Any, cast

from pydantic import BaseModel

# Simple runtime registry mapping artifact type name -> Pydantic model class
_REGISTRY: dict[str, type[BaseModel]] = {}


def register_artifact(cls: type[BaseModel]) -> type[BaseModel]:
    """Register a Pydantic model class as an artifact type.

    Use as a decorator on the model class or call directly.
    """
    name = cls.__name__
    _REGISTRY[name] = cls
    return cls


def get_artifact_model(type_name: str) -> type[BaseModel] | None:
    return _REGISTRY.get(type_name)


def instantiate_from_payload(type_name: str, payload: Any) -> BaseModel | None:
    """Instantiate a registered model from a payload dict or JSON string.

    Returns None if the type is not registered or validation fails.
    """
    model_cls = get_artifact_model(type_name)
    if model_cls is None:
        return None
    try:
        # payload may be a dict or a JSON string; prefer dict
        if isinstance(payload, str):
            return model_cls.model_validate_json(payload)
        return model_cls.model_validate(payload)
    except Exception:
        return None


def list_registered_types() -> list[str]:
    """Return a list of registered artifact type names."""
    return list(_REGISTRY.keys())


# Register known domain artifact models eagerly to avoid requiring callers to import them.
try:
    from mentor.domain.insight.models import EngineeringInsight
    from mentor.domain.recommendation.models import (
        Finding,
        PatchProposal,
        Recommendation,
        VerificationResult,
    )
    from mentor.domain.repository.models import RepositoryKnowledge

    for _cls in (
        Finding,
        Recommendation,
        PatchProposal,
        VerificationResult,
        RepositoryKnowledge,
        EngineeringInsight,
    ):
        register_artifact(cast(type[BaseModel], _cls))
except Exception:
    # Import-time registration best-effort: if domain modules aren't available
    # at import time (e.g., during certain tests), ignore and allow later
    # explicit registration.
    pass
