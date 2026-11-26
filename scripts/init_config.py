"""Create ignored local settings; never overwrite an existing configuration."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for name in ('config','voice-runtime','local_paths'):
 target=ROOT/'runtime'/(name+'.json')
 if not target.exists():target.write_bytes((ROOT/'configs'/(name+'.example.json')).read_bytes())
(ROOT/'.local/keys').mkdir(parents=True,exist_ok=True)
print('Local examples created. Edit device addresses, key references, browser profile and extension ID before starting.')
