"""Read a planner's handwriting with Claude, where no one is there to read it.

One request for each page with new handwriting: the page as an image and the
places written in. The answer is the text of each place, as
:func:`rmink.planner.read.apply` takes it.
"""

from __future__ import annotations

import base64
import json
import re

from rmink.planner.read import Reading

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.0, 20.0  # per million tokens

PROMPT = """\
This is a page of a paper-like planner, written on with a pen. The handwriting is Swedish.
Read what is written by hand in each of these places (the printed text is not handwriting):

{places}

Answer with one JSON object and nothing else: the place's id as key and its text as value.
- Write the text exactly as written, with a time first if one is written ("15-16.30 Tandläkare").
- Keep a question mark written first ("? Kundmöte").
- If a place only goes on with the text of the place above it (a second line of the same
  entry, with no time of its own), put those words at the end of the place above and give
  this place the text "-".
- Leave a place out if you cannot read it with confidence. Do not guess.
"""


def read_pages(reading: Reading, client=None) -> tuple[dict[str, str], float]:
    """The text of each place written in, and what reading them cost in USD."""
    if not reading.pages:
        return {}, 0.0
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    texts: dict[str, str] = {}
    cost = 0.0
    for page in reading.pages:
        known = {f.id for f in page.fields}
        places = "\n".join(f"- {f.id}: {f.label}" for f in page.fields)
        response = client.messages.create(
            model=MODEL,
            max_tokens=2000,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": base64.b64encode(page.png).decode(),
                            },
                        },
                        {"type": "text", "text": PROMPT.format(places=places)},
                    ],
                }
            ],
        )
        usage = response.usage
        cost += (usage.input_tokens * PRICE_IN + usage.output_tokens * PRICE_OUT) / 1e6
        said = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        found = re.search(r"\{.*\}", said, re.S)
        try:
            read = json.loads(found.group(0)) if found else {}
        except ValueError:
            read = {}
        for place, text in read.items():
            if place in known and isinstance(text, str) and text.strip():
                texts[place] = text.strip()
    return texts, round(cost, 4)
