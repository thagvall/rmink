"""Write a binder and put it on the tablet.

   rmink/
     Sigurd/
       <modell>/
         <modell> r02           the newest binder
         Tidigare/              earlier ones, where the transport can move them

A model is often a client's. A binder therefore goes over the cable or to a
folder on the computer; reMarkable's cloud is used only when asked for.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from rmink import cloud, transport
from rmink.devices import DeviceProfile
from rmink.drawing.workflow import ARCHIVE, RMINK_FOLDER, _move_into, make_folders, safe_name
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.sigurd.build import build_pdf
from rmink.sigurd.load import SigurdError
from rmink.sigurd.model import AREA, Binder, Model
from rmink.transport import CloudTransport, Transport

_REVISION = re.compile(r" r(\d\d)\b")


def folder(name: str) -> str:
    return "/".join([RMINK_FOLDER, AREA, safe_name(name)])


def revision_title(name: str, revision: int) -> str:
    return f"{safe_name(name)} r{revision:02d}"


def build_revision(
    model: Model,
    output: Path,
    device: DeviceProfile,
    name: str = "",
    revision: int = 1,
    today: dt.date | None = None,
    seed: int | None = None,
) -> tuple[Path, Binder]:
    """Write the binder to ``output``: a ``.pdf`` as it is, anything else as a ``.rmdoc``."""
    try:
        pdf, binder = build_pdf(model, device, revision, today, name)
    except ValueError as e:
        raise SigurdError(f"Pärmen får inte plats på {device.key}: sidan är för smal.") from e
    output = Path(output)
    if output.suffix == ".pdf":
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(pdf)
        return output, binder
    output = output.with_name(output.name + ".rmdoc") if output.suffix != ".rmdoc" else output
    uuids = UuidFactory(seed)
    author = uuids()
    pages = [RmdocPage(b"") for _ in binder.layout.pages]
    write_rmdoc(
        output,
        revision_title(binder.name, revision),
        pages,
        [str(uuids()) for _ in pages],
        author,
        device,
        str(uuids()),
        now_ms=0 if seed is not None else None,
        pdf=pdf,
    )
    return output, binder


def way(via: str | None, moln: bool = False) -> Transport:
    """The transport named, or the one in use; the cloud only with ``moln``."""
    try:
        found = transport.open(via) if via else transport.default()
    except transport.TransportError as e:
        raise SigurdError(str(e)) from e
    if found is None:
        raise SigurdError(
            "Ingen väg till plattan är vald. Ange --via usb eller --via folder:SÖKVÄG."
        )
    if isinstance(found, CloudTransport) and not moln:
        raise SigurdError(
            "Modellen skickas inte via reMarkables moln om du inte ber om det. "
            "Använd kabeln (--via usb) eller en mapp på datorn (--via folder:SÖKVÄG), "
            "eller lägg till --moln om modellen får ligga där."
        )
    return found


def next_revision(via: Transport, name: str) -> int:
    """One more than the newest binder of the model on the tablet; 1 if there is none."""
    try:
        entries = via.ls(folder(name))
    except (transport.TransportError, cloud.CloudError):
        return 1
    found = [int(m.group(1)) for e in entries if not e.folder and (m := _REVISION.search(e.name))]
    return max(found, default=0) + 1


def send(binder: Binder, path: Path, via: Transport) -> tuple[str, list[str]]:
    """Leave a binder in the model's folder. Returns its path there and the earlier
    binders that could not be moved to Tidigare: they are the user's to remove."""
    if path.suffix != ".rmdoc":
        raise SigurdError("Bara en .rmdoc-fil kan skickas till plattan.")
    where = folder(binder.name)
    try:
        entries = make_folders(via, where)
        title = revision_title(binder.name, binder.revision)
        sent = f"{where}/{via.put(path, folder=where, name=title)}"
    except (transport.TransportError, cloud.CloudError) as e:
        raise SigurdError(str(e)) from e
    left = []
    for name in sorted(e.name for e in entries if not e.folder and _REVISION.search(e.name)):
        if name == title:
            continue
        try:
            make_folders(via, f"{where}/{ARCHIVE}")
            _move_into(via, f"{where}/{name}", f"{where}/{ARCHIVE}", name)
        except (transport.TransportError, cloud.CloudError):
            left.append(name)
    return sent, left
