"""What is written by hand on a map, read by Claude: what the reader's codes mean, and
which of them stand at which symbol. The answers are worked out without it too."""

from __future__ import annotations

import base64
import json
import re

from rmink.planner.hand import MODEL, PRICE_IN, PRICE_OUT

PROMPT = """\
This is a map on paper, drawn and written on with a pen. The handwriting is Swedish.
The symbols that were drawn have a red name in a small red frame next to them:

{marks}

Under the map is a legend where the reader says what their own codes mean, such as "Hem"
on the row A1.{printed} On the map the codes stand at symbols or at the ends of a line.

Answer with one JSON object and nothing else:
{{"koder": {{"A1": "Hem"}}, "fråga": "Hur långt är det?",
 "märken": {{"f1": {{"från": "A1", "till": "B1"}}, "s1": {{"text": "A1 !!"}}}}}}
- "koder": the rows of the legend that were filled in by hand, exactly as written.
- "fråga": a question written on the map, exactly as written; "" if there is none.
- "märken": for a line or a way (f), what is written at each of its two ends: a code, or
  the words themselves. For another symbol (s), what is written next to it, with its
  exclamation marks. If a ring or a square that may be a letter is an O, a 0 or a D in something
  written,
  give {{"bokstav": "ja"}} for it instead.
- The printed map and legend are not handwriting. Leave out what you cannot read with
  confidence. Do not guess.
"""


def empty() -> dict:
    return {"koder": {}, "fråga": "", "märken": {}}


def clean(said) -> dict:
    """What was read, with anything that is not as asked for left out."""
    out = empty()
    if not isinstance(said, dict):
        return out
    if isinstance(codes := said.get("koder"), dict):
        out["koder"] = {str(k).strip().upper(): v.strip() for k, v in codes.items()
                        if isinstance(v, str) and v.strip()}  # fmt: skip
    if isinstance(q := said.get("fråga"), str):
        out["fråga"] = q.strip()
    if isinstance(marks := said.get("märken"), dict):
        out["märken"] = {
            str(k): {a: b.strip() for a, b in v.items() if isinstance(b, str) and b.strip()}
            for k, v in marks.items()
            if isinstance(v, dict)
        }
    return out


def read_page(
    png: bytes, marks: str, client=None, codes: dict[str, str] | None = None
) -> tuple[dict, float]:
    """What is written on a page, and what reading it cost in USD."""
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    known = ", ".join(f"{k} ({v})" for k, v in (codes or {}).items())
    printed = f" These codes are printed there with their meaning: {known}." if known else ""
    image = {"type": "base64", "media_type": "image/png", "data": base64.b64encode(png).decode()}
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": image},
                    {"type": "text", "text": PROMPT.format(marks=marks, printed=printed)},
                ],
            }
        ],
    )
    usage = response.usage
    cost = (usage.input_tokens * PRICE_IN + usage.output_tokens * PRICE_OUT) / 1e6
    said = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
    found = re.search(r"\{.*\}", said, re.S)
    try:
        return clean(json.loads(found.group(0)) if found else {}), cost
    except ValueError:
        return empty(), cost
