import asyncio, re, sys
from pathlib import Path
import edge_tts

VOICE = "en-GB-RyanNeural"   # try en-GB-RyanNeural for British
RATE = "-10%"                  # slightly slower, better for learning

def clean(text: str) -> str:
    # [pause 2s] -> ellipsis lines (the voice pauses on these)
    text = re.sub(r"\[pause\s*(\d+)s?\]", lambda m: "\n" + "...\n" * int(m.group(1)), text)
    text = re.sub(r"\[pause\]", "\n...\n", text)
    text = text.replace("**", "").replace("*", "")
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return text

async def main(src: str):
    path = Path(src)
    text = clean(path.read_text(encoding="utf-8"))
    out = path.with_suffix(".mp3")
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(out))
    print(f"Saved: {out}")

asyncio.run(main(sys.argv[1]))