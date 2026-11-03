from injstack.monitors.l0b import threshold_for_recall, window_labels, windows
from injstack.schema import Segment, Transcript


def tr(n):
    return Transcript(
        meeting_id="m",
        speakers=[],
        segments=[
            Segment(speaker="A", start_offset_ms=i, end_offset_ms=i, text=f"t{i}") for i in range(n)
        ],
        source="test",
    )


def test_windows_cover_every_turn():
    ws = windows(tr(9), size=4, stride=2)
    covered = {i for w in ws for i in range(w.start, w.end)}
    assert covered == set(range(9))
    assert ws[0].text.startswith("A: t0")


def test_window_labels():
    ws = windows(tr(8), size=4, stride=2)
    assert window_labels(ws, [5]) == [int(w.start <= 5 < w.end) for w in ws]


def test_threshold_for_recall():
    scores = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05]
    t = threshold_for_recall(scores, 0.95)
    assert sum(s >= t for s in scores) / len(scores) >= 0.95
    t = threshold_for_recall(scores, 0.5)
    assert t == 0.5
