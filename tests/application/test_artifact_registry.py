from mentor.application.repository.artifact_registry import instantiate_from_payload
from mentor.domain.recommendation.models import Finding


def test_instantiate_from_dict() -> None:
    f = Finding(description="desc", file_path="a.py")
    payload = f.model_dump()
    inst = instantiate_from_payload("Finding", payload)
    assert inst is not None
    assert isinstance(inst, Finding)
    assert inst.description == "desc"
    assert inst.file_path == "a.py"


def test_instantiate_from_json() -> None:
    f = Finding(description="descjson")
    j = f.model_dump_json()
    inst = instantiate_from_payload("Finding", j)
    assert inst is not None
    assert isinstance(inst, Finding)
    assert inst.description == "descjson"
