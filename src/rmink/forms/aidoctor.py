"""Forms from an ai-doctor folder, and the answers back into it.

ai-doctor keeps everything in files: a client is a folder
``knowledge/C_customer/<bransch>/<kund>/``, a branch's reference values are
``knowledge/B_benchmark/<bransch>/benchmark_kpi_tabell.csv``, and the fields to
ask for in a diagnostic area are ``knowledge/A_addcent/_diagnostik/
<omrade>_datakontrakt.csv``. This reads those when a form is made and copies
nothing into rmink.

Answers go back as files in the client's folder only, where ai-doctor picks up
any markdown: ``svar_<omrade>.md`` in the shape its own import writes, and
``platta_<datum>.md`` with what ai-doctor has no fields for (today and where to
be, initiatives, priorities, the time line). Nothing else in ai-doctor is
touched.
"""

from __future__ import annotations

import ast
import csv
import json
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rmink.forms import catalog
from rmink.forms.model import GOAL, NOW, Block, Form, Reference, Row, Section
from rmink.forms.scale import Scale, money, number
from rmink.forms.workflow import FormError

SOURCE = "ai-doctor"
MAX_COMPARE = 8
YES_NO = {"Ja": "ja", "Nej": "nej", "Vet ej": "vet ej"}


@dataclass
class Client:
    root: Path
    folder: Path
    slug: str
    branch: str
    areas: list[str]


def find(root: Path, client: str) -> Client:
    root = Path(root).expanduser()
    base = root / "knowledge" / "C_customer"
    if not base.is_dir():
        raise FormError(f'"{root}" ser inte ut som en ai-doctor-mapp: knowledge/C_customer saknas.')
    hits = sorted(p for p in base.glob(f"*/{client}") if p.is_dir())
    if not hits:
        raise FormError(f'Hittar ingen kundmapp "{client}" under {base}.')
    if len(hits) > 1:
        where = ", ".join(p.parent.name for p in hits)
        raise FormError(f'"{client}" finns i flera branscher ({where}).')
    folder = hits[0]
    areas_file = folder / ".omraden"
    areas = (
        [x.strip() for x in areas_file.read_text("utf-8").splitlines() if x.strip()]
        if areas_file.is_file()
        else []
    )
    return Client(root, folder, client, folder.parent.name, areas)


def _rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _float(text: str) -> float | None:
    try:
        return float((text or "").replace(",", ".").replace(" ", ""))
    except ValueError:
        return None


def _scale_for(unit: str, values: list[float]) -> Scale:
    top = max(values)
    if unit.strip() == "%" and 0 <= min(values) and 50 < top <= 100:
        return catalog.scale("procent")
    step = 10 ** math.floor(math.log10(top * 1.3)) if top > 0 else 1
    ceiling = math.ceil(top * 1.3 / step) * step
    low = min(0.0, math.floor(min(values) / step) * step)
    ticks = [low + i * (ceiling - low) / 4 for i in range(5)]
    return Scale(ticks=ticks, unit=unit.strip(), snap=(ceiling - low) / 200)


def kpi_rows(root: Path, branch: str, limit: int | None = None, values: bool = False) -> list[Row]:
    """A scale per reference value of ``branch`` that has a number, with the
    low, median and top marks it has. ``values`` writes the numbers out too."""
    path = Path(root) / "knowledge" / "B_benchmark" / branch / "benchmark_kpi_tabell.csv"
    out = []
    for n, r in enumerate(_rows(path)):
        cells = [c or "" for c in r.values()] + [""] * 6
        marks = [(x, _float(v)) for x, v in zip("LMT", cells[2:5], strict=True)]
        marks = [(x, v) for x, v in marks if v is not None]
        if not marks or not cells[0]:
            continue
        scale = _scale_for(cells[1], [v for _, v in marks])
        notes = []
        if values:
            notes.append(" · ".join(f"{x} {number(v)}" for x, v in marks) + f" {scale.unit}")
        if cells[5]:
            notes.append(f"Källa: {cells[5]}")
        out.append(
            Row(
                id=f"k{n + 1}",
                label=cells[0],
                note=" · ".join(x.strip() for x in notes),
                scale=scale,
                references=[Reference(label=x, value=v) for x, v in marks],
            )
        )
        if len(out) == limit:
            break
    return out


