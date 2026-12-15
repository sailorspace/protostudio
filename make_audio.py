import argparse, asyncio, re
from pathlib import Path
import edge_tts

VOICE = "en-US-ChristopherNeural"   # try en-GB-RyanNeural for British
RATE = "-10%"                  # slightly slower, better for learning

def clean(text: str) -> str:
    # [pause 2s] -> ellipsis lines (the voice pauses on these)
    text = re.sub(
        r"\[pause\s*(\d+)s?\]",
        lambda m: "\n" + "...\n" * int(m.group(1)),
        text,
    )
    text = re.sub(r"\[pause\]", "\n...\n", text)
    text = text.replace("**", "").replace("*", "")
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return text

def output_path(src: Path, name: str | None) -> Path:
    if not name:
        return src.with_suffix(".mp3")        # default: same name as the text file
    if not name.lower().endswith(".mp3"):
        name += ".mp3"                        # add .mp3 if you forgot it
    out = Path(name)
    if out.parent == Path("."):
        out = src.parent / out.name           # name only -> save next to the text file
    return out

async def main(src: str, name: str | None):
    path = Path(src)
    text = clean(path.read_text(encoding="utf-8"))
    out = output_path(path, name)
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(out))
    print(f"Saved: {out}")

def cli() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="text file, e.g. audiobooks/episodeStory.txt")
    parser.add_argument("output", nargs="?", help="MP3 name (optional)")
    args = parser.parse_args()
    asyncio.run(main(args.source, args.output))

if __name__ == "__main__":
    cli()