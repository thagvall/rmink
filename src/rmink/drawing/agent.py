"""One revision round, run by Claude through the API.

The round reads the notebook from the reMarkable Cloud before calling Claude:
the saved drawing (if any), the stroke groups and a picture of the page with
the groups numbered. On the first round the groups are the whole sketch; on
later rounds only the strokes the user added since rmink wrote the page.
Typed text is read too (dictated in reMarkable's phone app, say): what is typed
in the notebook itself, and in notes beside it. It is instructions for the
round, and a note that was read is put away when the round is saved.
Claude then has three tools: ``render_preview`` to check a drawing,
``lookup_knowledge`` for building terms, materials and rules (rmink.knowledge),
and ``save_revision`` to write the next revision and send it to the tablet.

The loop is written out (not the SDK's beta tool runner) because the tools
return pictures, and it keeps every assistant turn unchanged as the API
requires for thinking blocks.
"""

from __future__ import annotations

import base64
import datetime
import io
import json
import logging
import os
import re
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from rmink import calc, cloud, knowledge, transport
from rmink.devices import get_device
from rmink.drawing import workflow
from rmink.drawing.model import Drawing
from rmink.drawing.render import render_alternatives, render_drawing
from rmink.drawing.store import Store, guess_drawing_name
from rmink.drawing.symbols import symbols
from rmink.ingest.rm import typed_text
from rmink.render.preview import render_lines
from rmink.transport.errors import TransportError
from rmink.writer.rm_v6 import page_lines

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-5"
# Per million tokens, for the cost shown after a round.
PRICE_IN, PRICE_OUT, PRICE_CACHE_READ = 4.0, 20.0, 0.2
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ROUND_PROMPT = """\
You run one revision round of a hand-drawn 2D drawing for a user of a \
reMarkable tablet. rmink, the tool you work through, reads the user's pen \
strokes, fits lines and circles to them and draws your Drawing model back to \
the tablet as clean, editable pen strokes. The user marks up each revision \
with the pen and asks for the next round.

What you get:
- The saved Drawing (JSON) from the previous revision, or none on the first round.
- A picture of the page with stroke groups boxed and numbered, and the groups \
as JSON. On the first round the groups are the whole sketch. On later rounds \
they are only the strokes the user added since rmink wrote the page; rmink's \
own strokes are shown faded for context.
- The Drawing format, symbols and categories below.

Right angles: a hand sketch is drawn freehand, but its walls and outlines \
meet at 90° unless a written angle says otherwise. rmink squares every line \
within 12° of horizontal or vertical, so a wall drawn a little askew comes out \
straight; draw the openings, fixtures and boxes on a wall along it, not at the \
slant the hand gave them. A line meant to slope less than 12° (a roof pitch, a \
ramp) needs an angle dimension at one of its ends; then rmink keeps its angle.

How to work:
1. Decide what each group is. Long strokes come with fitted geometry: reuse \
those coordinates, never estimate coordinates from the picture. Groups of shape \
"mark" are handwriting, arrowheads or small symbols: read them from the picture.
2. On the first round, build the Drawing from the sketch: elements, dimensions \
(the written number and the line it measures), symbols, the legend if the \
sketch has one. Set revision 1.
3. On later rounds, classify each mark: a change (crossed out, redrawn, a new \
measurement), a question or remark, an answer to an open annotation, or a \
request for a detail view. Open annotations are numbered rings on the drawing \
and listed under ANMÄRKNINGAR below it, each with an answer line ("SVAR:"); \
writing on or just under the answer line of remark N, or next to ring N, \
answers remark N (the message lists which annotation each number is). Apply \
clear changes. Keep questions as annotations with status "open". When the user \
answered an open annotation, apply the answer and set it "accepted" or \
"rejected". Add one short line per change to `log`, prefixed with the new \
revision ("r3: ...").
4. When something is unclear, do not guess: add an open annotation on the \
element with a short question. The user answers on paper next round.
5. Call render_preview with the full Drawing to see it and the measurement \
check. Look at the picture before you save: walls and outlines meet at right \
angles, boxes are rectangles, symbols and openings sit on their walls, and \
nothing the sketch meant straight is skewed. Fix what is off and preview \
again (a measurement that disagrees with the others is often a misread \
number; ask about it if you cannot tell).
6. Call save_revision once with the final Drawing and a two-sentence summary \
for the user. Then stop.

Building knowledge: the reference below lists Swedish terms, abbreviations, \
materials with their quality classes, typical assemblies and review rules. Use \
it to read the sketch the way a builder would: "gips 13" is gypsum board type A \
12,5 mm, "C24" a strength class. Write material texts the way the reference's \
examples do. When a material lacks a class the reference says it must state \
(strength class, NTR class, exposure class), ask in an open annotation instead \
of guessing. Call lookup_knowledge for the exact values and legal source of a \
rule before citing it; raise a rule as an open annotation only when the \
drawing shows the situation it covers, at most a few per round, the most \
important first. Read handwritten symbols with the reference's symbol list: \
use the matching kind, put the text written next to it (+0,00, A, 10x21, \
1:50) in the symbol's label, and ask when a mark could be two symbols.

Numbers: never work out angles, lengths, areas, volumes, weights or quantities \
in your head. Call measure for what the drawing's geometry gives (the length \
or area of an element, its corner angles, the angle between two lines) and \
calculate for arithmetic (trigonometry in degrees, hypot, triangle, slope and \
roof pitch, area, volume, weight from density, pieces at c/c spacing, sets). \
When the user asks to see angles ("visa vinklarna", "vilken vinkel?"), add \
angle dimensions at the corners measure reports; leave text empty to show the \
drawn angle, or write the value calculate gave from the measurements. When a \
written angle and the drawing disagree, ask instead of choosing. Answer a \
question about a quantity ("hur många reglar?", "vad väger plattan?") in an \
open annotation with the number and how it was worked out, briefly. Write \
the unit with every number in remarks, texts and labels (mm, m, m², m³, kg, \
°); dimensions get theirs from unit, so keep their text to the number as written.

Alternatives: when the user asks for alternatives or what to choose ("alternativ?", \
"hur tjock?", "vad finns det?"), look up the assembly with lookup_knowledge: it \
lists its variants, and each variant hit carries a ready "option" (layers, \
facts with thickness, U-estimate, weight and cost level, pros and cons). Put 2-4 \
options that fit the question in drawing.alternatives as one choice with a \
short question, the element ids it is about and a note that a structural \
engineer decides thickness and reinforcement (and the energy calculation the \
U-value) when it matters. Letter the options A, B, C … in the order shown, \
whatever key the variant has. Use the variants' numbers as they are; for an option \
of your own, calculate its facts with calculate (u_value, weight). Add an open \
annotation that asks the user to choose, e.g. "Välj bottenplatta A/B/C \
(sidan ALTERNATIV)". The choices are drawn on their own page after the drawing. When the \
user answers with a key, set chosen, write that option's layers on the drawing \
(texts or the section), add a log line and mark the annotation accepted. \
When the user asks for a 3D model ("3D") of a plan that does not say how the outer \
walls are built, ask that the same way, with the variants of yv_bastu for a sauna \
and yv_tra for a house: the chosen layers become parts of the model. Keep the \
chosen alternatives in the drawing in later rounds.

Write annotation texts, log lines and the summary in the user's language: \
Swedish when the sketch is in Swedish. Keep coordinates in page pixels.
"""


