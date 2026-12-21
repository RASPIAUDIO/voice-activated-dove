"""Build the English listening lab from the offline edition using only Python 3.

Run once: git worktree add ../dove-pages gh-pages
To refresh: python tools/build_listening_site.py ../dove-pages
Review, commit and push the generated files in the gh-pages worktree.
"""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/RASPIAUDIO/voice-activated-dove"


def build(out):
    with zipfile.ZipFile(ROOT / "docs/mic-training-lab.zip") as archive:
        page = archive.read("MICplus-listening-lab.html").decode("utf-8").replace("\r", "")
        notice = archive.read("NOTICE.md")
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)

    def unpack(match):
        kind, payload = match.groups()
        data = base64.b64decode(payload, validate=True)
        name = hashlib.sha256(data).hexdigest()[:16] + "." + kind.split("/")[1]
        (media / name).write_bytes(data)
        return f'src="media/{name}"'

    page = re.sub(r'src="data:(audio/wav|image/png);base64,([^"]+)"', unpack, page)
    if 'src="data:' in page or '<audio ' not in page:
        raise ValueError("Check embedded media in the offline edition")
    page = page.replace('preload="metadata"', 'preload="none"')
    page = page.replace('<img ', '<img loading="lazy" decoding="async" ')
    page = page.replace('Everything plays offline.', 'Press play to hear each clip in your browser.')
    page = page.replace(
        'Audio demonstrations are embedded. External references, downloads and setup links need an internet connection.',
        f'<a href="{REPO}">Project on GitHub</a> · '
        f'<a href="{REPO}/raw/refs/heads/main/docs/mic-training-lab.zip">Offline edition</a> · '
        '<a href="NOTICE.txt">Credits and terms</a>'
    )
    page = page.replace('</head>', '<meta name="description" content="Listen to real MIC+ recordings, '
                        'compare tap noise levels and train a wake phrase on the RaspiAudio CoreZero S3."></head>')
    # Keep native audio controls. Starting a new clip pauses the previous one.
    page = page.replace('</body>', '''<script>
document.addEventListener("play", event => {
  for (const clip of document.querySelectorAll("audio")) {
    if (clip !== event.target) clip.pause();
  }
}, true);
</script></body>''')
    (out / ".nojekyll").touch()
    (out / "index.html").write_bytes(page.encode("utf-8"))
    (out / "NOTICE.txt").write_bytes(notice)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
