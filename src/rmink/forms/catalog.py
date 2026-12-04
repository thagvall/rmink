"""The method catalogue and a client's interview form, from the same building blocks.

The catalogue has a section per method with a filled-in example and an empty
copy to try, so it is both the consultant's reference and the sheet that shows
on the tablet that the reading holds. A client's form strings the same blocks
together. The wording, lists and scales are in ``data/konsult.toml``.
"""

from __future__ import annotations

import tomllib
from datetime import date
from functools import cache
from importlib import resources

from rmink.forms.model import Block, Column, Form, Reference, Row, Section
from rmink.forms.scale import Scale

LEVEL_OPTIONS = ["1", "2", "3", "4", "5"]


@cache
def data() -> dict:
    text = resources.files("rmink.forms").joinpath("data/konsult.toml").read_text("utf-8")
    return tomllib.loads(text)


def scale(name: str) -> Scale:
    return Scale(**data()["scale"][name])


def _initiatives(names: str = "init") -> list[Row]:
    return [Row(id=x, label=x, name_from=f"{names}:{x}") for x in data()["initiatives"]]


def _growing(block: Block) -> Block:
    """A block with a row per initiative: it shows those in use and the next free ones."""
    block.grows = block.rows[0].name_from.rpartition(":")[0]
    return block


# --- the building blocks -----------------------------------------------------


def kund(block_id: str = "kund") -> Block:
    d = data()
    rows = [
        Row(id="namn", label="Företag"),
        Row(id="bransch", label="Bransch", kind="choice", options=d["branches"]),
        Row(id="omsattning", label="Omsättning per år", kind="choice", options=d["turnover"]),
        Row(id="anstallda", label="Anställda", kind="choice", options=d["staff"]),
        Row(id="modell", label="Säljer till", kind="choice", options=d["model"]),
        Row(id="deltagare", label="Datum och deltagare", lines=2),
    ]
    return Block(id=block_id, kind="card", rows=rows)


def kontakt(block_id: str = "kontakt", title: str = "") -> Block:
    d = data()
    rows = [
        Row(id="namn", label="Namn"),
        Row(id="roll", label="Roll och ansvar"),
        Row(id="inflytande", label="Inflytande", kind="choice", options=d["influence"]),
        Row(id="installning", label="Inställning", kind="choice", options=d["attitude"]),
    ]
    return Block(id=block_id, kind="card", title=title, rows=rows)


def init(block_id: str = "init") -> Block:
    rows = [
        Row(id=x, label=f"{x}  Initiativets namn och vem som äger det")
        for x in data()["initiatives"]
    ]
    return Block(id=block_id, kind="card", rows=rows, grows=block_id)


def steg(block_id: str, rows: list[Row]) -> Block:
    columns = [Column(id="niva", label="Nivå", options=LEVEL_OPTIONS)]
    return Block(id=block_id, kind="grid", rows=rows, columns=columns)


def lage(block_id: str, rows: list[Row]) -> Block:
    return Block(id=block_id, kind="slider", rows=rows, scale=scale("niva"), dual=True)


def jamfor(block_id: str, rows: list[Row]) -> Block:
    return Block(id=block_id, kind="slider", rows=rows, dual=True)


def storlek(block_id: str = "storlek") -> Block:
    rows = [
        Row(id="kostnad", label="Vad kostar det?", scale=scale("pengar")),
        Row(id="tid", label="Hur lång tid tar det?", scale=scale("tid")),
        Row(id="resurser", label="Hur många behövs?", scale=scale("resurser")),
    ]
    return Block(id=block_id, kind="slider", rows=rows)


def per_initiative(block_id: str, title: str, of: str, rows: list[Row]) -> Block:
    """One mark per initiative on the scale named ``of``."""
    return _growing(Block(id=block_id, kind="slider", title=title, rows=rows, scale=scale(of)))


def prio(block_id: str, rows: list[Row]) -> Block:
    columns = [
        Column(id="betydelse", label="Betydelse", options=LEVEL_OPTIONS),
        Column(id="varde", label="Värde", options=LEVEL_OPTIONS),
        Column(id="tid", label="Tid", options=data()["duration"]),
    ]
    return _growing(Block(id=block_id, kind="grid", rows=rows, columns=columns))


def sortera(block_id: str, rows: list[Row]) -> Block:
    """Must, should, could, not now: one cross per thing."""
    columns = [Column(id="val", label="", options=data()["sorting"])]
    return _growing(Block(id=block_id, kind="grid", sorted=True, rows=rows, columns=columns))


def trappa(block_id: str, rows: list[Row]) -> Block:
    """Stairs of maturity: the five levels as steps, a cross for today and a ring for the goal."""
    steps = [level.partition(" ")[2] for level in data()["levels"]]
    return Block(id=block_id, kind="stairs", rows=rows, steps=steps, dual=True)


