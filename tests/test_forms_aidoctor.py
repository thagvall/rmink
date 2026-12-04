"""Forms from a made-up ai-doctor folder, and the answers written back into it."""

# ruff: noqa: E501 - the contract rows are as wide as ai-doctor's own

import json

import pytest

from rmink.devices import get_device
from rmink.forms import aidoctor, workflow
from rmink.forms.build import build_pdf
from rmink.forms.read import apply, read_form
from rmink.forms.selftest import ink_for, notebook

RM2 = get_device("rm2")

CONTRACT = """steg,falt,definition,enhet,period,segmentering,kalla_hos_kund,obligatorisk,jamfors_mot,om_saknas
1,kanal,Hur försäljningen sker,saljare|digital|blandad,nuläge,total,Samtal,ja,internt,[KONSULT-LUCKA: kanal oklar]
1,har_process,Finns en definierad process,ja/nej,nuläge,total,Samtal,ja,internt,[KONSULT-LUCKA: process okänd]
1,steg_i_processen,Stegen i ordning,fritext,nuläge,total,Samtal,ja,internt,[KONSULT-LUCKA: steg saknas]
2,antal_affarer,Antal öppna affärer,antal,nuläge,total,CRM,nej,internt,
"""
BENCHMARK = """kpi,enhet,lågpresterande,median,topp_kvartil,källa
Vunna affärer,%,25,40,60,Påhittad källa 2026
Ledtid offert,dagar,30,14,5,Påhittad källa 2026
Saknar tal,%,låg,medel,hög,Påhittad
"""
SCRIPT = """OMRADEN = {
    "salj": {
        "rubrik": "x",
        "steg": {"1": ("① PROCESSEN", "under"), "2": ("② BASLINJE", "under")},
        "fragor": {"kanal": "Säljer ni genom säljare, digitalt eller båda?"},
    },
}
"""


@pytest.fixture
def root(tmp_path):
    k = tmp_path / "ad" / "knowledge"
    (k / "A_addcent" / "_diagnostik").mkdir(parents=True)
    (k / "A_addcent" / "_diagnostik" / "salj_datakontrakt.csv").write_text(CONTRACT, "utf-8")
    (k / "B_benchmark" / "energi").mkdir(parents=True)
    (k / "B_benchmark" / "energi" / "benchmark_kpi_tabell.csv").write_text(BENCHMARK, "utf-8")
    (k / "C_customer" / "energi" / "nordviken").mkdir(parents=True)
    (k / "C_customer" / "energi" / "nordviken" / ".omraden").write_text("forsaljning\n", "utf-8")
    (tmp_path / "ad" / "scripts").mkdir()
    (tmp_path / "ad" / "scripts" / "gen_logikblad.py").write_text(SCRIPT, "utf-8")
    return tmp_path / "ad"


def test_the_client_is_found_with_branch_and_areas(root):
    c = aidoctor.find(root, "nordviken")
    assert (c.branch, c.areas) == ("energi", ["forsaljning"])
    with pytest.raises(workflow.FormError, match="Hittar ingen kundmapp"):
        aidoctor.find(root, "ingen")
    with pytest.raises(workflow.FormError, match="ser inte ut som en ai-doctor-mapp"):
        aidoctor.find(root / "scripts", "nordviken")


def test_reference_values_become_scales_with_marks(root):
    rows = aidoctor.compare_rows(aidoctor.find(root, "nordviken"))
    assert [r.label for r in rows] == ["Vunna affärer", "Ledtid offert"]  # the third has no numbers
    assert [(x.label, x.value) for x in rows[0].references] == [("L", 25), ("M", 40), ("T", 60)]
    assert rows[0].scale.ticks == [0, 25, 50, 75, 100]
    assert rows[1].scale.ticks[-1] >= 30 and rows[1].scale.unit == "dagar"
    assert rows[0].note == "Källa: Påhittad källa 2026"


