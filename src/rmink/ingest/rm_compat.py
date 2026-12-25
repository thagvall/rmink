"""Let rmscene read what newer firmware writes.

The tablet's firmware adds colour codes (a highlighter on rm2 writes 14), and
rmscene then gives up on the whole stroke, so the ink silently goes missing.
An unknown code reads as a highlight colour: the stroke's points are what matter,
and a colour the tablet really knows comes with its own ``color_rgba``.

The firmware also puts new fields last in blocks rmscene knows. rmscene reads what it
knows, steps over the rest and warns, once for every page read. Nothing of the ink is
lost, so that warning is only let through when debugging. A whole block that cannot be
read is another warning, and is still shown.

Importing this module is enough.
"""

from __future__ import annotations

import logging

from rmscene.scene_items import PenColor


def _unknown_color(cls: type[PenColor], value: object) -> PenColor:
    return cls.HIGHLIGHT


PenColor._missing_ = classmethod(_unknown_color)


def _not_new_fields(record: logging.LogRecord) -> bool:
    known = str(record.msg).startswith("Some data has not been read")
    return not known or logging.getLogger().isEnabledFor(logging.DEBUG)


logging.getLogger("rmscene.tagged_block_reader").addFilter(_not_new_fields)