def belaggning(block_id: str, rows: list[Row]) -> Block:
    """Full-time people per initiative and quarter, added up per quarter."""
    d = data()
    columns = [Column(id=f"k{n}", label=f"Kvartal {n}", options=d["load"]) for n in range(1, 5)]
    return _growing(
        Block(
            id=block_id, kind="grid", sums=True, total_label="Summa heltid", rows=rows,
            columns=columns,
        )
    )  # fmt: skip


def poang(block_id: str, rows: list[Row]) -> Block:
    return _growing(Block(id=block_id, kind="alloc", rows=rows))


def matris(block_id: str, rows: list[Row]) -> Block:
    corners = ["Snabba vinster", "Stora satsningar", "Småsaker", "Tveksamma"]
    return _growing(
        Block(id=block_id, kind="matrix", rows=rows, x="Insats", y="Värde", corners=corners)
    )


def radar(block_id: str = "radar", areas: list[tuple[str, str]] | None = None) -> Block:
    areas = areas or [(a["id"], a["label"]) for a in data()["area"]]
    rows = [Row(id=i, label=label) for i, label in areas]
    return Block(id=block_id, kind="radar", rows=rows, scale=scale("niva"), dual=True)


def horisont(block_id: str, rows: list[Row]) -> Block:
    return _growing(Block(id=block_id, kind="timeline", rows=rows, scale=scale("horisont")))


def kval(block_id: str, questions: list[str] | None = None) -> Block:
    questions = questions or data()["qualification"]
    rows = [Row(id=str(i + 1), label=q) for i, q in enumerate(questions)]
    columns = [Column(id="svar", label="", options=data()["yes_no"])]
    return Block(id=block_id, kind="grid", rows=rows, columns=columns)


def varme(block_id: str = "varme", areas: list[tuple[str, str]] | None = None) -> Block:
    """A heat map: how much it chafes, per area and side of the work."""
    d = data()
    areas = areas or [(a["id"], a["label"]) for a in d["area"]]
    rows = [Row(id=i, label=label) for i, label in areas]
    columns = [Column(id=c["id"], label=c["label"], options=d["heat"]) for c in d["side"]]
    return Block(
        id=block_id, kind="grid", heat=True, rows=rows, columns=columns, help=d["heat_help"]
    )


def kpi(block_id: str = "kpi", count: int = 6) -> Block:
    d = data()
    columns = [
        Column(id="kpi", label="Nyckeltal", width=135),
        Column(id="nu", label="I dag", width=62),
        Column(id="mal", label="Mål", width=62),
        Column(id="sakerhet", label="Säkerhet", options=d["certainty"]),
    ]
    rows = [Row(id=str(i + 1), label=str(i + 1)) for i in range(count)]
    return Block(id=block_id, kind="grid", rows=rows, columns=columns, help=d["certainty_help"])


def levels_text() -> str:
    return "\n".join(data()["levels"])


# --- the catalogue -----------------------------------------------------------


def _method_block(method: str, block_id: str, names: str) -> Block:
    """The block that shows ``method`` in the catalogue."""
    few = _initiatives(names)
    samples = [
        Row(id="1", label="Vi följer upp affärer på samma sätt"),
        Row(id="2", label="Vi vet varför vi vinner och förlorar"),
        Row(id="3", label="Prognosen går att lita på"),
    ]
    compare = [
        Row(
            id="1", label="Kunder som stannar kvar", note="Påhittade tal, för att visa metoden",
            scale=scale("procent"),
            references=[
                Reference(label="L", value=70), Reference(label="M", value=82),
                Reference(label="T", value=93),
            ],
        ),
        Row(
            id="2", label="Vunna affärer av offererade", scale=scale("procent"),
            references=[
                Reference(label="L", value=15), Reference(label="M", value=25),
                Reference(label="T", value=40),
            ],
        ),
    ]  # fmt: skip
    makers = {
        "kund": lambda: kund(block_id),
        "kontakt": lambda: kontakt(block_id),
        "init": lambda: init(block_id),
        "steg": lambda: steg(block_id, samples),
        "lage": lambda: lage(block_id, samples[:2]),
        "jamfor": lambda: jamfor(block_id, compare),
        "storlek": lambda: storlek(block_id),
        "prio": lambda: prio(block_id, few),
        "poang": lambda: poang(block_id, few),
        "sortera": lambda: sortera(block_id, few),
        "trappa": lambda: trappa(block_id, samples[:1]),
        "belaggning": lambda: belaggning(block_id, few),
        "matris": lambda: matris(block_id, few),
        "radar": lambda: radar(block_id),
        "varme": lambda: varme(block_id),
        "horisont": lambda: horisont(block_id, few),
        "kval": lambda: kval(block_id, data()["qualification"][:3]),
        "kpi": lambda: kpi(block_id, 2),
    }
    return makers[method]()