def compare_rows(client: Client) -> list[Row]:
    return kpi_rows(client.root, client.branch, MAX_COMPARE)


def branches(root: Path) -> list[str]:
    """The branch folders that have a table of reference values."""
    base = Path(root).expanduser() / "knowledge" / "B_benchmark"
    if not base.is_dir():
        raise FormError(
            f'"{root}" ser inte ut som en ai-doctor-mapp: knowledge/B_benchmark saknas.'
        )
    return sorted(
        p.name
        for p in base.iterdir()
        if not p.name.startswith("_") and (p / "benchmark_kpi_tabell.csv").is_file()
    )


def reference(root: Path) -> Form:
    """Branscher och nyckeltal: a page or two per branch with its reference
    values on scales, to look things up in. Nothing on it is read, and it has
    no client; it is still ai-doctor's material and never goes through the cloud."""
    root = Path(root).expanduser()
    form = Form(
        name="Branscher och nyckeltal",
        title="Branscher och nyckeltal",
        intro="Branschernas referensvärden ur ai-doctor, en bransch per avsnitt. Trianglarna "
        "visar lågpresterande (L), median (M) och toppkvartil (T). Ett uppslagsverk: inget "
        "som ritas här läses.",
        date=date.today().isoformat(),
        source={"kind": SOURCE, "del": "B_benchmark"},
    )
    for slug in branches(root):
        rows = kpi_rows(root, slug, values=True)
        if not rows:
            continue
        block = Block(id=f"b-{slug}", kind="slider", rows=rows, example=True)
        title = _branch_label(slug) or slug.replace("-", " ").capitalize()
        text = f"{len(rows)} nyckeltal. L = lågpresterande, M = median, T = toppkvartil."
        form.sections.append(Section(id=slug, title=title, text=text, blocks=[block]))
    if not form.sections:
        raise FormError(f"Hittar inga referensvärden under {root}/knowledge/B_benchmark.")
    return form


# --- the method, as an outline ------------------------------------------------

GROUPS = {"_gemensamt": "Gemensamt", "_diagnostik": "Diagnostik", "referenscase": "Referenscase"}
GROUP_ORDER = ["Gemensamt", "Lösningsområde", "Diagnostik", "Bransch", "Referenscase"]
SKIP_HEADINGS = ("referenser", "relaterade komponenter")
SUBS = 6  # sub-headings to a block
SHORTER = (" - metod", " - referensscenario", " - referenssscenario")
_MARKUP = re.compile(r"\*+|__|`|^>\s*", re.M)
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def _clean(text: str) -> str:
    """Markdown as plain text the PDF font can show."""
    text = _LINK.sub(r"\1", text)
    text = _MARKUP.sub("", text)
    text = text.replace("→", "->").replace("–", "-").replace("—", "-").replace("…", "...")
    text = "".join(c for c in text if ord(c) < 256)
    return re.sub(r"[ \t]+", " ", text).strip()


def _cut(text: str, limit: int) -> str:
    """``text`` to its first sentences within ``limit``, else to a word."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    stop = head.rfind(". ")
    if stop > limit * 0.4:
        return head[: stop + 1]
    return head[: head.rfind(" ")].rstrip(",;:") + "..."


def _lead(lines: list[str], limit: int) -> str:
    """How a passage opens: its first paragraph, or its first three points."""
    first: list[str] = []
    points: list[str] = []
    fenced = False
    for line in lines:
        line = line.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced or line.startswith(("|", "#", "---", "<")):
            if first or points:
                break
            continue
        point = re.match(r"(?:[-*]|\d+\.)\s+(.*)", line)
        if point and not first:
            if len(points) == 3:
                break
            points.append(point.group(1))
        elif not line:
            if first or points:
                break
        elif points:  # a point that goes on over the line
            points[-1] = f"{points[-1]} {line}"
        else:
            first.append(line)
    if points:
        cut = [_cut(_clean(x), limit // 2) for x in points]
        return "\n".join(f"- {x}" for x in cut if x)
    return _cut(_clean(" ".join(first)), limit)


def _front(text: str) -> tuple[dict[str, str], list[str]]:
    """The file's front matter and the lines after it."""
    lines = text.splitlines()
    meta: dict[str, str] = {}
    if lines[:1] == ["---"] and "---" in lines[1:]:
        end = lines.index("---", 1)
        for line in lines[1:end]:
            key, sep, value = line.partition(":")
            if sep:
                meta[key.strip()] = value.strip().strip("\"'")
        lines = lines[end + 1 :]
    return meta, lines


