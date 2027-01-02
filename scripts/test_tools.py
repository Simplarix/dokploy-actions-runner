#!/usr/bin/env python3
"""Exercise patched tools offline, including a real Git LFS clean/smudge round trip."""
import argparse
from pathlib import Path
import re
import subprocess

DOCKERFILE = Path(__file__).resolve().parents[1] / 'image' / 'Dockerfile'
GO_BUILD_IMAGE = re.compile(
    r'^FROM --platform=\$BUILDPLATFORM golang:(\d+\.\d+\.\d+)-[^\s@]+@sha256:[0-9a-f]{64} AS git-lfs$',
    re.MULTILINE,
)

PROBE = r'''
import hashlib, io, json, pathlib, stat, subprocess, sys, tarfile, tempfile

sudoers = pathlib.Path('/etc/sudoers.d/runner')
assert sudoers.is_file() and stat.S_IMODE(sudoers.stat().st_mode) == 0o440, 'Runner sudoers policy missing or unsafe'

def run(*args, **kwargs):
    result = subprocess.run(args, capture_output=True, **kwargs)
    if result.returncode:
        raise RuntimeError(f'{args[0]} {args[1]} exited {result.returncode}: {result.stderr!r}')
    return result.stdout

npm = run('npm', '--version', text=True).strip()
assert npm == '11.21.3', npm
lfs = run('git-lfs', 'version', text=True).strip()
assert lfs == f'git-lfs/3.8.1 (Simplarix; linux {sys.argv[1]}; go {sys.argv[2]})', lfs
bin_dir = pathlib.Path('/actions-runner/bin')
manifest = bin_dir / 'Runner.Worker.deps.json'
libraries = json.loads(manifest.read_text())['libraries']
servicing = {
    'Microsoft.AspNetCore.WebUtilities': '8.0.34',
    'Microsoft.Net.Http.Headers': '8.0.34',
    'Microsoft.Bcl.Cryptography': '10.0.16',
    'System.Text.Json': '10.0.16',
}
for name, version in servicing.items():
    keys = [key for key in libraries if key.startswith(name + '/')]
    assert keys == [f'{name}/{version}'], (manifest.name, keys)
    assert (bin_dir / (name + '.dll')).is_file()

with tempfile.TemporaryDirectory() as temp:
    root = pathlib.Path(temp)
    def git(*args):
        return run('git', '-C', temp, *args)
    git('init', '-q')
    git('lfs', 'install', '--local')
    git('lfs', 'track', '*.bin')
    content = bytes(range(256)) * 8192
    sample = root / 'sample.bin'
    sample.write_bytes(content)
    git('add', '.gitattributes', 'sample.bin')
    pointer = git('show', ':sample.bin').decode()
    assert 'oid sha256:' + hashlib.sha256(content).hexdigest() in pointer
    sample.unlink()
    git('checkout', '--', 'sample.bin')
    assert sample.read_bytes() == content, 'Git LFS smudge did not restore the original object'

npm_root = pathlib.Path('/actions-runner/externals/node24/lib/node_modules/npm')
bundled = npm_root / 'node_modules'
assert json.loads((bundled / 'tar/package.json').read_text())['version'] == '8.2.1'
assert not (bundled / 'promzard').exists()

with tempfile.TemporaryDirectory() as temp:
    root = pathlib.Path(temp)
    source = root / 'smoke-package'
    source.mkdir()

    def npm_run(*args, cwd=source, **kwargs):
        return run('npm', *args, '--offline', '--no-audit', '--no-fund', cwd=cwd, text=True, **kwargs)

    manifest_path = source / 'package.json'
    npm_run('init', '--yes')
    manifest = json.loads(manifest_path.read_text())
    assert manifest['name'] == 'smoke-package'

    template = root / 'init.cjs'
    template.write_text(
        "exports.description = async () => require('./description.cjs')\n"
        "exports.keywords = prompt('keyword', value => [value])\n"
    )
    (root / 'description.cjs').write_text("module.exports = 'local init template'\n")
    npm_run('init', '--yes', '--init-module', str(template), input='fixture-keyword\n')
    manifest = json.loads(manifest_path.read_text())
    assert manifest['description'] == 'local init template'
    assert manifest['keywords'] == ['fixture-keyword']

    manifest['bin'] = {'smoke-package': 'cli.js'}
    manifest_path.write_text(json.dumps(manifest))
    (source / 'cli.js').write_text("#!/usr/bin/env node\nconsole.log('installed package')\n")
    readme = source / 'README.md'
    readme.write_text('first package revision\n')
    first = json.loads(npm_run('pack', '--json', '--ignore-scripts', '--pack-destination', str(root)))[0]
    assert {file['path'] for file in first['files']} >= {'cli.js', 'README.md', 'package.json'}
    archive = root / first['filename']

    manifest['version'] = '2.0.0'
    manifest_path.write_text(json.dumps(manifest))
    readme.write_text('second package revision\n')
    second = json.loads(npm_run('pack', '--json', '--ignore-scripts', '--pack-destination', str(root)))[0]
    diff = npm_run('diff', '--diff', f'file:{archive}', '--diff', f'file:{root / second["filename"]}')
    assert '-first package revision' in diff and '+second package revision' in diff, diff

    consumer = root / 'consumer'
    consumer.mkdir()
    npm_run('init', '--yes', cwd=consumer)
    npm_run('install', '--package-lock-only', '--ignore-scripts', str(archive), cwd=consumer)
    npm_run('ci', '--ignore-scripts', cwd=consumer)
    installed = consumer / 'node_modules/smoke-package'
    assert (installed / 'README.md').read_text() == 'first package revision\n'
    executable = consumer / 'node_modules/.bin/smoke-package'
    assert executable.stat().st_mode & 0o111, 'npm did not mark the package bin executable'
    assert run('node', str(executable), text=True).strip() == 'installed package'

    headers = root / 'headers.tgz'
    with tarfile.open(headers, 'w:gz') as archive_file:
        content = b'/* test header */\n'
        header = tarfile.TarInfo('node-v24.24.0/include/node/node.h')
        header.size = len(content)
        archive_file.addfile(header, io.BytesIO(content))
    devdir = root / 'node-gyp'
    run('node', str(bundled / 'node-gyp/bin/node-gyp.js'), 'install',
        '--tarball', str(headers), '--devdir', str(devdir))
    assert (devdir / '24.24.0/include/node/node.h').read_bytes() == content

print(json.dumps({'npm': npm, 'git_lfs': lfs, 'lfs_round_trip': 'passed',
                  'npm_init_pack_diff_ci_and_node_gyp': 'passed',
                  'runner_servicing_packages': servicing}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', required=True, choices=['linux/amd64', 'linux/arm64'])
    parser.add_argument('--image', required=True)
    args = parser.parse_args()
    build_image = GO_BUILD_IMAGE.search(DOCKERFILE.read_text())
    if build_image is None:
        parser.error('Could not read the pinned Go version for the git-lfs Dockerfile stage')
    _, arch = args.platform.split('/')
    subprocess.run(['docker', 'run', '--rm', '--pull', 'never', '--platform', args.platform,
                    '--network', 'none', '--read-only', '--user', 'runner', '--cap-drop', 'ALL',
                    '--security-opt', 'no-new-privileges:true', '--memory', '512m', '--cpus', '2',
                    '--pids-limit', '64', '--tmpfs', '/tmp:rw,nosuid,nodev,size=64m,mode=1777',
                    '--env', 'HOME=/tmp', '--entrypoint', 'python3', '-i', args.image, '-',
                    arch, build_image[1]],
                   input=PROBE, text=True, check=True, timeout=120)


if __name__ == '__main__':
    main()
