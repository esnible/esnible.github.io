#!/usr/bin/env python3
"""Measure how wide each published figure actually renders, against the width
the Markdown declares for it.

`tools/extract_figures.py link` writes an explicit `width` on every figure --
the rect's width in points times 4/3, the size the scan prints it at -- and
`assets/main.scss` caps it at `max-width: 100%`. The cap also tells the layout
engine the image is infinitely compressible, so a figure sitting in a table
column with little or no text of its own can be squeezed far below its printed
size (issue #512). Nothing in the Markdown records that, and no screen over the
Markdown can see it: it is a property of the rendered page.

So this measures the rendered page. It needs a built site and a real layout
engine, which is why it is a program here rather than a screen in
`detect_figures.py`.

    bundle exec jekyll build --destination /tmp/site
    python3 tools/measure_figure_render.py --site /tmp/site --width 1200

For each figure it reports the declared width, the width it renders at, the
ratio, and whether it is inside a `<table>` -- that last one because the
squeeze only happens in a table, and a fix that moves a figure in ordinary
flow is fixing something else.

How it works: a copy of each page that holds figures is written beside it in
the build with a probe script injected, the build is served over HTTP (a
`file://` URL does not resolve the site's absolute asset paths the same way),
and headless Chrome is asked for the DOM after load -- the probe having
written its readings into `document.title`, which `--dump-dom` prints. The
probe copies are removed again on the way out.
"""

import argparse
import http.server
import json
import re
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROBE_SUFFIX = ".figprobe.html"

# Reads every img.figure on the page and writes one record each into the title:
# the declared width attribute, the laid-out width, and whether a <table> is an
# ancestor. Runs on load so that the images have their intrinsic sizes.
PROBE = """
<script>
window.addEventListener('load', function () {
  var out = [];
  document.querySelectorAll('img.figure').forEach(function (i) {
    out.push({
      src: i.getAttribute('src'),
      declared: i.getAttribute('width'),
      rendered: Math.round(i.getBoundingClientRect().width * 100) / 100,
      in_table: i.closest('table') !== null
    });
  });
  // Whether the page itself now scrolls sideways: a floor that stops the
  // squeeze by letting a table burst the window has traded one defect for a
  // worse one, and nothing in the per-figure numbers would show it.
  out.push({
    overflow: document.documentElement.scrollWidth,
    window: document.documentElement.clientWidth
  });
  document.title = 'FIGPROBE' + JSON.stringify(out);
});
</script>
"""


def serve(root, ready):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(root), **kw)

        def log_message(self, *a):
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Quiet)
    ready(httpd.server_address[1])
    httpd.serve_forever()


def dump_title(url, width, height=900):
    """Load url in headless Chrome and return the document title after load."""
    proc = subprocess.run(
        [
            CHROME,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--window-size=%d,%d" % (width, height),
            "--virtual-time-budget=5000",
            "--dump-dom",
            url,
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    m = re.search(r"<title>(.*?)</title>", proc.stdout, re.S)
    return m.group(1) if m else ""


def unescape(s):
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"')):
        s = s.replace(a, b)
    return s


def collect(site, pages, probes, width, height):
    """Write a probe copy of each page, serve the build, and read the probe's
    readings back out of each copy's title."""
    for page, probe in zip(pages, probes):
        probe.write_text(page.read_text().replace("</body>", PROBE + "</body>", 1))

    port_box = []
    started = threading.Event()

    def ready(port):
        port_box.append(port)
        started.set()

    threading.Thread(target=serve, args=(site, ready), daemon=True).start()
    if not started.wait(10):
        sys.exit("could not start a server on 127.0.0.1")
    port = port_box[0]

    rows = []
    for probe in probes:
        url = "http://127.0.0.1:%d/jons/%s" % (port, probe.name)
        title = dump_title(url, width, height)
        if not title.startswith("FIGPROBE"):
            sys.exit("probe did not report for %s (title %r)" % (probe.name, title[:80]))
        for r in json.loads(unescape(title[len("FIGPROBE"):])):
            r["page"] = probe.name[: -len(PROBE_SUFFIX)]
            rows.append(r)
    return rows


def summarise(rows):
    """Turn the probe's records into per-figure rows and a list of the pages
    that scroll sideways. A figure's row is (name, declared, rendered, pct,
    in_table), sorted worst first; the page records are the ones that carry an
    `overflow` reading rather than a `src`."""
    out, overflows = [], []
    for r in rows:
        if "overflow" in r:
            if r["overflow"] > r["window"]:
                overflows.append((r["page"], r["overflow"], r["window"]))
            continue
        name = "/".join(Path(r["src"]).parts[-2:]).rsplit(".", 1)[0]
        declared = float(r["declared"]) if r["declared"] else 0.0
        pct = (r["rendered"] / declared * 100) if declared else 0.0
        out.append((name, declared, r["rendered"], pct, r["in_table"]))
    out.sort(key=lambda t: t[3])
    return out, overflows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="/tmp/site", help="a built site (jekyll build --destination)")
    ap.add_argument("--width", type=int, default=1200, help="window width in px")
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--tsv", help="write the per-figure rows here as well")
    ap.add_argument("--quiet", action="store_true", help="totals only")
    args = ap.parse_args()

    site = Path(args.site)
    pages = sorted(
        p
        for p in (site / "jons").glob("*.html")
        if not p.name.endswith(PROBE_SUFFIX) and 'class="figure"' in p.read_text()
    )
    if not pages:
        sys.exit("no page under %s/jons holds an img.figure -- build the site first" % site)

    probes = [p.with_suffix(PROBE_SUFFIX) for p in pages]
    rows = []
    try:
        rows = collect(site, pages, probes, args.width, args.height)
    finally:
        for probe in probes:
            probe.unlink(missing_ok=True)

    out, overflows = summarise(rows)

    if args.tsv:
        with open(args.tsv, "w") as fh:
            fh.write("figure\tdeclared\trendered\tpct\tin_table\n")
            for name, d, ren, pct, tab in out:
                fh.write("%s\t%g\t%g\t%.1f\t%s\n" % (name, d, ren, pct, "table" if tab else "flow"))

    if not args.quiet:
        print("figure\tdeclared\trendered\tpct\twhere")
        for name, d, ren, pct, tab in out:
            if pct < 99.5:
                print("%s\t%g\t%g\t%.1f%%\t%s" % (name, d, ren, pct, "table" if tab else "flow"))

    n = len(out)
    print(
        "\nwidth=%dpx  figures=%d  in table=%d  in flow=%d"
        % (args.width, n, sum(1 for r in out if r[4]), sum(1 for r in out if not r[4]))
    )
    print(
        "narrower than declared=%d  under 75%%=%d  under 50%%=%d"
        % (
            sum(1 for r in out if r[3] < 99.5),
            sum(1 for r in out if r[3] < 75),
            sum(1 for r in out if r[3] < 50),
        )
    )
    if overflows:
        for page, sw, cw in overflows:
            print("page scrolls sideways: %s %gpx of content in %gpx" % (page, sw, cw))
    else:
        print("no page scrolls sideways")
    return 0


if __name__ == "__main__":
    sys.exit(main())
