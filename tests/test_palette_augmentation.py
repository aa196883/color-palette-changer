import pytest

from src.palette_generation import augment_palette


@pytest.mark.parametrize("factor", [1, 3])
def test_zero_steps_preserve_source_order_and_duplicates(factor):
    colors, steps = augment_palette(["336699", "#AABBCC"], factor, 0, 0, 0)
    assert colors == ["#336699"] * factor + ["#aabbcc"] * factor
    assert steps == (0, 0, 0)


def test_missing_steps_are_shared_and_scaled_while_explicit_zero_is_preserved(monkeypatch):
    draws = []

    def uniform(low, high):
        draws.append((low, high))
        return high

    monkeypatch.setattr("src.palette_generation.random.uniform", uniform)
    colors, steps = augment_palette(["#336699", "#7799aa"], 3, lightness_step=0)
    assert draws == [(-0.075, 0.075)] * 2
    assert steps == (0, 0.075, 0.075)
    assert len(colors) == 6
    assert colors[1] == "#336699" and colors[4] == "#7799aa"
    assert colors == augment_palette(["#336699", "#7799aa"], 3, *steps)[0]


@pytest.mark.parametrize("colors,factor", [([], 2), (["#336699"], 0)])
def test_invalid_augmentation_is_rejected(colors, factor):
    with pytest.raises(ValueError):
        augment_palette(colors, factor)