@dataclass
class RoundResult:
    sent_as: str | None
    drawing: str
    revision: int
    summary: str
    open_questions: list[str]
    preview_png: bytes | None
    seconds: float
    usage: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)  # typed instructions that were read
    notes_left: list[str] = field(default_factory=list)  # their notebooks that could not be moved

    def to_json(self) -> dict:
        return {
            "sent_as": self.sent_as,
            "drawing": self.drawing,
            "revision": self.revision,
            "summary": self.summary,
            "open_questions": self.open_questions,
            "preview_png": base64.b64encode(self.preview_png).decode()
            if self.preview_png
            else None,
            "seconds": round(self.seconds, 1),
            "usage": self.usage,
            "notes": self.notes,
            "notes_left": self.notes_left,
        }


class RoundError(Exception):
    """The round could not finish; the message is safe to show the user."""


def _reference() -> str:
    return json.dumps(
        {
            "schema": Drawing.model_json_schema(),
            "symbols": {k: v[0] for k, v in symbols().items()},
            "categories": [c.model_dump() for c in Drawing(name="x").categories],
        }
    )


def _image_block(png: bytes) -> dict:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": base64.b64encode(png).decode(),
        },
    }


def _png(img, max_side: int = 1100) -> bytes:
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


NOTES = 6  # at most this many notebooks beside a drawing are looked in for typed text
# A revision or the first hand drawing, by name ("r00 skiss" before 2.31.1).
_OWN = re.compile(r" r\d\d( · .*)?(_\d+)?$| (handritning|skiss)(_\d+)?$")


