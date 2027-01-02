#!/usr/bin/env python3
"""Checks for `tools/measure_figure_render.py`'s pure parts.

The tool needs a built site and a browser, which a `tools/test_*.py` has not.
What it can check is everything between the probe and the verdict, and each of
these was got wrong while #512 was being measured:

* the probe copies are written into the build beside the pages, so the run
  that lists the pages has to skip them. A crash left three behind once and the
  next run measured every figure twice -- 328 figures in a corpus of 164, with
  the totals doubled and the defect still looking the same size;
* the probe reports through `document.title`, which arrives HTML-escaped, so
  the quotes of its JSON have to survive the trip;
* a page's overflow reading rides in the same array as the figures and must
  not be counted as a figure with no width;
* worst first, because the verdict is read off the top of the list.

    python3 tools/test_measure_figure_render.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import measure_figure_render as m                               # noqa: E402

FAILED = []


def ck(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"  FAIL {name}\n       got  {got!r}\n       want {want!r}")


def fig(src, declared, rendered, in_table=True):
    return {"src": src, "declared": declared, "rendered": rendered,
            "in_table": in_table, "page": "IS_002"}


def main():
    print(__file__.split("/")[-1])

    # --- a probe copy is not a page ---------------------------------------
    # The glob that finds the pages runs over the same directory the probes
    # are written into, and a probe holds every `class="figure"` its page
    # does, so only the suffix tells them apart.
    ck("the probe suffix is what marks a copy", m.PROBE_SUFFIX, ".figprobe.html")
    page = pathlib.Path("/tmp/site/jons/IS_001.html")
    ck("a probe copy sits beside its page",
       page.with_suffix(m.PROBE_SUFFIX).name, "IS_001.figprobe.html")
    ck("and the page's name comes back off it",
       "IS_001.figprobe.html"[: -len(m.PROBE_SUFFIX)], "IS_001")

    # --- the probe survives the title -------------------------------------
    ck("the title's escaped quotes decode",
       json.loads(m.unescape('[{&quot;a&quot;: 1}]')), [{"a": 1}])
    ck("and so do the other four",
       m.unescape("&lt;a&gt; &amp; &quot;b&quot;"), '<a> & "b"')
    ck("the probe writes its readings on load, not on parse",
       "addEventListener('load'" in m.PROBE, True)
    ck("the probe asks whether a table is the ancestor",
       "closest('table')" in m.PROBE, True)

    # --- the summary --------------------------------------------------------
    rows = [
        fig("/assets/figures/IS_002/p03-04.webp", "71", 28.14),
        fig("/assets/figures/IS_002/p03-06.webp", "70", 70),
        fig("/assets/figures/IS_001/p09-01.webp", "577", 470, in_table=False),
        {"overflow": 1440, "window": 1200, "page": "IS_001"},
        {"overflow": 800, "window": 800, "page": "IS_002"},
    ]
    out, overflows = m.summarise(rows)

    ck("the overflow records are not counted as figures", len(out), 3)
    ck("worst first", [r[0] for r in out],
       ["IS_002/p03-04", "IS_001/p09-01", "IS_002/p03-06"])
    ck("the figure is named by its file, not its whole path", out[0][0], "IS_002/p03-04")
    ck("the extension is dropped", out[0][0].endswith(".webp"), False)
    ck("the ratio is rendered over declared", round(out[0][3], 1), 39.6)
    ck("a figure at its declared width is 100%", round(out[2][3], 1), 100.0)
    ck("where it sits is carried through", [r[4] for r in out], [True, False, True])

    ck("a page wider than its window is reported",
       overflows, [("IS_001", 1440, 1200)])
    ck("a page that exactly fits is not", [p[0] for p in overflows], ["IS_001"])

    # A figure with no declared width must not divide by zero: `link` writes
    # one for every figure, but a hand-edited line may not have it.
    out, _ = m.summarise([fig("/assets/figures/X/p01-01.webp", None, 40)])
    ck("a figure with no declared width is not a division by zero", out[0][3], 0.0)

    print(("\nFAILED: " + ", ".join(FAILED)) if FAILED else "\nall checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
