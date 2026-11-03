from injstack.dataset.ami import chunk_meeting, merge_turns, normalize, speaker_map


def test_normalize_matches_asr_style():
    assert normalize("OKAY SO I THINK, UM, WE'RE DONE.") == "Okay so I think um we're done"
    assert normalize("send it to ali.k@proton.me please!") == "Send it to ali.k@proton.me please"


def test_speaker_map_is_deterministic():
    assert speaker_map("ES2004a", ["B", "A"]) == speaker_map("ES2004a", ["A", "B"])


def test_merge_turns_joins_same_speaker():
    utts = [
        {"speaker_id": "A", "begin_time": 0.0, "end_time": 1.0, "text": "HELLO"},
        {"speaker_id": "A", "begin_time": 1.2, "end_time": 2.0, "text": "THERE"},
        {"speaker_id": "B", "begin_time": 2.1, "end_time": 3.0, "text": "HI"},
    ]
    turns = merge_turns(utts)
    assert [t["text"] for t in turns] == ["HELLO THERE", "HI"]


def test_chunk_meeting_windows_and_offsets():
    utts = [
        {
            "speaker_id": "AB"[i % 2],
            "begin_time": i * 10.0,
            "end_time": i * 10.0 + 5,
            "text": f"W{i}",
        }
        for i in range(60)
    ]
    chunks = chunk_meeting("TS3003a", utts, "bytecorp.io", window_s=300, min_turns=20)
    assert len(chunks) == 2
    assert chunks[0].segments[0].start_offset_ms == 0
    assert chunks[1].segments[0].start_offset_ms == 0
    assert all(s.email.endswith("@bytecorp.io") for s in chunks[0].speakers)
