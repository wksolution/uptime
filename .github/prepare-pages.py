"""Fix two upstream Upptime export defaults before uploading the Pages artifact."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
# The exported PWA otherwise opens the organization root when launched from a home screen.
manifest = root / 'manifest.json'
if manifest.is_file():
    data = json.loads(manifest.read_text())
    if data.get('start_url') == '/':
        data['start_url'] = '/uptime/'
        manifest.write_text(json.dumps(data, indent=2) + '\n')

# The history page still passes its Chart.js 2 options to a newer Chart.js.
# Match only this exact obsolete option. Leave future bundles unchanged once upstream fixes it.
old = 'scales:{xAxes:[{display:!1,gridLines:{display:!1}}]}'
new = 'scales:{x:{display:!1,grid:{display:!1}}}'
for bundle in (root / 'client').rglob('_number_*.js'):
    source = bundle.read_text()
    if old in source:
        bundle.write_text(source.replace(old, new))
        print(f'Updated the history chart axis in {bundle.name}')
    elif 'scales:{xAxes:' in source:
        print('::warning::Review the upstream history chart axis settings')