def catalogue() -> Form:
    """Metodkatalogen: every method with an example and a copy to try."""
    d = data()
    form = Form(
        name="Metodkatalogen",
        title="Metodkatalogen",
        intro="Ett sätt att fråga per sida. Överst ett ifyllt exempel att titta på, under det "
        "eller på nästa sida en tom att prova på: det är bara den som läses. Läs tillbaka med "
        "rmink form read och jämför med det du ritade.",
        date=date.today().isoformat(),
    )
    for m in d["method"]:
        example = _method_block(m["id"], f"{m['id']}-ex", "init-ex")
        example.title, example.example = "Exempel (bara att titta på)", True
        own = _method_block(m["id"], m["id"], "init")
        own.title = "Prova själv"
        for key, value in m.get("example", {}).items():
            form.values[f"{example.id}:{key}"] = value
        text = m["text"]
        if m["id"] == "radar":
            text += "\n" + levels_text()
        form.sections.append(
            Section(id=m["id"], title=m["title"], text=text, blocks=[example, own])
        )
    coming = Block(id="kommer", kind="text", text="\n".join(f"- {c}" for c in d["coming"]))
    form.sections.append(
        Section(
            id="kommer", title="Kommer", blocks=[coming],
            text="Fler sätt att fråga som byggs på samma läsning:",
        )
    )  # fmt: skip
    return form


# --- a client's form ---------------------------------------------------------


def client_form(
    client: str,
    areas: list[tuple[str, str]] | None = None,
    compare: list[Row] | None = None,
    questions: list[Block] | None = None,
    questions_title: str = "Frågor",
    source: dict[str, str] | None = None,
) -> Form:
    """The interview form for ``client``. ``compare`` are scale rows with a
    branch's reference values; ``questions`` are cards of questions to answer."""
    things = _initiatives()
    form = Form(
        name=client,
        title=f"Intervju: {client}",
        client=client,
        intro="Underlag för intervjun. Hoppa mellan sidorna från innehållet. Det som fylls i "
        "läses tillbaka, och nästa varv visar svaren som diagram att bekräfta eller rätta.",
        date=date.today().isoformat(),
        source=source or {},
    )

    def add(section_id: str, title: str, blocks: list[Block], text: str = "") -> None:
        form.sections.append(Section(id=section_id, title=title, text=text, blocks=blocks))

    add("kund", "Kundkort", [kund()])
    add(
        "kontakter",
        "Kontakter",
        [kontakt("kontakt1", "Kontakt 1"), kontakt("kontakt2", "Kontakt 2")],
    )
    add(
        "mognad", "Mognad per område", [radar("radar", areas)],
        "Kryss för nuläget och ring för önskat läge på varje axel.\n" + levels_text(),
    )  # fmt: skip
    if compare:
        add(
            "jamfor", "Jämfört med branschen", [jamfor("jamfor", compare)],
            "Trianglarna visar branschens lågpresterande (L), median (M) och toppkvartil (T). "
            "Kryss där ni är i dag, ring där ni vill vara.",
        )  # fmt: skip
    if questions:
        add("fragor", questions_title, questions)
    add("kval", "Kvalificering", [kval("kval")])
    add("kpi", "Nyckeltal", [kpi()])
    add(
        "initiativ", "Initiativ", [init()],
        "Ge varje initiativ en bokstav. Ett nytt initiativ tar nästa lediga bokstav. Namnet kan "
        "också skrivas på den prickade linjen bredvid bokstaven på sidorna som följer.",
    )  # fmt: skip
    add("prio", "Betydelse, värde och tid", [prio("prio", things)], "Tre kryss per rad.")
    add(
        "poang", "Fördela 100 poäng", [poang("poang", things)],
        "Var gör pengarna mest nytta? Kryssa tio rutor sammanlagt.",
    )  # fmt: skip
    add(
        "matris", "Värde mot insats", [matris("matris", things)],
        "Dra ett streck från bokstavens prick till platsen i rutan.",
    )  # fmt: skip
    add(
        "horisont", "Tidshorisont", [horisont("horisont", things)],
        "Dra ett streck per initiativ från start till slut.",
    )  # fmt: skip
    add(
        "pengar", "Pengar och resurser",
        [
            per_initiative("kostnad", "Vad kostar det att genomföra?", "pengar", things),
            per_initiative("nytta", "Vad är det värt per år?", "pengar", things),
            per_initiative("resurser", "Hur många behövs?", "resurser", things),
        ],
        "Ett kryss per rad.",
    )  # fmt: skip
    return form


def example() -> Form:
    """A made-up client, to see a whole form without anyone's material."""
    compare = [
        Row(
            id="kvar", label="Kunder som stannar kvar", note="Påhittade tal",
            scale=scale("procent"),
            references=[
                Reference(label="L", value=70), Reference(label="M", value=82),
                Reference(label="T", value=93),
            ],
        ),
        Row(
            id="vunna", label="Vunna affärer av offererade", note="Påhittade tal",
            scale=scale("procent"),
            references=[
                Reference(label="L", value=15), Reference(label="M", value=25),
                Reference(label="T", value=40),
            ],
        ),
    ]  # fmt: skip
    return client_form("Nordviken", compare=compare)
