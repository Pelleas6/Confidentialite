"""Rebuild the corresponding source distribution on top of its verified 1.0.2 archive."""
import hashlib
import json
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).parent
recipe = json.loads((root / 'version-ajustee.json').read_text())
version = recipe['version']
base = Path('source-base/Sources-SIGA-1.0.2.zip')
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()
assert digest(base) == '73dc9d316a1a062b36f4398f93ad370c8c8f01c1e65bb9e2b72a7a9a12fcfab0'
delta = root / ('lecteur-' + version + '.zip')
assert digest(delta) == recipe['overlay_sha256']
dest = Path('dist')
dest.mkdir()
out = dest / f'Sources-SIGA-{version}.zip'
prefix = 'Game-OverTime-SIGA/'
with ZipFile(base) as old, ZipFile(delta) as changes, ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=5) as archive:
    changed = set(changes.namelist())
    assert len(changed) == len(changes.namelist()) and changed == set(recipe['files'])
    for info in old.infolist():
        assert info.filename.startswith(prefix)
        name = info.filename[len(prefix):]
        if name in changed:
            continue
        if name in ('COMPILER.md','REVISIONS.txt'):
            contents = old.read(info).decode()
            if name == 'COMPILER.md':
                contents = contents.replace('SIGA 1.0.2', 'SIGA '+version)
            else:
                contents = 'Sources du lecteur · '+recipe['revision']+'\n'+contents.split('\n',1)[1]
            archive.writestr(info, contents.encode())
        else:
            with old.open(info) as src, archive.open(info, 'w') as target:
                copyfileobj(src,target,1024*1024)
    for name in sorted(changed):
        path = PurePosixPath(name)
        assert not path.is_absolute() and '..' not in path.parts
        assert name.startswith(('app/src/main/java/', 'app/src/main/cpp/', 'app/src/androidTest/java/')) or name in ('app/src/main/assets/i18n/catalog.json','app/build.gradle','app/proguard-rules.pro','ci/test-device.sh','ci/test-notifications.sh','ci/test-media/gear_scene.py','ci/test-media/prepare.py','ci/test-media/media.tsv','ci/test-audio-recovery.py','ci/AudioRecoveryCheck.java')
        contents=changes.read(name)
        assert hashlib.sha256(contents).hexdigest()==recipe['files'][name]
        info=changes.getinfo(name)
        info.filename=prefix+name
        archive.writestr(info, contents)
with ZipFile(out) as archive:
    assert archive.testzip() is None
    assert "versionName '"+version+"'" in archive.read(prefix+'app/build.gradle').decode()
    assert recipe['revision'] in archive.read(prefix+'REVISIONS.txt').decode()
(dest/'SHA256SUMS.txt').write_text(digest(out)+'  '+out.name+'\n')
