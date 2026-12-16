"""Static checks for viewer.html: one data marker, valid JS after substitution (node --check)."""
from pathlib import Path
import re, shutil, subprocess, tempfile, os

HERE = Path(__file__).resolve().parent
MARK = '__' + 'DATA' + '__'


def script():
    html = (HERE / 'viewer.html').read_text(encoding='utf-8')
    assert html.count(MARK) == 1, html.count(MARK)
    blocks = re.findall(r'<script>(.*?)</script>', html, re.S)
    assert len(blocks) == 1
    assert 'cdn' not in html.lower() and 'http://' not in html and 'https://' not in html
    return blocks[0]


def test_marker_and_api():
    js = script()
    for name in ('arena.ready', 'arena.set', 'arena.bench', 'arena.capture', 'drawElementsInstanced'):
        assert name in js, name


def test_js_syntax():
    node = shutil.which('node')
    if not node:
        return
    js = script().replace(MARK, '{"cameras":{},"atlas":null,"variants":{}}')
    tmp = os.environ.get('TEMP') or tempfile.gettempdir()
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, dir=tmp, encoding='utf-8') as f:
        f.write(js)
    try:
        r = subprocess.run([node, '--check', f.name], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    finally:
        os.unlink(f.name)


if __name__ == '__main__':
    test_marker_and_api(); test_js_syntax(); print('ok')