def test_the_contract_becomes_cards_with_its_field_names(root):
    blocks = aidoctor.question_blocks(root, "salj")
    assert [b.title for b in blocks] == ["1. Processen", "2. Baslinje"]
    kanal, process, steg = blocks[0].rows
    assert kanal.label == "Säljer ni genom säljare, digitalt eller båda?"  # ai-doctor's wording
    assert (kanal.kind, kanal.options) == ("choice", ["saljare", "digital", "blandad"])
    assert process.options == ["Ja", "Nej", "Vet ej"]
    assert (steg.kind, steg.label) == ("write", "Stegen i ordning")
    assert blocks[1].rows[0].label == "Antal öppna affärer (antal)"
    with pytest.raises(workflow.FormError, match="inget datakontrakt"):
        aidoctor.question_blocks(root, "finns-inte")


def test_the_form_has_the_client_and_never_the_cloud(root):
    form = aidoctor.interview(root, "nordviken", "salj")
    assert form.client == "nordviken"
    assert form.source == {
        "kind": "ai-doctor",
        "kund": "nordviken",
        "bransch": "energi",
        "omrade": "salj",
    }
    assert form.values["kund:bransch"] == "Energi"
    assert [s.id for s in form.sections][:5] == ["kund", "kontakter", "mognad", "jamfor", "fragor"]


def test_answers_go_back_into_the_client_folder(root, tmp_path):
    form = aidoctor.interview(root, "nordviken", "salj")
    pdf = build_pdf(form, RM2)
    drawn = {
        "svar:kanal": "blandad", "svar:har_process": "Ja",
        "radar:forsaljning:nu": 2.0, "radar:forsaljning:mal": 4.0,
        "jamfor:k1:nu": 30, "jamfor:k1:mal": 50,
        "prio:A:betydelse": "5", "poang:A": 100, "matris:A": [3.0, 8.0], "horisont:A": [0, 6],
        "kostnad:A": 800_000, "nytta:A": 2_400_000, "resurser:A": 2.0,
    }  # fmt: skip
    reading = read_form(notebook(pdf, ink_for(form, drawn, RM2), RM2))
    assert reading.unclear == []
    done, _ = workflow.finish(reading, {"init:A": "Nytt kundregister"}, tmp_path / "las")
    files = aidoctor.save(root, workflow.saved_form(tmp_path / "las"))
    folder = root / "knowledge" / "C_customer" / "energi" / "nordviken"
    assert [f.parent for f in files] == [folder] * 3

    svar = (folder / "svar_salj.md").read_text("utf-8")
    assert svar.startswith("# Diagnostiksvar — salj\n")
    assert "## ① PROCESSEN" in svar
    assert "**kanal** (Säljer ni genom säljare, digitalt eller båda?): blandad" in svar
    assert "**har_process** (Finns en definierad process): ja" in svar
    assert "**steg_i_processen** (Stegen i ordning): [KONSULT-LUCKA: steg saknas]" in svar
    assert "antal_affarer" not in svar  # not required and not answered

    summary = next(f for f in files if f.name.startswith("platta_") and f.suffix == ".md")
    text = summary.read_text("utf-8")
    assert "| Försäljning | 2 | 4 | 2 |" in text
    assert "| Vunna affärer | 30 % | 50 % | 20 | L 25, M 40, T 60 |" in text
    assert "| A | Nytt kundregister | 5 |" in text
    assert "800 tkr | 2,4 Mkr | 4 mån | 2 heltid |" in text
    values = json.loads(next(f for f in files if f.suffix == ".json").read_text("utf-8"))
    assert {"id": "matris:A", "vad": "A Nytt kundregister", "varde": [3.0, 8.0]} in values["varden"]

    with pytest.raises(workflow.FormError, match="finns redan"):
        aidoctor.save(root, done)
    aidoctor.save(root, done, replace=True)


