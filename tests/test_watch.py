import json, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import watch

UC = "UC" + "a" * 22
LINES = [(0.0, "That was the quarter. We observe a labor"), (4.0, "market that is close to full employment, and the U.S. office"),
         (9.0, "said so on Friday. Now to rate"), (14.0, "cuts, which nobody expects.")]


def feed(*ids):
    entries = "".join(
        f'<entry><yt:videoId>{i}</yt:videoId><title>Video &amp; {i}</title>'
        f'<link rel="alternate" href="https://www.youtube.com/{"shorts/" if i[0] == "s" else "watch?v="}{i}"/>'
        f'<published>2026-12-24T10:00:00+00:00</published></entry>' for i in ids)
    return f'<feed xmlns="{watch.NS["a"]}" xmlns:yt="{watch.NS["yt"]}"><title>A channel</title>{entries}</feed>'.encode()


@pytest.fixture
def youtube(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in ("MAIL_USER", "MAIL_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    now = {"ids": ["v1", "v0"], "captions": lambda video: LINES}
    monkeypatch.setattr(watch, "get", lambda url: feed(*now["ids"]) if "feeds" in url else f'"externalId":"{UC}"'.encode())
    monkeypatch.setattr(watch, "captions", lambda video: now["captions"](video))
    return now


def saved():
    return sorted(p.name for p in Path("new").glob("*")) if Path("new").exists() else []


def test_the_first_run_remembers_and_the_next_brings_what_is_new(youtube):
    watch.main(["@somebody"])
    assert saved() == []
    youtube["ids"].insert(0, "v2")
    watch.main(["@somebody"])
    watch.main(["@somebody"])
    assert saved() == ["2026-12-24 A channel Video & v2.txt"]
    assert "0:00  That was the quarter." in (Path("new") / saved()[0]).read_text()


def test_shorts_come_only_when_asked_for(youtube):
    watch.main(["@somebody"])
    youtube["ids"].insert(0, "s2")
    watch.main(["@somebody"])
    assert saved() == []
    watch.main(["@somebody", "--shorts"])
    assert saved() == ["2026-12-24 A channel Video & s2.txt"]


def test_a_video_without_captions_yet_is_asked_for_again(youtube):
    def none_yet(video):
        raise RuntimeError("no captions")
    ready = youtube["captions"]
    youtube["captions"] = none_yet
    watch.main(["@somebody", "--first"])
    assert saved() == []
    youtube["captions"] = ready
    watch.main(["@somebody"])
    assert saved() == ["2026-12-24 A channel Video & v1.txt"]


def test_only_videos_in_which_a_word_is_said_come_with_its_sentences_on_top(youtube):
    watch.main(["@somebody", "--first", "--say", "tariff"])
    assert saved() == [] and "v1" in json.loads(Path("seen.json").read_text())[UC]
    Path("seen.json").unlink()
    watch.main(["@somebody", "--first", "--say", "labor market, rate-cut"])
    text = (Path("new") / saved()[0]).read_text()
    assert "0:00  We observe a labor market that is close to full employment, and the U.S. office said so on Friday.\n" in text
    assert "0:09  Now to rate cuts, which nobody expects.\nhttps://www.youtube.com/watch?v=v1&t=9" in text


def test_it_is_mailed_when_a_mailbox_is_given(youtube, monkeypatch):
    sent = []

    class Box:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, *a): pass
        def send_message(self, mail): sent.append(mail)
    monkeypatch.setattr(watch.smtplib, "SMTP_SSL", Box)
    monkeypatch.setenv("MAIL_USER", "me@example.com")
    monkeypatch.setenv("MAIL_PASSWORD", "x")
    watch.main(["@somebody", "--first"])
    assert [(m["Subject"], m["To"]) for m in sent] == [("A channel: Video & v1", "me@example.com")] and saved() == []


@pytest.mark.parametrize("given", ["@somebody", "somebody", "https://www.youtube.com/@somebody/videos", "www.youtube.com/@somebody", UC, f"https://www.youtube.com/channel/{UC}"])
def test_a_channel_is_found_from_what_people_paste(youtube, given):
    assert watch.channel_id(given) == UC


def test_the_captions_are_in_the_language_people_speak():
    def track(code, generated):
        return type("Track", (), {"language_code": code, "is_generated": generated})()
    arabic, written, automatic = track("ar", False), track("en-US", False), track("en", True)
    assert watch.spoken([arabic, written, automatic]) is written
    assert watch.spoken([arabic, automatic]) is automatic
    assert watch.spoken([arabic]) is arabic