def outline(text: str, fallback: str) -> tuple[str, dict[str, str], list[Block]]:
    """A method file as its title, its front matter and a block per ``##``
    heading: how the passage opens, and under it each ``###`` with how it opens."""
    meta, lines = _front(text)
    title = meta.get("titel", "")
    parts: list[tuple[int, str, list[str]]] = []
    for line in lines:
        heading = re.match(r"(#{1,3})\s+(.*)", line)
        if heading:
            level, name = len(heading.group(1)), _clean(heading.group(2))
            if level == 1:
                title = title or name
            else:
                parts.append((level, name, []))
        elif parts:
            parts[-1][2].append(line)
    blocks: list[Block] = []
    skipping = False
    under = 0  # sub-headings in the last block
    for level, name, body in parts:
        skip = name.lower().startswith(SKIP_HEADINGS)
        if level == 2:
            skipping, under = skip, 0
            if not skip:
                blocks.append(Block(id="", kind="text", title=name, text=_lead(body, 320)))
        elif blocks and not skipping and not skip:
            if under == SUBS:  # a long passage goes on in a block of its own, to fit a page
                blocks.append(Block(id="", kind="text"))
                under = 0
            lead = _lead(body, 130).replace("\n- ", "; ").removeprefix("- ")
            line = f"- {name}" + (f": {lead}" if lead else "")
            blocks[-1].text = f"{blocks[-1].text}\n{line}".strip()
            under += 1
    for n, block in enumerate(blocks, start=1):
        block.id = f"m{n}"
    return _clean(title) or fallback, meta, blocks


def method(root: Path) -> Form:
    """Addcents metod: every method file in ai-doctor as an outline, to look
    things up in. Its definition, then each heading with how the passage under
    it opens. Read from the files as they are; nothing is rewritten or kept."""
    root = Path(root).expanduser()
    base = root / "knowledge" / "A_addcent"
    if not base.is_dir():
        raise FormError(f'"{root}" ser inte ut som en ai-doctor-mapp: knowledge/A_addcent saknas.')
    areas = {a["id"] for a in catalog.data()["area"]}
    found: list[tuple[int, str, Section]] = []
    for path in sorted(base.rglob("*.md")):
        folder = path.relative_to(base).parts[0]
        if path.name == "INDEX.md" or "_kallor" in path.parts or len(path.parts) == len(base.parts):
            continue
        group = GROUPS.get(folder) or ("Lösningsområde" if folder in areas else "Bransch")
        title, meta, blocks = outline(path.read_text("utf-8"), path.stem)
        if not blocks:
            continue
        facts = [group] + [
            f"{label} {meta[key]}"
            for key, label in (("status", "status"), ("uppdaterad", "uppdaterad"))
            if meta.get(key)
        ]
        section_id = "-".join(path.relative_to(base).with_suffix("").parts)
        for block in blocks:
            block.id = f"{section_id}-{block.id}"
        for ending in SHORTER:
            title = title.replace(ending, "")
        if group == "Referenscase":
            title = f"Case: {title}"
        section = Section(id=section_id, title=title, text=" · ".join(facts), blocks=blocks)
        found.append((GROUP_ORDER.index(group), title.lower(), section))
    if not found:
        raise FormError(f"Hittar inga metodfiler under {base}.")
    return Form(
        name="Addcents metod",
        title="Addcents metod",
        intro="Metodfilerna ur ai-doctor som utdrag: varje rubrik med hur stycket under den "
        "börjar. Ordningen är gemensam metod, lösningsområden, diagnostik, bransch och "
        "referenscase. Ett uppslagsverk: inget som ritas här läses.",
        date=date.today().isoformat(),
        source={"kind": SOURCE, "del": "A_addcent"},
        sections=[s for _, _, s in sorted(found, key=lambda x: x[:2])],
    )