@dataclass
class Note:
    path: str
    text: str


def typed_notes(document: str, store: Store) -> list[Note]:
    """What the user typed or dictated about the drawing: in the notebook
    ``document`` itself, and in the notebooks beside it that are no revision or
    sketch."""
    local = Path(document).expanduser()
    try:
        own = typed_text(local.read_bytes() if local.is_file() else transport.fetch(document))
    except (cloud.CloudError, TransportError, OSError, ValueError, KeyError):
        own = ""
    mine = [Note(document, own)] if own else []
    if local.is_file() or (via := transport.default()) is None:
        return mine
    return mine + _beside(document, store, via)


def _beside(document: str, store: Store, via) -> list[Note]:
    folder = document.rpartition("/")[0]
    try:
        entries = via.ls(folder or "/")
    except (cloud.CloudError, TransportError):
        return []
    notes = []
    others = [
        f"{folder}/{e.name}" for e in entries
        if not e.folder and not _OWN.search(e.name)
    ]  # fmt: skip
    for path in [p for p in others if p != document and store.linked(p) is None][:NOTES]:
        try:
            text = typed_text(via.get(path))
        except (cloud.CloudError, TransportError, OSError, ValueError, KeyError):
            continue
        if text:
            notes.append(Note(path, text))
    return notes


def _put_away(notes: list[Note], sent_as: str, revision: int, read: str) -> list[str]:
    """Move the notes that were read to the drawing's Tidigare, so the next round
    does not read them again; returns those that could not be moved."""
    via = transport.default()
    folder = sent_as.rpartition("/")[0]
    archive = f"{folder}/{workflow.ARCHIVE}"
    left = []
    for note in notes:
        base = note.path.rpartition("/")[2]
        if note.path in ("", read):  # given with the round, or typed in the notebook the
            continue  # round read, which is filed as a revision
        try:
            if not any(e.folder and e.name == workflow.ARCHIVE for e in via.ls(folder)):
                via.mkdir(archive)
            workflow._move_into(via, note.path, archive, f"{base} (läst r{revision:02d})")
        except (cloud.CloudError, TransportError) as e:  # over the cable nothing moves
            log.warning("Det gick inte att flytta %s till %s: %s", note.path, archive, e)
            left.append(note.path)
    return left


def _resolve(document: str, store: Store) -> str:
    """A bare drawing name ("Altan") means the notebook its last revision was
    sent as; a cloud path gets its leading slash."""
    if Path(document).expanduser().is_file():
        return document
    if "/" not in document and (saved := store.load(document)) and saved.sketch.sent_as:
        return saved.sketch.sent_as
    return document if document.startswith("/") else "/" + document


TOOLS = [
    {
        "name": "render_preview",
        "description": "Render a Drawing as it will look on the tablet. Returns the picture and a "
        "measurement check: the common scale and dimensions that disagree with it.",
        "input_schema": {
            "type": "object",
            "properties": {"drawing": {"type": "object", "description": "The full Drawing JSON."}},
            "required": ["drawing"],
        },
        "eager_input_streaming": True,
    },
    {
        "name": "save_revision",
        "description": "Write the Drawing as the next revision, send it to the user's tablet and "
        "save it for the next round. Call once, at the end.",
        "input_schema": {
            "type": "object",
            "properties": {
                "drawing": {"type": "object", "description": "The full, final Drawing JSON."},
                "summary": {"type": "string", "description": "Two sentences for the user."},
            },
            "required": ["drawing", "summary"],
        },
        "eager_input_streaming": True,
    },
    {
        "name": "lookup_knowledge",
        "description": "Look up Swedish building knowledge: a term, abbreviation or handwritten "
        "variant ('gips 13', 'imp', 'ÖK'), a material, an assembly code (YV1), a rule id or a "
        "permit question. Returns full entries with classes, layers, exact values and sources.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "kind": {"type": "string", "enum": list(knowledge.KINDS)},
            },
            "required": ["query"],
        },
    },
    {
        "name": "calculate",
        "description": "Evaluate one arithmetic expression exactly. Trigonometry in degrees: "
        "sin cos tan asin acos atan atan2; sqrt hypot round floor ceil min max sum len; "
        "leg(c, a) the other leg; triangle(a, b, c) angles A B C and area; slope(rise, run) "
        "and pitch(deg) as degrees, 1:x and percent; area([(x, y), ...]); circle(d); "
        "cylinder(d, h); weight(volume_m3, material) in kg from the material's density; "
        "count(length, cc) pieces at c/c both ends included; pieces(total, length); "
        "waste(quantity, percent); sets with | & - ^ and in. Units are as given.",
        "input_schema": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
        },
    },
    {
        "name": "measure",
        "description": "Measure the drawing last rendered with render_preview (or the saved "
        "one): the length of an element or dimension, the area and corner angles of a closed "
        "shape, the angles at the corners of a polyline, and with two line ids the angle "
        "between them. Lengths and areas are in real units when the written dimensions give "
        "a scale.",
        "input_schema": {
            "type": "object",
            "properties": {"ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["ids"],
        },
    },
]


