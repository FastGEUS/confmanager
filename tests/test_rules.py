import pytest
from pydantic import ValidationError

from app.schemas import ApplicationCreate, FeeCreate


@pytest.mark.parametrize("amount", [0, -1, 0.001, 10_000_000_000, float("inf"), float("nan")])
def test_bad_fee(amount):
    with pytest.raises(ValidationError):
        FeeCreate(application_id=1, amount=amount)


@pytest.mark.parametrize("amount", [0.01, 9999999999.99])
def test_valid_fee(amount):
    assert FeeCreate(application_id=1, amount=amount).amount == amount


def test_submission_boundaries():
    assert ApplicationCreate(topic=" a ").topic == "a"
    assert ApplicationCreate(topic="a" * 500, abstract="x" * 3000).abstract == "x" * 3000
    for topic, abstract in [
        (" ", None),
        ("a" * 501, None),
        ("a", " "),
        ("a", "x" * 3001),
    ]:
        with pytest.raises(ValidationError):
            ApplicationCreate(topic=topic, abstract=abstract)
