"""Assemble the verified reader files and the exact upstream source trees for this release."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

recipe = Path(__file__).parent
manifest = json.loads((recipe / '1.0.2.json').read_text())
target = Path(os.environ['RUNNER_TEMP'])
stage = target / 'Game-OverTime-SIGA'
stage.mkdir()
def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd)

for group in ('media', 'reader'):
    item = manifest[group]
    parts = []
    for sha in item['parts']:
        assert re.fullmatch(r'[a-f0-9]{40}', sha)
        payload = json.loads(run('gh', 'api', f'repos/{os.environ["GITHUB_REPOSITORY"]}/git/blobs/{sha}'))
        data = base64.b64decode(payload['content'])
        assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == sha
        parts.append(data)
    combined = b''.join(parts)
    assert hashlib.sha256(combined).hexdigest() == item['sha256']
    with zipfile.ZipFile(io.BytesIO(combined)) as files:
        for member in files.infolist():
            path = Path(member.filename)
            assert not path.is_absolute() and not any(p.startswith('.') for p in path.parts)
            assert not (stage / path).exists()
            files.extract(member, stage)
            (stage / path).chmod(0o755 if member.external_attr >> 16 & 0o111 else 0o644)

sources = {
    'genesis_plus_gx': ('libretro/Genesis-Plus-GX', '099c962e7374eb84cae9bba180c9e0e49e767b40'),
    'yabause': ('libretro/yabause', '8926b0c6c347f8c5c755911ddb0ac695420ffbf8'),
    'flycast': ('flyinghead/flycast', '105342d53fc181493cd372c8f1ebf5c49621ed1a'),
    'libchdr': ('rtissera/libchdr', '47d794151b2b64f6aba60304e6480f4f5a2bc24b'),
}
revisions = []
for name, (repo, sha) in sources.items():
    dest = stage / ('app/src/main/cpp/libchdr' if name == 'libchdr' else 'cores/' + name)
    dest.mkdir(parents=True)
    run('git', 'init', '-q', cwd=dest)
    run('git', 'fetch', '-q', '--depth=1', 'https://github.com/' + repo + '.git', sha, cwd=dest)
    run('git', 'checkout', '-q', '--detach', 'FETCH_HEAD', cwd=dest)
    assert run('git', 'rev-parse', 'HEAD', cwd=dest).decode().strip() == sha
    revisions.append(f'{name}  {repo}  {sha}')
    if name == 'flycast':
        run('git', '-c', 'url.https://github.com/freetype/freetype.git.insteadOf=https://gitlab.freedesktop.org/freetype/freetype.git',
            'submodule', 'update', '--init', '--recursive', '--depth=1', '--jobs=4', cwd=dest)
        revisions.extend(run('git','submodule','status','--recursive',cwd=dest).decode().splitlines())
    for folder, dirs, files in os.walk(dest):
        if '.git' in dirs:
            dirs.remove('.git')
            shutil.rmtree(Path(folder)/'.git')
        if '.git' in files:
            (Path(folder)/'.git').unlink()

(stage/'REVISIONS.txt').write_text('Sources du lecteur · '+manifest['revision']+'\n'+'\n'.join(revisions)+'\n')
shutil.copyfile(recipe/'COMPILER.md',stage/'COMPILER.md')
official=(stage/'ci/build-core.sh').read_text()
start=official.index('git init -q')
end=official.index('  # Upstream strips')
local=official[:start]+'cp -a "$SIGA_CORE_SOURCES/$core/." .\nif [[ "$core" == flycast ]]; then\n'+official[end:]
(stage/'ci/build-local-core.sh').write_text(local)

out=target/'siga-out'
out.mkdir()
archive=out/'Sources-SIGA-1.0.2.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as bundle:
    for path in sorted(stage.rglob('*')):
        if not path.is_file(): continue
        rel=path.relative_to(stage)
        if path.is_symlink():
            assert path.resolve().is_relative_to(stage)
        if '.git' in rel.parts: raise ValueError(rel)
        if path.suffix.lower() in {'.jks','.p12','.keystore','.apk','.aab'}:
            if rel.parts[0] in {'cores'}: continue
            raise ValueError(rel)
        bundle.write(path,'Game-OverTime-SIGA/'+rel.as_posix())
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    for name in ('gradlew','LICENSE','COMPILER.md','app/src/main/AndroidManifest.xml','app/src/main/cpp/libchdr/CMakeLists.txt','cores/flycast/CMakeLists.txt','cores/genesis_plus_gx/libretro/jni/Android.mk','cores/yabause/yabause/src/libretro/jni/Android.mk'):
        assert 'Game-OverTime-SIGA/'+name in bundle.namelist(),name
(out/'SHA256SUMS.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