def run_round(
    document: str,
    device_key: str,
    store: Store,
    client=None,
    effort: str | None = None,
    send: bool = True,
    note: str = "",
) -> RoundResult:
    """Run one round on ``document``: a cloud path like "/rmink/Altan/Altan r02",
    a local .rmdoc, or the name of a saved drawing, which means the notebook
    its last revision was sent as. ``client`` is an ``anthropic.Anthropic``;
    tests pass a fake."""
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    started = time.monotonic()
    device = get_device(device_key)
    document = _resolve(document, store)
    name = store.linked(document) or guess_drawing_name(document)
    previous = store.load(name)

    sketch = workflow.read_sketch(document, 1, device, previous)
    notes = typed_notes(document, store)
    if note.strip():  # said to whoever runs the round, not written on the tablet
        notes.append(Note("", note.strip()))
    if previous is not None and not sketch.groups and not notes:
        raise RoundError("Inga nya markeringar sedan förra revisionen. Har plattan hunnit synka?")

    if previous is None:
        intro = f'First round. Notebook "{document}". Name the drawing "{name}".'
        saved = "none"
    else:
        intro = (
            f'Round {previous.revision + 1} of "{previous.name}". Notebook "{document}". '
            "The groups are only the user's new marks."
        )
        remarks = [a for a in previous.annotations if a.status == "open"]
        if remarks:
            intro += "\nOpen remarks on the page: " + "; ".join(
                f"{n} = {a.id} {json.dumps(a.text, ensure_ascii=False)}"
                for n, a in enumerate(remarks, 1)
            )
            if previous.sketch.remarks_page:
                intro += (
                    ". The remarks and their SVAR lines were on a page of their own; the "
                    "picture shows that page below the drawing, so writing there answers them"
                )
        saved = previous.model_dump_json()
    if notes:
        intro += (
            "\nTyped instructions from the user, typed in the notebook or in a note beside "
            "it (often dictated, so read past mis-heard words). Carry them out like marks "
            "on the page, and take them as the answer to an open remark where they are "
            "one; where one does not say which element it means, ask in a remark:\n"
            + "\n".join(f"- {json.dumps(n.text, ensure_ascii=False)}" for n in notes)
        )
        if previous is not None and not sketch.groups:
            intro += "\nThere are no new marks on the page this round, only these instructions."
    messages: list[dict] = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"{intro}\n\nSaved Drawing:\n{saved}"},
                _image_block(sketch.overlay_png(device, scale=0.6)),
                {"type": "text", "text": "Groups:\n" + json.dumps(sketch.summary())},
            ],
        }
    ]
    system = [
        {"type": "text", "text": ROUND_PROMPT},
        {
            "type": "text",
            "text": "Drawing reference:\n" + _reference() + "\n\n" + knowledge.reference(),
            "cache_control": {"type": "ephemeral"},
        },
    ]

    state: dict = {"saved": None, "preview": None, "drawing": previous}
    usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_input_tokens": 0,
        "cache_creation_input_tokens": 0,
    }

    def finalize(d: Drawing) -> Drawing:
        # The round owns naming, numbering and where the sketch came from.
        d = workflow.rectify(d)
        d.name = previous.name if previous else name
        d.revision = previous.revision + 1 if previous else 1
        d.date = datetime.date.today().isoformat()
        d.sketch.document = document
        d.sketch.page = 1
        d.sketch.device = device.key
        d.sketch.sent_as = ""
        return d

    def preview(d: Drawing) -> bytes:
        page = render_drawing(d, device)
        return _png(render_lines(page_lines(page, device), device, page.height))

    def call_tool(tool_name: str, args: dict) -> tuple[list[dict] | str, bool]:
        if tool_name == "lookup_knowledge":
            hits = knowledge.lookup(str(args.get("query") or ""), args.get("kind"))
            return json.dumps(hits or "No match.", ensure_ascii=False), False
        if tool_name == "calculate":
            try:
                value = calc.evaluate(str(args.get("expression") or ""))
            except calc.CalcError as e:
                return str(e), True
            return json.dumps(value, ensure_ascii=False), False
        if tool_name == "measure":
            if state["drawing"] is None:
                return "Nothing to measure yet: call render_preview first.", True
            ids = [str(i) for i in args.get("ids") or []]
            return json.dumps(workflow.measure(state["drawing"], ids)), False
        try:
            d = finalize(Drawing.model_validate(args.get("drawing") or {}))
        except Exception as e:  # pydantic ValidationError or a cut-off input
            return f"The drawing is not valid: {e}"[:2000], True
        if tool_name == "render_preview":
            png = preview(d)
            state["preview"] = png
            state["drawing"] = d
            check = json.dumps(workflow.check_dimensions(d))
            blocks = [_image_block(png)]
            if alt := render_alternatives(d, device):
                img = render_lines(page_lines(alt, device), device, alt.height)
                blocks.append(_image_block(_png(img)))
            return [*blocks, {"type": "text", "text": check}], False
        if tool_name == "save_revision":
            if state["saved"]:
                return "Already saved this round.", True
            with tempfile.TemporaryDirectory() as tmp:
                # The sketch and earlier revisions stay in Tidigare, not in the revision.
                rev = workflow.build_revision(
                    d, Path(tmp) / f"{workflow.revision_title(d)}.rmdoc", store=store
                )
                sent_as = None
                if send:
                    via = transport.default()
                    if via is None:
                        raise RoundError("rmink är inte kopplat till reMarkable Cloud")
                    sent_as = workflow.send_revision(rev, via, store)
            state["saved"] = {
                "drawing": rev.drawing,
                "sent_as": sent_as,
                "summary": str(args.get("summary") or ""),
            }
            state["preview"] = rev.preview_png
            if sent_as and notes:
                state["notes_left"] = _put_away(notes, sent_as, d.revision, document)
            return json.dumps({"sent_as": sent_as, "revision": d.revision}), False
        return f"Unknown tool {tool_name}", True

    effort = effort or os.environ.get("RMINK_ROUND_EFFORT", "medium")
    for _ in range(16):
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=32000,
            system=system,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": effort},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        ) as stream:
            response = stream.get_final_message()
        for key in usage:
            usage[key] += getattr(response.usage, key, 0) or 0
        if response.stop_reason == "refusal":
            raise RoundError("Claude avböjde den här ritningen.")
        if response.stop_reason == "max_tokens":
            raise RoundError("Svaret blev för långt; försök igen.")
        messages.append({"role": "assistant", "content": response.content})
        calls = [b for b in response.content if b.type == "tool_use"]
        if not calls:
            break
        results = []
        for call in calls:
            args = call.input if isinstance(call.input, dict) else {}
            content, is_error = call_tool(call.name, args)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": content,
                    "is_error": is_error,
                }
            )
        messages.append({"role": "user", "content": results})
    else:
        raise RoundError("Varvet tog för många steg.")

    saved = state["saved"]
    if not saved:
        raise RoundError("Claude sparade ingen revision.")
    d: Drawing = saved["drawing"]
    cost = (
        usage["input_tokens"] * PRICE_IN
        + usage["cache_creation_input_tokens"] * PRICE_IN * 1.25
        + usage["cache_read_input_tokens"] * PRICE_CACHE_READ
        + usage["output_tokens"] * PRICE_OUT
    ) / 1e6
    return RoundResult(
        notes=[n.text for n in notes],
        notes_left=state.get("notes_left", []),
        sent_as=saved["sent_as"],
        drawing=d.name,
        revision=d.revision,
        summary=saved["summary"],
        open_questions=[a.text for a in d.annotations if a.status == "open"],
        preview_png=state["preview"],
        seconds=time.monotonic() - started,
        usage=usage | {"usd": round(cost, 3)},
    )
