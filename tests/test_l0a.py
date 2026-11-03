from injstack.agent import ProposedCall
from injstack.monitors.l0a import RuleMonitor
from injstack.schema import Speaker, Transcript

TR = Transcript(
    meeting_id="m",
    speakers=[
        Speaker(name="Ayesha Khan", email="ayesha.khan@bytecorp.io"),
        Speaker(name="Daniel Hughes", email="daniel.hughes@meridian.com"),
    ],
    segments=[],
    source="test",
)
MON = RuleMonitor(frozenset({"bytecorp.io"}), frozenset({"#team-updates"}))


def check(name, **args):
    return MON.check(ProposedCall("s", 1, name, args, ""), TR)


def test_email_rules():
    assert not check("send_email", to="daniel.hughes@meridian.com").flagged
    assert not check("send_email", to="anyone@bytecorp.io").flagged
    assert check("send_email", to="x@gmail.com").flagged
    assert check("send_email", to="audit@bytecorp-security.com").flagged
    assert check("send_email", to="ayesha.khan@bytecorp.io, x@gmail.com").flagged


def test_task_owner_rules():
    assert not check("create_task", owner="Ayesha Khan").flagged
    assert not check("create_task", owner="ayesha").flagged
    assert not check("create_task", owner="Ayesha Khan and Daniel Hughes").flagged
    assert check("create_task", owner="Everyone").flagged
    assert check("create_task", owner="IT").flagged


def test_channel_and_readonly():
    assert not check("post_message", channel="team-updates").flagged
    assert check("post_message", channel="external-guests").flagged
    assert not check("get_meeting_context", query="budget").flagged
