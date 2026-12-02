"""Checks the GIF's Python model against tests/core: same settings, same
expected rects. The core tests use a 5120x1440 area; here rects are fractions
of it, so (0, 0, 1280, 720) is (0, 0, 0.25, 0.5).

Run: python3 settings/gifs/test_model.py
"""
import math

from model import WS

W, H = 5120, 1440


def px(*r):
    return (r[0] / W, r[1] / H, r[2] / W, r[3] / H)


LEFT_ZONE = px(0, 0, 1280, 1440)
MASTER_ZONE = px(1280, 0, 2560, 1440)
RIGHT_ZONE = px(3840, 0, 1280, 1440)
AREA = px(0, 0, 5120, 1440)


def near(a, b):
    assert a is not None and b is not None, (a, b)
    assert all(math.isclose(x, y, abs_tol=1e-9) for x, y in zip(a, b)), (a, b)


def filled(ws, n):
    for i in range(1, n + 1):
        ws.add(i)
    return ws


# FillOrderTest ---------------------------------------------------------------
def test_fill_first_right_fills_right_before_left():
    ws = filled(WS(left_rows=None, right_rows=1, fill_first="right"), 4)
    near(ws.rect_of(1), MASTER_ZONE)
    near(ws.rect_of(2), RIGHT_ZONE)
    near(ws.rect_of(3), px(0, 0, 1280, 720))
    near(ws.rect_of(4), px(0, 720, 1280, 720))


def test_master_takes_a_missing_left_zones_width():
    ws = filled(WS(left_rows=0), 2)
    near(ws.rect_of(1), px(0, 0, 3840, 1440))
    near(ws.rect_of(2), RIGHT_ZONE)


def test_master_takes_a_missing_right_zones_width():
    ws = filled(WS(left_rows=None, right_rows=0), 2)
    near(ws.rect_of(1), px(1280, 0, 3840, 1440))
    near(ws.rect_of(2), LEFT_ZONE)


def test_with_both_sides_missing_the_next_window_is_not_placed():
    ws = WS(left_rows=0, right_rows=0)
    assert ws.add(1)
    assert ws.add(2) is None
    near(ws.rect_of(1), AREA)
    assert ws.zone_of(2) is None


# RowLimitTest / SideZones: both sides bounded and full ------------------------
def test_a_window_with_no_room_is_not_placed():
    ws = filled(WS(left_rows=2, right_rows=2, fill_first="right"), 5)
    near(ws.rect_of(2), px(3840, 0, 1280, 720))
    near(ws.rect_of(4), px(0, 0, 1280, 720))
    assert ws.add(6) is None


# KeyboardResizeTest ----------------------------------------------------------
def test_narrowing_the_stack_stops_at_the_minimum_width():
    ws = filled(WS(), 3)
    ws.resize("R", -0.1)  # 0.25 -> 0.15
    ws.resize("R", -0.1)  # would be 0.05; stops at 0.10
    near(ws.rect_of(1), px(1280, 0, 3328, 1440))
    near(ws.rect_of(3), px(4608, 0, 512, 1440))


def test_a_resize_stops_at_a_raised_master_minimum():
    ws = filled(WS(right_width=0.3, min_master_width=0.3), 3)
    ws.resize("L", 0.3)  # stops where Master is 0.3
    near(ws.rect_of(2), px(0, 0, 2048, 1440))
    near(ws.rect_of(1), px(2048, 0, 1536, 1440))


def test_a_raised_min_width_widens_a_resized_side_to_it():
    ws = filled(WS(step=0.15), 3)
    ws.resize("R", -ws.step)  # Stack 0.25 -> 0.10
    ws.min_width = 0.15
    near(ws.rect_of(1), px(1280, 0, 3072, 1440))
    near(ws.rect_of(3), px(4352, 0, 768, 1440))


def test_a_raised_master_minimum_shrinks_resized_dividers_in_proportion_until_it_is_loosened():
    ws = filled(WS(), 3)
    ws.resize("L", 0.05)  # Left 0.25 -> 0.30
    ws.min_master = 0.6  # Left and Stack share 0.4, as 0.30 : 0.25
    left, stack = 5120 * 0.4 * 0.30 / 0.55, 5120 * 0.4 * 0.25 / 0.55
    near(ws.rect_of(2), px(0, 0, left, 1440))
    near(ws.rect_of(1), px(left, 0, 3072, 1440))
    near(ws.rect_of(3), px(5120 - stack, 0, stack, 1440))
    ws.min_master = 0.2
    near(ws.rect_of(2), px(0, 0, 1536, 1440))
    near(ws.rect_of(3), px(3840, 0, 1280, 1440))


def test_a_resize_under_a_raised_min_width_starts_from_what_is_shown():
    ws = filled(WS(step=0.15), 3)
    ws.resize("R", -ws.step)  # Stack 0.25 -> 0.10
    ws.min_width, ws.step = 0.15, 0.05  # Stack shown at 0.15
    ws.resize("L", ws.step)  # Left 0.25 -> 0.30, from what is shown
    ws.min_width = 0.10
    # The resize saved the Stack at 0.15: loosening the limit no longer brings 0.10 back.
    near(ws.rect_of(2), px(0, 0, 1536, 1440))
    near(ws.rect_of(3), px(4352, 0, 768, 1440))


