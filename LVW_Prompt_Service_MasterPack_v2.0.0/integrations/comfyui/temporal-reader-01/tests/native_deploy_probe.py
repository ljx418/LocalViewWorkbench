"""A Windows-only, private-root junction refusal probe; no installed writes."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

package = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('deploy', package / 'deploy.py')
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)
if os.name != 'nt':
    raise SystemExit('Requires native Windows Python; no emulation')

with tempfile.TemporaryDirectory(prefix='lvw-deploy-probe-') as temporary:
    root = Path(temporary)
    target = root / 'target'
    (target / 'rea_clip').mkdir(parents=True)
    for relative, flat in [('nodes.py', 'nodes.py'), ('rea_clip/vlm.py', 'vlm.py')]:
        shutil.copyfile(package / 'baseline' / flat, target / relative)
    alias = root / 'redirect'
    command = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(alias), str(target)],
                             capture_output=True)
    if command.returncode:
        raise RuntimeError('Native junction setup failed: ' + str(command.returncode))
    try:
        assert alias.lstat().st_file_attributes & 0x400
        before = (target / 'nodes.py').read_bytes()
        result = deploy.install(alias, package)
        assert not result['ok'] and 'REDIRECTED_PATH' in result['reason']
        assert (target / 'nodes.py').read_bytes() == before
        assert not (target / ('nodes.py' + deploy.BACKUP_SUFFIX)).exists()
    finally:
        os.rmdir(alias)
print(json.dumps({'native_windows_junction': 'REFUSED_WITHOUT_WRITES',
                  'installed_plugin_writes': 0, 'model_calls': 0,
                  'private_root_removed': not root.exists()}))
