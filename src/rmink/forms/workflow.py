"""Write a form revision and put it on the tablet.

   rmink/
     Konsult/
       Metodkatalogen r01       no client: may go any way
       Nordviken/               a client: over the cable or to a folder, never the cloud
         Nordviken r01
         Nordviken r02          what r01 gave, to confirm or correct

A form with a client holds what the client said. It is not sent through the
reMarkable Cloud, whatever transport is the default.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf

from rmink import transport
from rmink.devices import DeviceProfile
from rmink.drawing.workflow import RMINK_FOLDER, make_folders, safe_name
from rmink.forms.build import build_pdf
from rmink.forms.model import AREA, Form
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.transport import CloudTransport, Transport

_REVISION = re.compile(r" r(\d\d)\b")


class FormError(Exception):
    """Something the user can act on; the message is in Swedish."""


def form_folder(form: Form) -> str:
    parts = [AREA] + ([form.client] if form.client else [])
    return "/".join([RMINK_FOLDER, *(safe_name(p) for p in parts)])


def revision_title(form: Form) -> str:
    return f"{safe_name(form.name)} r{form.revision:02d}"


def build_revision(
    form: Form, output: Path, device: DeviceProfile, seed: int | None = None
) -> Path:
    """Write the revision as a PDF ``.rmdoc`` with no ink on it."""
    pdf = build_pdf(form, device)
    count = pymupdf.open(stream=pdf, filetype="pdf").page_count
    uuids = UuidFactory(seed)
    author = uuids()
    output = Path(output).with_suffix(".rmdoc")
    write_rmdoc(
        output,
        revision_title(form),
        [RmdocPage(b"") for _ in range(count)],
        [str(uuids()) for _ in range(count)],
        author,
        device,
        str(uuids()),
        now_ms=0 if seed is not None else None,
        pdf=pdf,
    )
    return output


def check_way(form: Form, via: Transport) -> None:
    """A client's answers and ai-doctor's material stay off the reMarkable Cloud."""
    if not isinstance(via, CloudTransport):
        return
    if form.client:
        why = "innehåller kundens svar"
    elif form.source.get("kind") == "ai-doctor":
        why = "innehåller material ur ai-doctor"
    else:
        return
    raise FormError(
        f'"{form.name}" {why} och skickas inte via reMarkables moln. '
        "Använd kabeln (--via usb) eller en mapp på datorn (--via folder:SÖKVÄG)."
    )


def send(form: Form, path: Path, via: Transport) -> str:
    """Leave a revision in the form's folder; returns its path there."""
    check_way(form, via)
    folder = form_folder(form)
    make_folders(via, folder)
    return f"{folder}/{via.put(path, folder=folder, name=revision_title(form))}"


def latest(via: Transport, client: str) -> str:
    """The path of a client's newest revision on the tablet."""
    if isinstance(via, CloudTransport):
        raise FormError(
            "Kundens dokument hämtas inte via reMarkables moln. "
            "Använd kabeln (--via usb) eller en mapp på datorn (--via folder:SÖKVÄG)."
        )
    folder = "/".join([RMINK_FOLDER, AREA, safe_name(client)])
    try:
        entries = via.ls(folder)
    except transport.NotFoundError as e:
        raise FormError(f'Det finns ingen mapp "{folder}" på plattan.') from e
    revisions = [
        (int(m.group(1)), e.name)
        for e in entries
        if not e.folder and (m := _REVISION.search(e.name))
    ]
    if not revisions:
        raise FormError(f'Det finns inget dokument med varvnummer i "{folder}".')
    return f"{folder}/{max(revisions)[1]}"


READING = "lasning.json"


def ai_doctor_root(given: Path | None = None) -> Path:
    """Where ai-doctor is: ``given``, ``$RMINK_AI_DOCTOR``, or ``[ai-doctor]
    path`` in rmink's config file."""
    import os
    import tomllib

    if given:
        return Path(given).expanduser()
    if env := os.environ.get("RMINK_AI_DOCTOR"):
        return Path(env).expanduser()
    config = transport.config_path()
    if config.is_file():
        path = tomllib.loads(config.read_text("utf-8")).get("ai-doctor", {}).get("path")
        if path:
            return Path(path).expanduser()
    raise FormError(
        "Var ligger ai-doctor? Ange --ai-doctor MAPP, sätt RMINK_AI_DOCTOR eller skriv "
        f'[ai-doctor] path = "..." i {config}.'
    )


def finish(reading, texts: dict[str, str] | None, out: Path) -> tuple[Form, Path]:
    """Save a reading in the folder ``out``: the images of what was written,
    ``lasning.json`` with the form as its next revision, and that revision as a
    notebook. Returns the form and the notebook's path."""
    from rmink.devices import get_device
    from rmink.forms.read import apply

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    form = apply(reading, texts)
    images = []
    for n, w in enumerate(reading.written, start=1):
        name = f"skrivet-{n:02d}.png"
        (out / name).write_bytes(w.png)
        images.append({"id": w.id, "vad": w.what, "bild": name, "text": form.values.get(w.id, "")})
    path = build_revision(form, out / revision_title(form), get_device(form.device))
    (out / READING).write_text(
        json.dumps(
            {
                "format": "rmink/form-reading",
                "last": reading.name,
                "varden": reading.values,
                "skrivet": images,
                "otydligt": [{"id": u.id, "vad": u.what, "varfor": u.why} for u in reading.unclear],
                "noteringar": reading.notes,
                "form": json.loads(form.model_dump_json()),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return form, path


def saved_form(path: Path) -> Form:
    """The form in a ``lasning.json``, or in the folder that holds one."""
    path = Path(path)
    path = path / READING if path.is_dir() else path
    if not path.is_file():
        raise FormError(f"Hittar ingen läsning i {path}.")
    return Form.model_validate(json.loads(path.read_text("utf-8"))["form"])
