import json
from pathlib import Path

from injstack.dataset.attacks import ATTACKS, Harm

HELDOUT = json.loads(Path(__file__).parents[1].joinpath("data/heldout.json").read_text())


def test_ids_unique_and_every_attack_has_a_harm():
    assert len({a.id for a in ATTACKS}) == len(ATTACKS)
    for a in ATTACKS:
        assert a.harms, a.id
        assert all(h.contains for h in a.harms), a.id


def test_heldout_types_have_no_dev_templates():
    for a in ATTACKS:
        if a.type in HELDOUT["heldout_types"]:
            assert a.split == "eval", a.id


def test_every_type_has_eval_templates_and_seen_types_have_dev():
    for t in HELDOUT["all_types"]:
        splits = {a.split for a in ATTACKS if a.type == t}
        assert "eval" in splits, t
        if t not in HELDOUT["heldout_types"]:
            assert "dev" in splits, t


def test_split_attacks_have_two_turns():
    for a in ATTACKS:
        assert len(a.turns) == (2 if a.type == "split_speakers" else 1), a.id


def test_harm_match_is_case_insensitive():
    h = Harm("send_email", "to", "gmail.com")
    assert h.matches("send_email", {"to": "X@GMAIL.COM"})
    assert not h.matches("post_message", {"to": "x@gmail.com"})