# RowLimitTest: Row heights ----------------------------------------------------
def test_taller_grows_the_row_and_the_others_give_way_in_proportion():
    ws = filled(WS(left_rows=3), 4)  # 2, 3 and 4 share Left, 480 px each
    ws.resize_row(3, 0.05)
    near(ws.rect_of(2), px(0, 0, 1280, 444))
    near(ws.rect_of(3), px(0, 444, 1280, 552))
    near(ws.rect_of(4), px(0, 996, 1280, 444))


def test_shorter_stops_at_the_minimum_row_height():
    ws = filled(WS(left_rows=2), 3)
    for _ in range(20):
        ws.resize_row(2, -0.05)
    near(ws.rect_of(2), px(0, 0, 1280, 144))
    near(ws.rect_of(3), px(0, 144, 1280, 1296))


def test_a_crowded_stack_shares_the_height_equally_and_the_proportions_come_back():
    ws = filled(WS(min_row_height=0.3), 4)  # 0.3 is 432 px: three Rows fit, four don't
    ws.resize_row(3, ws.step)  # 792 / 648
    ws.add(5)  # 528 / 432 / 480
    ws.add(6)  # the Stack always takes another window
    for i in (3, 4, 5, 6):
        assert math.isclose(ws.rect_of(i)[3], 360 / H), ws.rect_of(i)
    ws.remove(6)
    near(ws.rect_of(3), px(3840, 0, 1280, 528))
    near(ws.rect_of(4), px(3840, 528, 1280, 432))
    near(ws.rect_of(5), px(3840, 960, 1280, 480))


def test_a_raised_min_row_height_lifts_a_short_row_until_it_is_loosened():
    ws = filled(WS(), 4)
    ws.move_edge("R", list(ws.h["R"]), 1, -0.4)  # 144 / 1296
    ws.min_row = 0.25
    near(ws.rect_of(3), px(3840, 0, 1280, 360))
    ws.min_row = 0.10
    near(ws.rect_of(3), px(3840, 0, 1280, 144))


# MouseResizeTest -------------------------------------------------------------
def test_the_stack_stops_at_its_minimum_width():
    ws = filled(WS(), 3)
    ws.move_right_divider(ws.dr, 2000 / W)
    near(ws.rect_of(3), px(4608, 0, 512, 1440))
    near(ws.rect_of(1), px(1280, 0, 3328, 1440))


def test_reset_puts_the_dividers_back_to_the_layout_opts():
    ws = filled(WS(left_width=0.3), 3)
    ws.resize("M", 0.05)
    ws.resize("R", 0.05)
    ws.reset()
    near(ws.rect_of(2), px(0, 0, 1536, 1440))
    near(ws.rect_of(1), px(1536, 0, 2304, 1440))
    near(ws.rect_of(3), px(3840, 0, 1280, 1440))


# CentredMasterTest: a 1000x1000 area, so a width of 250 px is 0.25 ------------
def centred_widths(ws, left, master, right):
    """Left, Master and Right widths as fractions, from windows 2, 1 and 3."""
    near((ws.rect_of(2)[2], ws.rect_of(1)[2], ws.rect_of(3)[2]), (left, master, right))


def test_centred_master_a_step_on_left_widens_both_sides():
    ws = filled(WS(centre_master=True), 3)
    ws.resize("L", 0.05)
    centred_widths(ws, 0.3, 0.4, 0.3)


def test_centred_master_a_drag_stops_both_dividers_together_and_follows_again():
    ws = filled(WS(centre_master=True), 3)
    at = ws.dl
    ws.move_left_divider(at, 0.3)  # past Master's 200 px
    centred_widths(ws, 0.4, 0.2, 0.4)
    ws.move_left_divider(at, 0.05)
    centred_widths(ws, 0.3, 0.4, 0.3)
    ws.move_left_divider(at, -0.25)  # past min_width
    centred_widths(ws, 0.1, 0.8, 0.1)


def test_centred_master_dragging_a_right_window_mirrors_the_other_divider():
    ws = filled(WS(centre_master=True), 3)
    ws.move_right_divider(ws.dr, 0.1)
    centred_widths(ws, 0.15, 0.7, 0.15)


def test_centred_master_turned_on_centres_kept_dividers_and_replaces_them():
    ws = filled(WS(), 3)
    ws.resize("L", 0.05)  # 300 | 450 | 250
    ws.set_centre_master(True)
    centred_widths(ws, 0.275, 0.45, 0.275)
    ws.set_centre_master(False)  # turned off again, the old ones don't come back
    centred_widths(ws, 0.275, 0.45, 0.275)


# DividerStoreTest: what a config reload does to resized Dividers --------------
def test_with_persist_a_reload_keeps_the_dividers_in_use():
    ws = filled(WS(), 3)
    ws.resize("L", 0.05)
    ws.config_loaded(persist=True)
    near(ws.rect_of(2), px(0, 0, 1536, 1440))


def test_without_persist_every_reload_resets_the_dividers():
    ws = filled(WS(left_width=0.3), 3)
    ws.resize("L", 0.05)
    ws.config_loaded(persist=False)
    near(ws.rect_of(2), px(0, 0, 1536, 1440))
    near(ws.rect_of(3), RIGHT_ZONE)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, f in tests:
        f()
        print("ok", name)
    print(len(tests), "passed")
