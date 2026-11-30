"""Stage app-v1 and its runtime files for Firebase Hosting.
Keeps the same /prototype/app-v1 and /build/ai paths so the app's relative imports work unchanged.
Use --rebranch to serve the app at / on the Rebranch Hosting site.
Refuses to stage if any file mentions a debug token. Nothing is deployed by this script."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--rebranch', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
out = root / ('rebranch-site' if args.rebranch else 'preview-site')
if out.resolve() != out:
    raise SystemExit(f'Refusing to stage into a redirected directory: {out}')
if out.exists(): shutil.rmtree(out)
files = {'prototype/app-v1/index.html': 'prototype/app-v1/index.html', 'prototype/app-v1/sw.js': 'prototype/app-v1/sw.js', 'prototype/app-v1/voice-orb.js': 'prototype/app-v1/voice-orb.js'}
for n in ['planpocket-ai.js', 'planpocket-ai.mock.js', 'client.js', 'schemas.js', 'config.js']:
    files[f'build/ai/{n}'] = f'build/ai/{n}'
for src, dst in files.items():
    text = (root / src).read_text(encoding='utf-8')
    assert 'FIREBASE_APPCHECK_DEBUG_TOKEN =' not in text and 'debugToken' not in text, f'debug token reference in {src}'
    (out / dst).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(root / src, out / dst)
for fsheet in (root / 'prototype/app-v1/test-sheets').glob('*'):
    (out / 'test-sheets').mkdir(exist_ok=True); shutil.copyfile(fsheet, out / 'test-sheets' / fsheet.name)  # fictional only
    (out / 'prototype/app-v1/test-sheets').mkdir(exist_ok=True)
    shutil.copyfile(fsheet, out / 'prototype/app-v1/test-sheets' / fsheet.name)
if args.rebranch:
    for name in ('index.html', 'sw.js', 'voice-orb.js'):
        shutil.copyfile(out / 'prototype' / 'app-v1' / name, out / name)
else:
    (out / 'index.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Rebranch</title><meta http-equiv="refresh" content="0;url=/prototype/app-v1/?ai=real"><a href="/prototype/app-v1/?ai=real">Open Rebranch</a>', encoding='utf-8')
print(f'Staged app files in {out}. Nothing deployed.')
