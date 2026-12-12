"""Make the visual presentation usable offline in a single file."""

from pathlib import Path
from base64 import b64encode
from functools import lru_cache
import re, sys

site = Path("site")


@lru_cache
def asset(filename):
    kind = {".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2"}[
        Path(filename).suffix
    ]
    return (
        "data:" + kind + ";base64," + b64encode((site / filename).read_bytes()).decode()
    )


css = (site / "style.css").read_text()
for font in ("manrope.woff2", "plex.woff2"):
    css = css.replace(font, asset(font))
page = (
    (site / "index.html")
    .read_text()
    .replace('<link rel="stylesheet" href="style.css" />', "<style>" + css + "</style>")
)
for name in ("offline-map", "sim", "parts", "atlas", "assembly"):
    src = (site / (name + ".js")).read_text().replace("</script", "<\\/script")
    page, n = re.subn(
        '<script src="' + name + r'\.js"(?: defer)?></script>',
        lambda m: "<script>" + src + "</script>",
        page,
    )
    if n != 1:
        raise ValueError(name)
page = re.sub(
    r'src="([^"]+\.(?:png|svg))"', lambda m: 'src="' + asset(m[1]) + '"', page
)
if 'href="style.css"' in page or "<script src=" in page:
    raise ValueError("Incomplete inline build")
(site / "PHC.html").write_text(page)
if len(sys.argv) > 1:
    sim = page.split('<section id="sim">')[1].split("</section>")[0]
    styles = """
 html,body{padding:0;background:transparent}
 body{max-width:1000px;color:var(--foreground,light-dark(#191b19,#f8f8f4))}
 #sim{margin:0;padding:0;border:none}
 .copy{display:none}
 .stage{aspect-ratio:1.4;border-radius:var(--radius,8px)}
 .instrument{width:88%}
 .readout small,.sim-info{color:var(--muted-foreground,light-dark(#555,#ccc))}
 :root{color-scheme:light dark;--line:var(--border,light-dark(#cccdc6,#525252))}
 @media(max-width:500px){.stage{aspect-ratio:1.3}.instrument{width:93%}}
 """
    Path(sys.argv[1]).write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>PHC–01 · Interactive demo</title><style>"
        + css
        + styles
        + '</style><section id="sim">'
        + sim
        + "</section><script>"
        + (site / "offline-map.js").read_text()
        + (site / "sim.js").read_text()
        + "</script></html>"
    )
