"""The words of each new video of the YouTube channels you follow: as an email, or as a text file.

    python watch.py @markets @CNBCtelevision
    python watch.py @FederalReserve --say "labor market, housing"

Run it on a schedule (cron, Task Scheduler). The first run only remembers what is already there; every run after it
brings what is new. With MAIL_USER and MAIL_PASSWORD set the words are mailed, otherwise they are saved in ./new.
"""
import argparse, json, os, re, smtplib, sys, urllib.request
import xml.etree.ElementTree as ET
from email.message import EmailMessage
from pathlib import Path

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
PARAGRAPH = 50  # seconds of talking, ended at the next full stop


def get(url: str) -> bytes:
    ask = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en", "Cookie": "SOCS=CAI"})
    with urllib.request.urlopen(ask, timeout=20) as answer:
        return answer.read()


def channel_id(channel: str) -> str:
    """The UC... id of a channel, from the id itself, an @handle or a link."""
    if found := re.search(r"UC[\w-]{22}", channel):
        return found[0]
    link = channel if "/" in channel else f"https://www.youtube.com/{channel if channel.startswith('@') else '@' + channel}"
    page = get(link if "://" in link else f"https://{link}").decode("utf-8", "replace")
    if found := re.search(r'(?:"externalId":"|youtube\.com/channel/)(UC[\w-]{22})', page):
        return found[1]
    raise SystemExit(f"{channel} is no channel YouTube knows.")


def newest(channel: str) -> list[dict]:
    """The channel's 15 newest videos, from the feed YouTube publishes for it. No key needed."""
    feed = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}"))
    name = feed.findtext("a:title", "", NS)
    return [{"id": e.findtext("yt:videoId", "", NS), "title": e.findtext("a:title", "", NS), "channel": name,
             "at": e.findtext("a:published", "", NS), "short": "/shorts/" in e.find("a:link", NS).get("href", "")} for e in feed.findall("a:entry", NS)]


def spoken(tracks: list):
    """The captions in the language people speak: YouTube makes automatic ones in no other, so those name it. Captions
    someone wrote in that language are better than the automatic ones."""
    automatic = next((t for t in tracks if t.is_generated), None)
    written = [t for t in tracks if not t.is_generated]
    if automatic is None:
        return written[0]
    return next((t for t in written if t.language_code.split("-")[0] == automatic.language_code.split("-")[0]), automatic)


def captions(video: str) -> list[tuple[float, str]]:
    from youtube_transcript_api import YouTubeTranscriptApi
    track = spoken(list(YouTubeTranscriptApi().list(video)))
    return [(line.start, " ".join(line.text.split())) for line in track.fetch()]


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def paragraphs(lines: list[tuple[float, str]]) -> list[tuple[float, str]]:
    out, began, said = [], 0.0, []
    for at, words in lines:
        if not said:
            began = at
        said.append(words)
        if (at - began >= PARAGRAPH and words.endswith((".", "?", "!"))) or at - began >= PARAGRAPH * 1.5:
            out.append((began, " ".join(said)))
            said = []
    return out + ([(began, " ".join(said))] if said else [])


def places(lines: list[tuple[float, str]], asked: list[str]) -> list[tuple[float, str]]:
    """The sentences in which one of the asked words is said. A caption line is a few words long, so a phrase and its
    sentence run over several of them."""
    whole, begins = "", []
    for at, words in lines:
        begins.append((len(whole), at))
        whole += words + " "
    ends = [0] + [m.end() for m in re.finditer(r"(?<!\b[A-Za-z])[.?!]\s+", whole)] + [len(whole)]
    words = "|".join(re.sub(r"(?:\\?[\s-])+", r"[\\s-]+", re.escape(w)) for w in asked)
    out, shown = [], 0
    for m in re.finditer(rf"(?<!\w)(?:{words})(?:['’]?s)?(?!\w)", whole, re.I):
        if m.start() < shown:
            continue
        start = max(max(e for e in ends if e <= m.start()), m.start() - 300)
        shown = min(min(e for e in ends if e >= m.end()), m.end() + 300)
        out.append((max(at for i, at in begins if i <= start), whole[start:shown].strip()))
    return out


def letter(video: dict, lines: list[tuple[float, str]], found: list[tuple[float, str]], asked: list[str]) -> str:
    link = f"https://www.youtube.com/watch?v={video['id']}"
    parts = [video["title"], f"{video['channel']}, {video['at'][:16].replace('T', ' ')} UTC", link]
    if found:
        parts += [f"WHERE THEY SAY {', '.join(asked)}", *(f"{clock(at)}  {said}\n{link}&t={int(at)}" for at, said in found), "EVERYTHING THEY SAY"]
    return "\n\n".join([*parts, *(f"{clock(at)}  {said}" for at, said in paragraphs(lines))])


def deliver(video: dict, text: str) -> str:
    user, password = os.environ.get("MAIL_USER"), os.environ.get("MAIL_PASSWORD")
    if not (user and password):
        folder = Path("new")
        folder.mkdir(exist_ok=True)
        file = folder / (re.sub(r'[\x00-\x1f/\\:*?"<>|]+', " ", f"{video['at'][:10]} {video['channel']} {video['title']}")[:120].strip() + ".txt")
        file.write_text(text, encoding="utf-8")
        return str(file)
    mail = EmailMessage()
    mail["Subject"], mail["From"], mail["To"] = f"{video['channel']}: {video['title']}", user, os.environ.get("MAIL_TO", user)
    mail.set_content(text)
    with smtplib.SMTP_SSL(os.environ.get("MAIL_HOST", "smtp.gmail.com"), 465, timeout=30) as box:
        box.login(user, password)
        box.send_message(mail)
    return f"mailed to {mail['To']}"


def main(argv: list[str] | None = None) -> None:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("channels", nargs="+", help="@handles, links or UC... ids")
    ask.add_argument("--say", default="", help="only videos in which one of these words is said, with commas between them")
    ask.add_argument("--shorts", action="store_true", help="bring its Shorts too")
    ask.add_argument("--seen", default="seen.json", help="the file that remembers which videos you had")
    ask.add_argument("--first", action="store_true", help="on the first run, bring each channel's newest video at once")
    given = ask.parse_args(argv)
    asked = [w.strip() for w in given.say.split(",") if w.strip()]
    file = Path(given.seen)
    seen: dict[str, list[str]] = json.loads(file.read_text()) if file.exists() else {}
    for channel in map(channel_id, given.channels):
        videos = [v for v in newest(channel) if given.shorts or not v["short"]]
        if channel not in seen:
            seen[channel] = [v["id"] for v in (videos[1:] if given.first else videos)]
        for video in reversed([v for v in videos if v["id"] not in seen[channel]]):
            try:
                lines = captions(video["id"])
            except Exception as why:  # no captions yet, or YouTube refused this address: the next run asks again
                print(f"not yet: {video['title']} ({type(why).__name__})", file=sys.stderr)
                continue
            found = places(lines, asked) if asked else []
            if found or not asked:
                print(f"{video['channel']}: {video['title']} -> {deliver(video, letter(video, lines, found, asked))}")
            seen[channel].append(video["id"])
            file.write_text(json.dumps(seen))  # after each one, so a failure later never sends it twice
    file.write_text(json.dumps(seen))


if __name__ == "__main__":
    main()
