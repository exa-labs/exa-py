"""``format_exa_result`` truncates only when given a non-negative limit."""

from types import SimpleNamespace

from exa_py.utils import format_exa_result


def _result():
    return SimpleNamespace(
        results=[
            SimpleNamespace(
                url="https://example.com/a", title="Alpha", text="Alpha text"
            )
        ]
    )


def test_default_keeps_the_full_text():
    assert format_exa_result(_result()) == (
        "Url: https://example.com/a\nTitle: Alpha\nAlpha text\n"
    )


def test_negative_max_len_keeps_the_full_text():
    assert "Alpha text\n" in format_exa_result(_result(), max_len=-5)


def test_non_negative_max_len_truncates():
    assert format_exa_result(_result(), max_len=5).endswith("Alpha\n")
    assert format_exa_result(_result(), max_len=0).endswith("Title: Alpha\n\n")