# --- the clients, as an overview -----------------------------------------------

OPEN_CLASSES = ("oppen", "intern")  # of the others only branch and class are shown
CLASS_LABELS = {
    "oppen": "öppen",
    "intern": "intern",
    "personuppgift": "personuppgift",
    "kanslig-art9": "känslig (art. 9)",
}


def _client_class(folder: Path) -> str:
    """The client's class as ai-doctor reads it: the strictest when it is not set."""
    path = folder / ".klassificering"
    value = path.read_text("utf-8").strip().lower() if path.is_file() else ""
    return value if value in CLASS_LABELS else "kanslig-art9"


def _answers(path: Path) -> tuple[int, int]:
    """How many fields a ``svar_<omrade>.md`` answers and how many are gaps."""
    lines = [x for x in path.read_text("utf-8").splitlines() if x.startswith("**")]
    gaps = sum("KONSULT-LUCKA" in x for x in lines)
    return len(lines) - gaps, gaps


def _client_blocks(folder: Path, branch: str, labels: dict[str, str]) -> tuple[list[Block], str]:
    """What is known about the client in ``folder`` without opening its material,
    and its solution areas in words."""
    klass = _client_class(folder)

    def block(n: int, title: str, text: str) -> Block:
        return Block(id=f"{branch}-{folder.name}-{n}", kind="text", title=title, text=text)

    consent = "finns" if (folder / ".samtycke").is_file() else "finns inte"
    out = [
        block(1, "Bransch", _branch_label(branch) or branch.replace("-", " ").capitalize()),
        block(2, "Klassning", f"{CLASS_LABELS[klass]}. Registrerat samtycke {consent}."),
    ]
    if klass not in OPEN_CLASSES:
        out.append(block(3, "Övrigt", "Visas inte för den här klassningen."))
        return out, ""
    areas_file = folder / ".omraden"
    areas = (
        [x.strip() for x in areas_file.read_text("utf-8").splitlines() if x.strip()]
        if areas_file.is_file()
        else []
    )
    named = ", ".join(labels.get(a, a) for a in areas)
    out.append(block(3, "Lösningsområden", named or "Inga valda."))
    files = [p for p in folder.rglob("*") if p.is_file() and not p.name.startswith(".")]
    kinds: dict[str, int] = {}
    for p in files:
        kinds[p.suffix.lstrip(".").lower() or "utan ändelse"] = (
            kinds.get(p.suffix.lstrip(".").lower() or "utan ändelse", 0) + 1
        )
    listed = ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
    out.append(block(4, "Underlag", f"{len(files)} filer: {listed}." if files else "Inga filer."))
    answers = []
    for p in sorted(folder.glob("svar_*.md")):
        done, gaps = _answers(p)
        area = p.stem.removeprefix("svar_")
        answers.append(f"- {area}: {done} besvarade, {gaps} luckor")
    out.append(block(5, "Diagnostiksvar", "\n".join(answers) or "Inga ännu."))
    rounds = sorted(p.stem.removeprefix("platta_") for p in folder.glob("platta_*.md"))
    out.append(block(6, "Från plattan", ", ".join(rounds) or "Inget ännu."))
    return out, named


