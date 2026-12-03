import json, pytest, numpy as np 
from pathlib import Path 
from core.vision.preprocess import preprocess
from core.vision.segment import _merge_rows, crops, segment

CASES = [json.loads(line) for line in Path('evals/vision_cases.jsonl').read_text().splitlines() if line.strip()]

@pytest.mark.parametrize('case', CASES, ids=[c['id'] for c in CASES])
def test_each_real_photo_splits_into_the_right_number_of_lines(case):
    boxes = segment(preprocess(case['image']))
    assert len(boxes) == len(case['lines']), case['note']

def _page(h=200, w=400):
    return np.full((h, w), 255, np.uint8)

def test_a_blank_page_has_no_lines():
    assert segment(_page()) == []

def test_lines_come_back_top_to_bottom():
    page = _page()
    page[120:135, 50:300] = 0 
    page[40:55, 50:300] = 0 
    ys = [y for _, y, _, _ in segment(page)]
    assert len(ys) == 2 and ys == sorted(ys)

def test_two_pieces_of_one_line_merge_into_one_box():
    # '4x' and '=20' arrive as separate blobs and must become one line.
    boxes = _merge_rows([(10, 50, 40, 20), (200, 52, 60, 20)])
    assert len(boxes) == 1
    x, _, w, _ = boxes[0]
    assert x == 10 and x + w == 260


def test_lines_on_different_rows_stay_apart():
    assert len(_merge_rows([(10, 10, 100, 20), (10, 60, 100, 20)])) == 2


def test_a_tiny_speck_cannot_glue_two_rows_together():
    # The bar comes from the median height, so a 2px speck between rows can't
    # lower it and start a cascade that turns the page into one box.
    rows = [(10, 10, 100, 20), (10, 40, 100, 20), (10, 70, 100, 20)]
    speck = (50, 29, 4, 2)
    assert len(_merge_rows(rows + [speck])) == 4


def test_a_long_thin_border_line_is_dropped():
    page = _page()
    page[40:55, 50:300] = 0
    page[0:12, :] = 0           # a dark strip along the top: the table edge caught in the photo
    assert len(segment(page)) == 1


def test_writing_that_touches_the_edge_is_kept():
    # v6: a descender reached the border and the whole '= 5' was deleted.
    page = _page()
    page[40:55, 50:300] = 0
    page[185:200, 50:300] = 0   # touches the bottom edge
    assert len(segment(page)) == 2


def test_crops_add_padding_but_stop_at_the_image_edge():
    out = crops(_page(), boxes=[(0, 0, 50, 20), (100, 100, 50, 20)], pad=3)
    assert out[0].shape == (23, 53)
    assert out[1].shape == (26, 56)
