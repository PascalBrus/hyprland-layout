"""Which control the inspector gives a setting, and its range.

    c = control(setting)   # c.widget: switch / slider / number / rows / side

A slider comes with a number beside it, and a Row limit's number with an
Unlimited toggle. The range keeps out-of-range values from being entered.
"""

from dataclasses import dataclass

from catalogue import Setting

# The Shape widths get a slider; every other fraction a number only.
SLIDER_GROUP = "Shape"

# A Row limit's highest whole number. min_row_height caps the Row limits at
# 1 / min_row_height anyway, so a higher one only matters with a tiny
# min_row_height.
ROW_LIMIT_MAX = 100


@dataclass(frozen=True)
class Control:
    widget: str
    low: float = 0
    high: float = 0
    step: float = 0
    digits: int = 0
    unlimited: bool = False  # a Row limit with an Unlimited toggle


def control(setting: Setting) -> Control:
    if setting.kind == "bool":
        return Control("switch")
    if setting.kind == "side":
        return Control("side")
    low, high = setting.range
    if setting.kind == "row_limit":
        unlimited = high == "unlimited"
        return Control("rows", low, ROW_LIMIT_MAX if unlimited else high, 1, 0, unlimited)
    widget = "slider" if setting.group == SLIDER_GROUP else "number"
    return Control(widget, low, high, 0.01, 2)
