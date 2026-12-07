import pytest

from caseforflight import claims


@pytest.mark.parametrize("bad", [
    "An AI-powered tool.", "A novel framework for drones.", "A world-first study.", "This proves it.",
    "Savings are guaranteed.", "It is safe to fly.", "Approved by the authority.", "The result is robust.",
    "Such data does not exist.", "A nationwide grounding.", "The 122-day grounding happened."])
def test_forbidden_phrases(bad):
    assert claims.lint_phrases(bad)


@pytest.mark.parametrize("ok", [
    "This does not prove anything.", "It cannot be proven from this data.", "The first stage is weather.",
    "A first-mile lane.", "Stable and robust across the tested combinations.",
    "The 122-day scenario is a stress test."])
def test_allowed_phrases(ok):
    assert not claims.lint_phrases(ok)


def test_ignored_number_categories():
    text = ("Project 07, Stage C, F18 and H3, §5.4, v0.3. On 28 February 2026 and 2026-04-27 at 08:00, "
            "years 2019 to 2025 (2026). See doi:10.1002/tjo3.70035 and `x = 5`. ODbL 1.0, WCAG 2.2.")
    assert claims.unresolved_numbers(text) == []


def test_unsourced_numbers_are_caught():
    assert claims.check_markdown("Savings reach 42 percent.")
    assert claims.check_markdown("It costs AED 1,234 a year.")


def test_claim_values_are_verified():
    ref = "config:assumptions.yml#/turnaround_min|int"
    assert claims.check_markdown(f"Turnaround is 10<!--claim:{ref}--> minutes.") == []
    assert claims.check_markdown(f"Turnaround is 11<!--claim:{ref}--> minutes.")


@pytest.mark.parametrize("value,fmt,shown", [
    (1234.5, "int", "1,235"), (-746658.11, "aedk", "−AED 747k"), (0.75932, "pct1", "75.9%"),
    (1_106_658, "aedk", "AED 1.1m"), (2.5, "int", "3"), (-0.2, "aed", "AED 0"), (4.628, "d1", "4.6")])
def test_formats(value, fmt, shown):
    assert claims.format_value(value, fmt) == shown
