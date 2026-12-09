#!/usr/bin/env python3
"""Keep MuPDF's own diagnostics off stdout, and say them on stderr (#316).

MuPDF writes its diagnostics -- a dead font, a broken cmap, a bad stream
length -- to **stdout**, ahead of whatever the screen prints, and
`survey.py`'s `run_screen()` counts every non-blank, non-`#` stdout line a
screen prints as one finding. So on any file whose PDF trips a MuPDF message,
every screen that opens that PDF recorded one phantom row in
`docs/screens.tsv`:

    $ detect_figures.py rows ONS_058 2>/dev/null | cat -n
         1  MuPDF error: library error: FT_New_Memory_Face(*Tahoma-Bold-12379): ...
         2
         3  ONS_058  MISSING 4 regions  2  @26,501,553,605

One real row, and the committed table said two. 43 of 264 corpus files print
at least one message, across 172 `figures`/`tables`/`headings`/`lists` rows.

Silence alone would be the wrong fix: the message is a true fact about the
PDF, and a dead cmap or a bad stream length is the same production fault that
makes a page hard to read in the first place. So `quiet()` turns the *display*
off and `drain()` re-emits MuPDF's own accumulated buffer on stderr, which is
where a diagnostic belongs -- `survey.py` reads a screen's stdout for rows and
its stderr only to explain a refusal, so nothing there can be miscounted.

The buffer is also strictly more complete than the display was. `ONS_058`
shows one line and accumulates six:

    PDF stream Length incorrect
    ignoring zlib error: incorrect data check
    ... repeated 2 times...
    library error: FT_New_Memory_Face(*Tahoma-Bold-12379): unknown file format
    ignored error when loading embedded font; attempting to load system font
    non-embedded font using identity encoding: *Tahoma-Bold-12379 (mapping via )

Usage, right after the script's own `import fitz` block:

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "shared"))
    from mupdf_quiet import quiet
    quiet()

`quiet()` registers an `atexit` drain, so a script that opens one PDF and
exits needs nothing else. A script that loops over files calls `drain(stem)`
itself after each one, to label which file the noise came from.

Not named `mupdf.py`: PyMuPDF's rebased implementation ships a top-level
module by that name, and `shared/` goes on `sys.path[0]`.
"""
import atexit
import sys

_INSTALLED = False


def quiet():
    """Turn MuPDF's stdout display off. Idempotent; safe without PyMuPDF."""
    global _INSTALLED
    if _INSTALLED:
        return
    tools = _tools()
    if tools is None:
        return
    try:
        tools.mupdf_display_errors(False)
        tools.mupdf_display_warnings(False)
    except AttributeError:                     # much older PyMuPDF
        return
    _INSTALLED = True
    # The backstop. A screen that drains per file drains an empty buffer here;
    # one that never drains at all still reports, rather than swallowing.
    atexit.register(drain)


def drain(label=""):
    """Print whatever MuPDF has accumulated to stderr, and reset the buffer."""
    tools = _tools()
    if tools is None:
        return
    try:
        noise = tools.mupdf_warnings(reset=True)
    except AttributeError:
        return
    if not noise:
        return
    prefix = f"{label}: mupdf: " if label else "mupdf: "
    for line in str(noise).splitlines():
        if line.strip():
            print(f"{prefix}{line.strip()}", file=sys.stderr)


def _tools():
    """PyMuPDF's TOOLS under either module name, or None if it is absent."""
    for name in ("pymupdf", "fitz"):
        mod = sys.modules.get(name)
        if mod is not None:
            return getattr(mod, "TOOLS", None)
    try:
        import pymupdf                          # noqa: PLC0415 -- optional dep
        return getattr(pymupdf, "TOOLS", None)
    except ImportError:
        pass
    try:
        import fitz                             # noqa: PLC0415 -- optional dep
        return getattr(fitz, "TOOLS", None)
    except ImportError:
        return None
