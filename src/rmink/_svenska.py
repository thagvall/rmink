"""The frame around the command line's help, in Swedish.

Typer and Click print a few words of their own ("Usage", "Options", "Show this
message and exit."). They pass every one through gettext, so the words are
swapped here, once, when the command line is imported.
"""

from __future__ import annotations

WORDS = {
    "Usage:": "Användning:",
    "Usage: ": "Användning: ",
    "Options": "Flaggor",
    "Commands": "Kommandon",
    "Arguments": "Argument",
    "Error": "Fel",
    "Error: {message}": "Fel: {message}",
    "Aborted.": "Avbrutet.",
    "Aborted!": "Avbrutet!",
    "(deprecated) ": "(föråldrad) ",
    "[default: {}]": "[standard: {}]",
    "[env var: {}]": "[miljövariabel: {}]",
    "[required]": "[krävs]",
    "Show this message and exit.": "Visa den här hjälpen och avsluta.",
    "Show the version and exit.": "Visa versionen och avsluta.",
    "Try [blue]'{command_path} {help_option}'[/] for help.": (
        "Skriv [blue]'{command_path} {help_option}'[/] för hjälp."
    ),
    "Try '{command_path} {help_option}' for help.": (
        "Skriv '{command_path} {help_option}' för hjälp."
    ),
    "Missing command.": "Kommando saknas.",
    "No such command {name!r}.": "Kommandot {name!r} finns inte.",
    "No such option {name!r}.": "Flaggan {name!r} finns inte.",
    "Missing parameter: {param_name}": "Parameter saknas: {param_name}",
    "Missing argument": "Argument saknas",
    "Missing option": "Flagga saknas",
    "Missing parameter": "Parameter saknas",
    "Missing {param_type}": "{param_type} saknas",
    "Invalid value: {message}": "Ogiltigt värde: {message}",
    "Invalid value for {param_hint}: {message}": "Ogiltigt värde för {param_hint}: {message}",
    "Got unexpected extra argument ({args})": "Oväntat extra argument ({args})",
    "default: {default}": "standard: {default}",
    "required": "krävs",
}


def _(text: str) -> str:
    return WORDS.get(text, text)


# Typer's own copy of Click has these in plain English, without gettext.
PHRASES = {
    "Missing argument": "Argument saknas",
    "Missing option": "Flagga saknas",
    "Missing parameter": "Parameter saknas",
    "No such option:": "Flaggan finns inte:",
    "Possible options:": "Möjliga flaggor:",
    "Did you mean": "Menade du",
    "Invalid value for": "Ogiltigt värde för",
    "Invalid value:": "Ogiltigt värde:",
    "Got unexpected extra arguments": "Oväntade extra argument",
    "Got unexpected extra argument": "Oväntat extra argument",
}


def _phrases(text: str) -> str:
    for english, swedish in PHRASES.items():
        text = text.replace(english, swedish)
    return text


def _wrap_messages(exceptions) -> None:
    for cls in vars(exceptions).values():
        own = isinstance(cls, type) and cls.__dict__.get("format_message")
        if own and not getattr(own, "_svenska", False):

            def format_message(self, _own=own):
                return _phrases(_own(self))

            format_message._svenska = True
            cls.format_message = format_message


def _wrap_core(core, formatting) -> None:
    get_help_option = core.Command.get_help_option
    if not getattr(get_help_option, "_svenska", False):

        def swedish_help_option(self, ctx):
            option = get_help_option(self, ctx)
            if option is not None and option.help in WORDS:
                option.help = WORDS[option.help]
            return option

        swedish_help_option._svenska = True
        core.Command.get_help_option = swedish_help_option
    write_usage = formatting.HelpFormatter.write_usage
    if not getattr(write_usage, "_svenska", False):

        def swedish_usage(self, prog, args="", prefix=None):
            return write_usage(self, prog, args, prefix or WORDS["Usage: "])

        swedish_usage._svenska = True
        formatting.HelpFormatter.write_usage = swedish_usage


def install() -> None:
    """Put the Swedish words into Click and Typer, whichever Click Typer uses."""
    import gettext
    import sys

    import typer  # noqa: F401  (loads Click, its own copy or the installed one)

    for name, module in list(sys.modules.items()):
        if name.split(".")[0] not in ("click", "typer"):
            continue
        if getattr(module, "_", None) is gettext.gettext:
            module._ = _
        if name.endswith("click.exceptions"):
            _wrap_messages(module)
        if name.endswith("click.core"):
            _wrap_core(module, sys.modules[name[: -len("core")] + "formatting"])
    try:
        import typer.rich_utils as ru
    except ImportError:  # Typer without rich
        return
    for name, value in vars(ru).items():
        if name.isupper() and isinstance(value, str) and value in WORDS:
            setattr(ru, name, WORDS[value])
