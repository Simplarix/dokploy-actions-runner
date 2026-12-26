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
import hashlib, json, pathlib, subprocess, sys, tempfile

def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, **kwargs).stdout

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
print(json.dumps({'npm': npm, 'git_lfs': lfs, 'lfs_round_trip': 'passed',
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