def clients(root: Path) -> Form:
    """Kunder: every client folder in ai-doctor with its branch, class, solution
    areas and what there is on it, counted. No file is quoted, and of a client
    classed as personal or sensitive data only the branch and class are shown."""
    root = Path(root).expanduser()
    base = root / "knowledge" / "C_customer"
    if not base.is_dir():
        raise FormError(f'"{root}" ser inte ut som en ai-doctor-mapp: knowledge/C_customer saknas.')
    labels = {a["id"]: a["label"] for a in catalog.data()["area"]}
    sections: list[Section] = []
    by_branch: dict[str, list[str]] = {}
    for folder in sorted(p for p in base.glob("*/*") if p.is_dir()):
        branch = folder.parent.name
        blocks, named = _client_blocks(folder, branch, labels)
        by_branch.setdefault(branch, []).append(folder.name + (f": {named}" if named else ""))
        sections.append(Section(id=f"{branch}-{folder.name}", title=folder.name, blocks=blocks))
    if not sections:
        raise FormError(f"Hittar inga kundmappar under {base}.")
    overview = [
        Block(
            id=f"oversikt-{branch}",
            kind="text",
            title=_branch_label(branch) or branch.replace("-", " ").capitalize(),
            text="\n".join(f"- {x}" for x in names),
        )
        for branch, names in by_branch.items()
    ]
    first = Section(
        id="oversikt",
        title="Per bransch",
        text=f"{len(sections)} kunder i {len(by_branch)} branscher.",
        blocks=overview,
    )
    return Form(
        name="Kunder",
        title="Kunder",
        intro="Kundmapparna i ai-doctor: bransch, klassning, lösningsområden och vad som finns, "
        "räknat. Inget ur kundernas material citeras. Ett uppslagsverk: inget som ritas här "
        "läses.",
        date=date.today().isoformat(),
        source={"kind": SOURCE, "del": "C_customer"},
        sections=[first, *sections],
    )


def contract(root: Path, area: str) -> list[dict]:
    path = Path(root) / "knowledge" / "A_addcent" / "_diagnostik" / f"{area}_datakontrakt.csv"
    rows = _rows(path)
    if not rows:
        raise FormError(f'Hittar inget datakontrakt för "{area}" ({path.name}).')
    return rows


def wording(root: Path, area: str) -> tuple[dict[str, str], dict[str, str]]:
    """ai-doctor's own question per field and heading per step, read from its
    script as data; empty when they are not there to read."""
    path = Path(root) / "scripts" / "gen_logikblad.py"
    questions: dict[str, str] = {}
    steps: dict[str, str] = {}
    try:
        tree = ast.parse(path.read_text("utf-8"))
    except (OSError, SyntaxError):
        return questions, steps
    for node in tree.body:
        named = isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "OMRADEN" for t in node.targets
        )
        if not named or not isinstance(node.value, ast.Dict):
            continue
        for key, value in zip(node.value.keys, node.value.values, strict=True):
            if getattr(key, "value", None) != area or not isinstance(value, ast.Dict):
                continue
            for k, v in zip(value.keys, value.values, strict=True):
                try:
                    part = ast.literal_eval(v)
                except ValueError:
                    continue
                if getattr(k, "value", None) == "fragor" and isinstance(part, dict):
                    questions = {str(a): str(b) for a, b in part.items()}
                if getattr(k, "value", None) == "steg" and isinstance(part, dict):
                    steps = {
                        str(a): str(b[0] if isinstance(b, tuple | list) else b)
                        for a, b in part.items()
                    }
    return questions, steps


def _options(unit: str) -> list[str]:
    unit = unit.strip()
    if "|" in unit:
        return [x.strip() for x in unit.split("|") if x.strip()]
    if unit.lower() == "ja/nej":
        return list(YES_NO)
    return []


def question_blocks(root: Path, area: str) -> list[Block]:
    """A card per step of the area's contract; the field names are the row ids."""
    questions, steps = wording(root, area)
    by_step: dict[str, list[Row]] = {}
    for r in contract(root, area):
        field = r["falt"].strip()
        options = _options(r.get("enhet", ""))
        label = questions.get(field) or r.get("definition", field)
        unit = r.get("enhet", "").strip()
        if not options and unit and unit != "fritext":
            label += f" ({unit})"
        row = Row(id=field, label=label, kind="choice" if options else "write", options=options)
        by_step.setdefault(r["steg"].strip(), []).append(row)
    return [
        Block(id="svar", kind="card", title=_step_title(step, steps), rows=rows)
        for step, rows in by_step.items()
    ]


