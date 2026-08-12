from pathlib import Path

import minify_html
import rcssmin
import rjsmin

_TEXT_MINIFIERS = {
    ".css": rcssmin.cssmin,
    ".js": rjsmin.jsmin,
}


def minify_output(path: Path, text: str) -> str:
    if path.suffix in {".html", ".htm"}:
        return minify_html.minify(text, minify_css=True, minify_js=True)
    minifier = _TEXT_MINIFIERS.get(path.suffix)
    return minifier(text) if minifier else text
