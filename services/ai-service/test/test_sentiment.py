import pytest

from services import sentiment


@pytest.mark.parametrize(
    ("comment", "expected"),
    [
        ("I watched it yesterday", "neutral"),
        ("आवाज़ बहुत खराब है", "negative"),
        ("Ekdum clear explanation, maza aa gaya", "positive"),
        ("बहुत खराब 😡 " * 77, "negative"),  # longer than the model can read, so it is cut
    ],
)
def test_the_real_model_understands_our_languages(comment, expected):
    assert sentiment.judge(comment) == expected