def _step_title(step: str, steps: dict[str, str]) -> str:
    """'1. Säljprocessen': ai-doctor's heading without the signs the PDF font lacks."""
    name = "".join(c for c in steps.get(step, "") if ord(c) < 256).strip()
    return f"{step}. {name.capitalize()}" if name else f"Steg {step}"


def interview(root: Path, client: str, area: str = "") -> Form:
    """The interview form for an ai-doctor client, with the questions of the
    diagnostic ``area`` (saljpipeline, kundnojdhet, ...) when one is given."""
    c = find(root, client)
    known = {a["id"]: a["label"] for a in catalog.data()["area"]}
    axes = list(known.items()) + [(a, a) for a in c.areas if a not in known]
    form = catalog.client_form(
        c.slug,
        areas=axes,
        compare=compare_rows(c),
        questions=question_blocks(c.root, area) if area else None,
        questions_title=f"Frågor: {area}",
        source={"kind": SOURCE, "kund": c.slug, "bransch": c.branch, "omrade": area},
    )
    form.values["kund:bransch"] = _branch_label(c.branch)
    return form


def _branch_label(slug: str) -> str:
    """The cover's branch box for a branch slug, when the names match."""

    def bare(text: str) -> str:
        text = text.lower().translate(str.maketrans("åäö", "aao")).replace(" och ", " ")
        return "".join(c for c in text if c.isalnum())

    return next((x for x in catalog.data()["branches"] if bare(x) == bare(slug)), "")


# --- back into ai-doctor -----------------------------------------------------


def answers_markdown(root: Path, form: Form, today: str) -> tuple[str, int, int]:
    """``svar_<omrade>.md`` as ai-doctor's import writes it, with how many
    fields were answered and how many are gaps."""
    area = form.source["omrade"]
    questions, steps = wording(root, area)
    parts = [
        f"# Diagnostiksvar — {area}",
        "",
        f"> Insamlat på plattan med rmink, läst {today}. Obligatoriska fält utan svar står med "
        "sin luckmarkering.",
        "",
    ]
    answered = gaps = 0
    by_step: dict[str, list[str]] = {}
    for r in contract(root, area):
        field = r["falt"].strip()
        value = form.values.get(f"svar:{field}")
        value = YES_NO.get(value, value) if isinstance(value, str) else value
        question = questions.get(field) or r.get("definition", field)
        if value:
            answered += 1
            line = f"**{field}** ({question}): {value}"
        elif r.get("obligatorisk", "").strip() == "ja":
            gaps += 1
            line = f"**{field}** ({question}): {r.get('om_saknas', '').strip()}"
        else:
            continue
        by_step.setdefault(r["steg"].strip(), []).append(line)
    for step, lines in by_step.items():
        parts += [f"## {steps.get(step, f'Steg {step}')}", "", *lines, ""]
    return "\n".join(parts).rstrip() + "\n", answered, gaps


def _num(scale: Scale | None, value) -> str:
    if value is None:
        return ""
    return scale.text(value) if scale else number(value)


