"""Stage the Rebranch app and its AI runtime for Firebase Hosting. Nothing is deployed by this script.
Preview site: app at /app/ (old /prototype/app-v1/ links redirect there). --rebranch serves the app at /.
Refuses to stage if any file mentions a debug token."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--rebranch', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
out = root / ('rebranch-site' if args.rebranch else 'preview-site')
if out.resolve() != out:
    raise SystemExit(f'Refusing to stage into a redirected directory: {out}')
if out.exists(): shutil.rmtree(out)
files = {f'app/{n}': f'app/{n}' for n in ('index.html', 'sw.js', 'voice-orb.js', 'manifest.webmanifest')}
files.update({f'app/icons/{f.name}': f'app/icons/{f.name}' for f in (root / 'app/icons').glob('*.png')})
files.update({f'app/{f.relative_to(root / "app").as_posix()}': f'app/{f.relative_to(root / "app").as_posix()}' for f in (root / 'app/img').rglob('*') if f.suffix in ('.png', '.webp')})
for n in ['rebranch-ai.js', 'rebranch-ai.mock.js', 'client.js', 'schemas.js', 'config.js']:
    files[f'ai/{n}'] = f'ai/{n}'
for src, dst in files.items():
    if not src.endswith(('.png', '.webp')):
        text = (root / src).read_text(encoding='utf-8')
        assert 'FIREBASE_APPCHECK_DEBUG_TOKEN =' not in text and 'debugToken' not in text, f'debug token reference in {src}'
    (out / dst).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(root / src, out / dst)
if not args.rebranch:
    for sheet in (root / 'app/test-sheets').glob('*'):  # private preview test fixtures
        for d in (out / 'test-sheets', out / 'app/test-sheets'):
            d.mkdir(parents=True, exist_ok=True); shutil.copyfile(sheet, d / sheet.name)
legacy = '<!doctype html><meta charset="utf-8"><title>Rebranch</title><script>location.replace("/app/"+location.search)</script><a href="/app/">Open Rebranch</a>'
(out / 'prototype/app-v1').mkdir(parents=True, exist_ok=True); (out / 'prototype/app-v1/index.html').write_text(legacy, encoding='utf-8')
if args.rebranch:
    for name in ('index.html', 'sw.js', 'voice-orb.js', 'manifest.webmanifest'):
        shutil.copyfile(out / 'app' / name, out / name)
    shutil.copytree(out / 'app/icons', out / 'icons')
    shutil.copytree(out / 'app/img', out / 'img')
else:
    (out / 'index.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Rebranch</title><meta http-equiv="refresh" content="0;url=/app/?ai=real"><a href="/app/?ai=real">Open Rebranch</a>', encoding='utf-8')
print(f'Staged app files in {out}. Nothing deployed.')