def test_a_form_from_elsewhere_is_not_saved_to_ai_doctor(root):
    from rmink.forms import catalog

    with pytest.raises(workflow.FormError, match="kommer inte från ai-doctor"):
        aidoctor.save(
            root, apply(read_form(notebook(build_pdf(f := catalog.example(), RM2), {}, RM2)))
        )
    assert f.client == "Nordviken"


def test_where_ai_doctor_is(root, monkeypatch):
    assert workflow.ai_doctor_root(root) == root
    monkeypatch.setenv("RMINK_AI_DOCTOR", str(root))
    assert workflow.ai_doctor_root() == root
    monkeypatch.delenv("RMINK_AI_DOCTOR")
    with pytest.raises(workflow.FormError, match="Var ligger ai-doctor"):
        workflow.ai_doctor_root()


def test_the_reference_has_a_section_per_branch_and_is_not_read(root):
    from rmink.transport import CloudTransport

    extra = root / "knowledge" / "B_benchmark" / "telekom"
    extra.mkdir()
    (extra / "benchmark_kpi_tabell.csv").write_text(
        "kpi,enhet,lågpresterande,median,topp_kvartil,källa\nSKI telekom,index,,62.4,,SKI 2025\n",
        "utf-8",
    )
    (root / "knowledge" / "B_benchmark" / "_gemensamt").mkdir()
    form = aidoctor.reference(root)
    assert [s.title for s in form.sections] == ["Energi", "Telekom"]
    assert form.client == "" and form.source["kind"] == "ai-doctor"
    won = form.sections[0].blocks[0].rows[0]
    assert won.note == "L 25 · M 40 · T 60 % · Källa: Påhittad källa 2026"
    only_median = form.sections[1].blocks[0].rows[0]
    assert [(x.label, x.value) for x in only_median.references] == [("M", 62.4)]
    pdf = build_pdf(form, RM2)
    assert all(b.example for b in form.blocks())
    assert read_form(notebook(pdf, {}, RM2)).values == {}
    with pytest.raises(workflow.FormError, match="material ur ai-doctor"):
        workflow.check_way(form, CloudTransport("token"))


def test_branch_folders_get_their_names():
    names = {s: aidoctor._branch_label(s) for s in ("retail-ehandel", "bank-finans", "okand")}
    assert names == {
        "retail-ehandel": "Retail och e-handel",
        "bank-finans": "Bank och finans",
        "okand": "",
    }


METHOD = """---
titel: Försäljning – metod
status: utkast
uppdaterad: 2026-11-18
---

# Försäljning – metod

## Definition
Addcents metod för **Försäljning**: hur en säljmotor utformas. Den styrs med KPI:er.

## Generisk modell

### Förmågor
- **CRM** — stöd som visar kunddata.
- **CPQ** — konfigurera och offerera.

### Säljprocess
Mål: vinna affärer. Se [mallen](../mall.md).

| kolumn | kolumn |
|---|---|

## Referenser
- en länk

### Under referenser
Ska inte med.
"""


def test_a_method_file_becomes_an_outline(root):
    title, meta, blocks = aidoctor.outline(METHOD, "fil")
    assert (title, meta["status"]) == ("Försäljning - metod", "utkast")
    assert [b.title for b in blocks] == ["Definition", "Generisk modell"]
    assert blocks[0].text == (
        "Addcents metod för Försäljning: hur en säljmotor utformas. Den styrs med KPI:er."
    )
    assert blocks[1].text == (
        "- Förmågor: CRM - stöd som visar kunddata.; CPQ - konfigurera och offerera.\n"
        "- Säljprocess: Mål: vinna affärer. Se mallen."
    )