def summary_markdown(form: Form, today: str) -> str:
    """What ai-doctor has no fields for, as text it reads like any client file."""
    v = form.values
    out = [f"# Intervju på plattan — {form.client}", "", f"> Läst med rmink {today}, varv "
           f"r{form.revision:02d}. Kryss är nuläge och ring är önskat läge; värdena är lästa ur "
           "var märkena sitter.", ""]  # fmt: skip

    def table(title: str, head: list[str], rows: list[list[str]]) -> None:
        rows = [r for r in rows if any(c for c in r[1:])]
        if not rows:
            return
        out.extend([f"## {title}", "", "| " + " | ".join(head) + " |"])
        out.append("|" + "---|" * len(head))
        out.extend("| " + " | ".join(r) + " |" for r in rows)
        out.append("")

    def text(value_id: str) -> str:
        value = v.get(value_id, "")
        return ", ".join(value) if isinstance(value, list) else str(value)

    for block in form.blocks():
        if block.kind == "card" and block.id != "svar" and block.id != "init":
            rows = [[r.label, text(f"{block.id}:{r.id}")] for r in block.rows]
            table(block.title or "Kundkort", ["Fält", "Svar"], rows)
        if block.kind in ("radar", "slider") and block.dual:
            rows = []
            for r in block.rows:
                scale = r.scale or block.scale
                now, goal = v.get(f"{block.id}:{r.id}:{NOW}"), v.get(f"{block.id}:{r.id}:{GOAL}")
                gap = number(round(goal - now, 2)) if now is not None and goal is not None else ""
                refs = ", ".join(f"{x.label} {number(x.value)}" for x in r.references)
                rows.append([r.label, _num(scale, now), _num(scale, goal), gap, refs])
            title = "Mognad per område" if block.kind == "radar" else "Jämfört med branschen"
            table(title, ["Område", "Nuläge", "Önskat läge", "Gap", "Branschen"], rows)
        if block.kind == "grid" and block.id in ("kval", "kpi"):
            head = ["Rad"] + [c.label or "Svar" for c in block.columns]
            rows = [
                [r.label] + [text(f"{block.id}:{r.id}:{c.id}") for c in block.columns]
                for r in block.rows
            ]
            table("Kvalificering" if block.id == "kval" else "Nyckeltal", head, rows)

    rows = []
    for letter in catalog.data()["initiatives"]:
        place, span = v.get(f"matris:{letter}"), v.get(f"horisont:{letter}")
        cost, gain = v.get(f"kostnad:{letter}"), v.get(f"nytta:{letter}")
        rows.append([
            letter,
            text(f"init:{letter}"),
            text(f"prio:{letter}:betydelse"),
            text(f"prio:{letter}:varde"),
            text(f"prio:{letter}:tid"),
            text(f"poang:{letter}"),
            f"värde {number(place[1])}, insats {number(place[0])}" if place else "",
            f"månad {number(span[0])}-{number(span[1])}" if span else "",
            money(cost) if cost else "",
            money(gain) if gain else "",
            f"{number(round(cost / gain * 12, 1))} mån" if cost and gain else "",
            _num(catalog.scale("resurser"), v.get(f"resurser:{letter}")),
        ])  # fmt: skip
    table(
        "Initiativ",
        ["", "Namn", "Betydelse 1-5", "Värde 1-5", "Tid", "Poäng av 100", "Värde mot insats (0-10)",
         "Tidshorisont", "Kostnad", "Nytta per år", "Återbetalning", "Resurser"],
        rows,
    )  # fmt: skip
    return "\n".join(out).rstrip() + "\n"


def save(root: Path, form: Form, replace: bool = False) -> list[Path]:
    """Write the form's answers into the client's ai-doctor folder; returns the files."""
    if form.source.get("kind") != SOURCE:
        raise FormError(f'"{form.name}" kommer inte från ai-doctor.')
    c = find(root, form.source["kund"])
    today = date.today().isoformat()
    written = []
    if area := form.source.get("omrade"):
        target = c.folder / f"svar_{area}.md"
        if target.exists() and not replace:
            raise FormError(
                f"{target.name} finns redan i kundmappen. Kör med --replace för att skriva över."
            )
        text, _, _ = answers_markdown(c.root, form, today)
        target.write_text(text, encoding="utf-8")
        written.append(target)
    summary = c.folder / f"platta_{today}.md"
    summary.write_text(summary_markdown(form, today), encoding="utf-8")
    values = c.folder / f"platta_{today}.json"
    labels = form.labels()
    values.write_text(
        json.dumps(
            {
                "format": "rmink/form-values",
                "kund": c.slug,
                "varv": form.revision,
                "datum": today,
                "varden": [
                    {"id": k, "vad": labels.get(k.removesuffix(f":{NOW}").removesuffix(f":{GOAL}"),
                                                labels.get(k, "")), "varde": val}
                    for k, val in form.values.items()
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )  # fmt: skip
    return [*written, summary, values]
