# The words of every new video of a YouTube channel, by email

You follow a few YouTube channels for what is said on them. This script looks whether they have a new video and brings you its
full transcript: as an email, or as a text file. Name a word, and it only comes when that word is said, with those sentences on top.

No API key, no AI, no summary: the exact words, each paragraph with its time.

```sh
git clone https://github.com/founden-bot/youtube-channel-transcripts-by-email && cd youtube-channel-transcripts-by-email
pip install youtube-transcript-api
python watch.py @markets @CNBCtelevision --first
```

`--first` brings each channel's newest video at once, so you see what you will get. After that every run brings what is new.
A channel can be an @handle, a link or a UC... id. Shorts are left out unless you add `--shorts`.

## Only when they say something

```sh
python watch.py @FederalReserve --say "labor market, housing"
```

The first lines for the press conference of 9 December 2026, in which they are said twelve times:

```
WHERE THEY SAY labor market, housing

4:09  We observe a labor market that's close to full employment.
https://www.youtube.com/watch?v=_R5bWNkOOVY&t=249

12:43  What do we think about the labor markets?
https://www.youtube.com/watch?v=_R5bWNkOOVY&t=763
```

## By email

```sh
export MAIL_USER=you@gmail.com MAIL_PASSWORD=...   # for Gmail an app password: myaccount.google.com/apppasswords
python watch.py @markets
```

`MAIL_TO` sends it to someone else, `MAIL_HOST` is another mail server than Gmail's. Without these it saves files in `new/`.

## Every half hour

```
*/30 * * * * cd /path/to/youtube-channel-transcripts-by-email && python3 watch.py @markets @CNBCtelevision
```

**Run it on a computer at home or at work.** YouTube refuses captions to most cloud servers, so on AWS, GitHub Actions or a
rented server it often says `not yet: ... (IpBlocked)`. We
[measure that tool by tool](https://github.com/founden-bot/youtube-transcripts-measured). A new video often has no captions
at first; until they are there the script says `not yet` and asks again on the next run.

## Without running anything

[Suprsonic does this for you](https://suprsonic.ai/youtube-channel-monitoring?utm_source=channel-transcripts-by-email&utm_medium=github):
paste a channel's link and the words of each new video come to your inbox. The first 5 new videos are free without a card, then
it is $9 a month for up to 25 channels. We make both.

## Why not an alert on titles?

Because the title rarely says it. On 24 December 2026 we took the newest videos of CNBC Television, Bloomberg Television, Yahoo
Finance and Fox Business, 47 videos and 16 hours of talking, and looked for 18 names and subjects such as Nvidia, tariffs and
inflation. Counting each once per video, one was said 161 times:

| Where the name was | Times | Share |
|---|---|---|
| In the title | 21 | 13% |
| Not in the title, but in the description | 28 | 17% |
| Only in the words | 112 | 70% |

Nvidia was said in 23 of the videos and stood in the title of one. The sample is small and from one kind of channel: a product
review names its product in the title far more often. Every row is in [measured/2026-12-24.csv](measured/2026-12-24.csv), and
`python measured/titles_vs_words.py measured/2026-12-24.csv` counts them again.

## What you may do with it

A transcript is the speaker's work. Read it, search it and quote from it as the law where you live allows; do not republish it.

MIT license. Not affiliated with YouTube or Google.