def test_the_method_document_is_ordered_and_stays_off_the_cloud(root):
    from rmink.transport import CloudTransport

    a = root / "knowledge" / "A_addcent"
    (a / "forsaljning").mkdir()
    (a / "forsaljning" / "forsaljning_metod.md").write_text(METHOD, "utf-8")
    (a / "referenscase").mkdir()
    case = METHOD.replace("Försäljning – metod", "Bostad – referensscenario (kundresa)")
    (a / "referenscase" / "bostad_scenario.md").write_text(case, "utf-8")
    (a / "_gemensamt").mkdir()
    (a / "_gemensamt" / "roller.md").write_text(
        "# Roller\n\n## Köproller\nVem som köper.\n", "utf-8"
    )
    (a / "_gemensamt" / "_kallor").mkdir()
    (a / "_gemensamt" / "_kallor" / "original.md").write_text("## Ska inte med\nx\n", "utf-8")
    (a / "INDEX.md").write_text("# Index\n\n## Innehåll\nx\n", "utf-8")
    form = aidoctor.method(root)
    assert [s.title for s in form.sections] == ["Roller", "Försäljning", "Case: Bostad (kundresa)"]
    assert form.sections[1].text == "Lösningsområde · status utkast · uppdaterad 2026-11-18"
    assert form.client == "" and form.source == {"kind": "ai-doctor", "del": "A_addcent"}
    build_pdf(form, RM2)
    assert all(b.rect[3] <= 596.4 - 14 for b in form.blocks())
    with pytest.raises(workflow.FormError, match="material ur ai-doctor"):
        workflow.check_way(form, CloudTransport("token"))


def test_the_client_overview_counts_and_does_not_quote(root):
    from rmink.transport import CloudTransport

    c = root / "knowledge" / "C_customer"
    nord = c / "energi" / "nordviken"
    (nord / ".klassificering").write_text("oppen\n", "utf-8")
    (nord / "svar_salj.md").write_text(
        "# Diagnostiksvar\n\n**kanal** (fråga): HEMLIGT SVAR\n**steg** (fråga): [KONSULT-LUCKA: x]\n",
        "utf-8",
    )
    (nord / "platta_2026-12-03.md").write_text("# Intervju\n", "utf-8")
    (nord / "anteckningar.pdf").write_bytes(b"%PDF")
    secret = c / "energi" / "sydkraft"
    secret.mkdir()  # no class set: the strictest
    (secret / ".omraden").write_text("kundservice\n", "utf-8")
    (secret / "avtal.md").write_text("x", "utf-8")
    form = aidoctor.clients(root)
    assert [s.title for s in form.sections] == ["Per bransch", "nordviken", "sydkraft"]
    assert form.sections[0].text == "2 kunder i 1 branscher."
    assert form.sections[0].blocks[0].text == "- nordviken: Försäljning\n- sydkraft"
    shown = {b.title: b.text for b in form.sections[1].blocks}
    assert shown == {
        "Bransch": "Energi",
        "Klassning": "öppen. Registrerat samtycke finns inte.",
        "Lösningsområden": "Försäljning",
        "Underlag": "3 filer: 2 md, 1 pdf.",
        "Diagnostiksvar": "- salj: 1 besvarade, 1 luckor",
        "Från plattan": "2026-12-03",
    }
    hidden = {b.title: b.text for b in form.sections[2].blocks}
    assert hidden == {
        "Bransch": "Energi",
        "Klassning": "känslig (art. 9). Registrerat samtycke finns inte.",
        "Övrigt": "Visas inte för den här klassningen.",
    }
    everything = form.model_dump_json()
    assert "HEMLIGT" not in everything and "avtal" not in everything
    build_pdf(form, RM2)
    with pytest.raises(workflow.FormError, match="material ur ai-doctor"):
        workflow.check_way(form, CloudTransport("token"))


def test_a_point_that_goes_on_over_the_line_is_kept_whole():
    text = (
        "# T\n\n## Luckor\n\n- Inte prövat mot kunder än. Det har bara använts i\n"
        "  testleveranser.\n- Nästa punkt.\n"
    )
    _, _, blocks = aidoctor.outline(text, "t")
    assert blocks[0].text == (
        "- Inte prövat mot kunder än. Det har bara använts i testleveranser.\n- Nästa punkt."
    )
