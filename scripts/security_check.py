"""Fail closed on secrets/private files; print locations and rules, never values."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 100 * 1024 * 1024
# Previously reviewed public media, including historical Git objects.
# A changed digest requires renewed visual review.
REVIEWED_MEDIA_SHA256 = frozenset({
    '7dd0623e0fca7b0b383f08a0c368423f4240f04985c7d2cb252e9575d1f303b4',  # Public architecture diagram, visually reviewed.
    '03e612432b42fd8e446b3b48dd6ad6d5a73620e3a65a63a0e35cc1e2f38aabff',
    '04a5883d12ec48e1037af8e715648f10ca5b6d6df835290aa438745c720685f2',
    '0a5a012386b318e13d89a0b72a9cfb4bb64a2648912077ac02f9c1822f84f75f',
    '128c5c1c823c3342f4174aa005d3fbedd7b24460422ec8023b277e0317340a44',
    '1e40ac1850c725c7fb0f83816eb5f6ad2e780da10df1ae6b0cb7d977501de3cd',
    '25d360fcb02087e7995846a1ed6269f57ac5a1df31d9102c382ddd161a689d67',
    '3312a1728b3af591c3dbd54c7cd48aca3a9e4a602a387b369eab4aafc9be6268',
    '3459486a634039b0560548d9cd2ae72147f78dcdf0b1e10ef46c62976d4461fa',
    '3694075310316b8540d83c28c7176010c7a0b7b50f51b5179416e9fd466ea277',
    '43568631979fa2ff651eff2e36634138d9abf59767202516cdaa0976e34b9b1c',
    '44d4ab78ba366d1e2739db4e497441428bd63953d3ad1da1acc5beb0b7b6e8de',
    '457b3ea564b24958d017b2d7085a8e4e8006901aa96c2e12a9129222502fd90c',
    '4e6bd8bd56d41aa7a752337fadc4a89dc7d6429078887d8ba51148f4d292f9ea',
    '4fa9aa6f3d7b013d6954afd95bb9e8a0a87711b0b70269dbb98bce67eb08f86a',
    '56cdd618aa8292ff7e35d7c0b3f2b5c15345c764dda28d1586970220f3dd4c04',
    '651e480fa8373818292cbd492c548c7bfcb71b98957ed20b8c17e31d94873a8c',
    '74ec7681d002a9be577bcf6cba2f5ff904232afa0770d8c2c77b31a45f10c0fa',
    '7c2661d6554f76cccc3a6250df49642df0f2ccc5483440f3edd7be4b8be27089',
    '8019338e0ce191e34cb81ff7ee47953679dd90c421f450097ee57ddc2f4d4b71',
    '8bd0d24882495304bdabf463e0e852a5019a9204e62307535848387961da5f5f',
    '98bb2e6c7a0cb6a7bc93fb632f11e620bd36859b589bf99ab56f96330f6c1289',
    '9a6f00bd69c225eb3adf67206e2147ca6e0d9d619fc6919a12031f77bfc026e9',
    '9acc2821f713c257644303716266622ab052eb2aee1ac07ec814708da6218b33',
    '9e491387837b786601d02a16a8512cbc6cca462d545617b038fc9f891f8cba47',
    'a15706dde18317f78479232538d894ff576fc7e438d0ef074721550a5aaa68a7',
    'a6f6fa20cdb7ec4a2418e4ee66b667881dfe1a3b62cdaa1b1507145ad9f268a6',
    'adf7f134e003ac386f56ba478506a38b4f622078e1370e929ced3e5699e9274e',
    'c34dba5c42794b5f003fb4ce4d222fb46ff25d852a58a72de34a9f624cda0da3',
    'caa5a76697157c9208ecede154005ae5d13111d3ce1bc8eccf96cb2964509ab1',
    'cc2987855349f216b58408a06e93fff2d2ba46fdf514705f670ceca3a321b85c',
    'd767ed83454152a3ae81aee4b2904b51150f9b98cc5e860c24563429b846fa47',
    'edc560c885a9ac5bf6dbf5fe68e95ee231fb5b22f6225e7b08053b494968a247',
    'f3651ae25754ebc4579b0b5e0686c22456e845b9e8e1acd0ac32c45b99db0c9c',
    'fa333585925a5adecd34f2ea0c17a5253830f2973800e2c71a0975ee9dd45ffb',
})
RULES = {
    'personal-home-path': re.compile(r'(?:[A-Za-z]:[\\/]+Users[\\/]+|/Users/|/home/)[\w.-]+[\\/]'),
    'private-resource-id': re.compile(r'\b(?:tea|srv|dep|exs)-[a-z0-9-]{10,}\b|\b[a-z]{20}\.supabase\.co\b'),
    'private-key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'api-token': re.compile(r'(?:sb_secret_|sbp_|gh[pousr]_|github_pat_|sk-(?:proj-|ant-)?)[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{30,}'),
    'jwt': re.compile(r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}'),
    'credential-url': re.compile(r'[a-z]+://[^\s/:\x22\x27]+:[^\s/@\x22\x27]+@[^\s\x22\x27]+'),
    'personal-phone': re.compile(r'(?<![\w.])(?:09\d{2}[- ]?\d{3}[- ]?\d{3}|\+886[- ]?9\d{2}[- ]?\d{3}[- ]?\d{3})(?![\w.])'),
}
EMAIL = re.compile(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')
PRIVATE_DIRS = {'.git', '.ssh', '.aws', '.venv', '.cache', 'local-only', '.tools', 'node_modules',
                'graphify-out', 'private', 'secrets', 'output', '.playwright-cli'}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, stderr=subprocess.PIPE)


def private_path(name):
    path = PurePosixPath(name.rsplit('!', 1)[-1].replace('\\', '/'))
    return (any(part in PRIVATE_DIRS for part in path.parts)
            or (path.name.startswith('.env') and path.name != '.env.example')
            or path.name in {'.npmrc', '.pypirc', '.netrc', 'id_rsa', 'id_ed25519'}
            or path.suffix.lower() in {'.key', '.pem', '.p12', '.pfx', '.jks', '.db', '.sqlite', '.dump', '.bak'}
            or any('/'+part+'/' in '/'+path.as_posix() for part in ('local-only/data/raw', 'local-only/data/processed'))
            or ('提案' in path.name and path.suffix.lower() == '.pptx')
            or path.name == '野革盃黑客松_專案計畫書_v2.md')


def local_secrets():
    values = set()
    for p in (ROOT/'local-only/.env', ROOT/'.env', ROOT/'web/.env', ROOT/'web/.env.local'):
        if not p.is_file():
            continue
        for line in p.read_text(encoding='utf-8-sig').splitlines():
            key, separator, value = line.partition('=')
            value = value.strip().strip('\"\'')
            if separator and not key.lstrip().startswith('#') and re.search('KEY|TOKEN|SECRET|PASSWORD', key, re.I) and len(value) >= 12:
                values.add(value)
    return values


def inspect(name, raw, approved=(), secrets=(), depth=0):
    issues = []
    if private_path(name):
        issues.append((name, 0, 'private-file'))
    if len(raw) > MAX_BYTES:
        return issues + [(name, 0, 'file-too-large-to-review')]
    if raw.startswith(b'PK\x03\x04'):
        if depth >= 3:
            return issues + [(name, 0, 'archive-depth-limit')]
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(i.file_size for i in archive.infolist()) > MAX_BYTES:
                    return issues + [(name, 0, 'archive-size-limit')]
                for item in archive.infolist():
                    if item.is_dir():
                        continue
                    if '..' in PurePosixPath(item.filename).parts or item.filename.startswith('/'):
                        issues.append((name, 0, 'unsafe-archive-path'))
                    data = archive.read(item)
                    member = name+'!'+item.filename
                    issues.extend(inspect(member, data, approved, secrets, depth+1))
                    if item.filename == 'docProps/core.xml':
                        for node in ET.fromstring(data):
                            if node.tag.split('}')[-1] in ('creator', 'lastModifiedBy') and (node.text or '').strip() not in ('', 'PitchAdvisor TW'):
                                issues.append((member, 0, 'personal-document-author'))
        except (zipfile.BadZipFile, RuntimeError, ET.ParseError):
            issues.append((name, 0, 'unreadable-archive'))
        return issues
    # PDF, images and video need human review; a changed digest invalidates it.
    opaque = PurePosixPath(name).suffix.lower() in {'.pdf', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp4', '.webm'}
    if opaque or (b'\0' in raw[:8192] and not raw.startswith((b'\xff\xfe', b'\xfe\xff'))):
        if hashlib.sha256(raw).hexdigest() not in approved:
            issues.append((name, 0, 'unreviewed-binary'))
        return issues
    text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig', errors='replace')
    for rule, pattern in RULES.items():
        for match in pattern.finditer(text):
            issues.append((name, text.count('\n', 0, match.start())+1, rule))
    for match in EMAIL.finditer(text):
        domain = match.group().split('@')[-1].lower()
        # Upstream public attribution is retained; this does not exempt secrets.
        if name == 'docs/sources/REBas-README.md' or domain.endswith('.noreply.github.com') or domain in ('example.com', 'example.org', 'example.net') or domain.endswith(('.invalid', '.example', '.test')):
            continue
        issues.append((name, text.count('\n', 0, match.start())+1, 'personal-email'))
    for secret in secrets:
        if secret in text:
            issues.append((name, 0, 'local-secret-value'))
    return issues


def entries(mode, refs):
    if mode == 'history':
        revisions = refs or ['--all']
        for line in git('rev-list', '--objects', *revisions).decode('utf-8').splitlines():
            oid, _, name = line.partition(' ')
            kind = git('cat-file', '-t', oid).strip()
            if kind == b'blob':
                yield name, git('cat-file', 'blob', oid)
            elif kind in (b'commit', b'tag'):
                yield 'git-metadata/'+oid, git('cat-file', kind.decode(), oid)
    elif mode == 'staged':
        for item in git('ls-files', '--stage', '-z').decode('utf-8').split('\0'):
            if not item:
                continue
            info, name = item.split('\t', 1)
            filemode, oid, stage = info.split()
            if stage != '0' or filemode in ('120000', '160000'):
                raise ValueError('Unmerged entries, symlinks and submodules require manual review')
            yield name, git('cat-file', 'blob', oid)
    else:
        for name in sorted(set(git('ls-files', '--cached', '--others', '--exclude-standard', '-z').decode('utf-8').split('\0')) - {''}):
            path = ROOT/name
            if path.is_symlink():
                raise ValueError('Symlinks require manual review')
            if path.is_file():
                yield name, path.read_bytes()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['worktree', 'staged', 'history'], default='worktree')
    parser.add_argument('--ref', action='append', default=[])
    args = parser.parse_args()
    for ref in args.ref:
        if not re.fullmatch(r'[a-fA-F0-9]{40,64}', ref):
            parser.error('History refs must be full commit hashes')
    executable = ROOT/'.tools/gitleaks'/('gitleaks.exe' if os.name == 'nt' else 'gitleaks')
    if not executable.is_file():
        raise SystemExit('Security check blocked: run python scripts/setup_security.py first.')
    approved = REVIEWED_MEDIA_SHA256
    issues, count = [], 0
    secrets = local_secrets()
    with tempfile.TemporaryDirectory(prefix='pitchadvisor-security-') as temp:
        stage = Path(temp)/'files'
        stage.mkdir()
        lookup = {}
        for name, raw in entries(args.mode, args.ref):
            count += 1
            issues.extend(inspect(name, raw, approved, secrets))
            target = stage/(str(count)+PurePosixPath(name).suffix)
            target.write_bytes(raw)
            lookup[target.name] = name
        config = Path(temp)/'gitleaks.toml'
        config.write_text('[extend]\nuseDefault = true\n', encoding='utf-8')
        report = Path(temp)/'gitleaks.json'
        empty_ignore = Path(temp)/'.gitleaksignore'
        empty_ignore.write_text('', encoding='utf-8')
        result = subprocess.run([str(executable), 'dir', str(stage), '--redact=100', '--no-banner', '--no-color',
            '--config', str(config), '--ignore-gitleaks-allow', '--gitleaks-ignore-path', str(empty_ignore),
            '--max-archive-depth=3', '--report-format=json', '--report-path', str(report)], capture_output=True)
        if result.returncode not in (0, 1):
            raise SystemExit('Security check blocked: Gitleaks could not complete (details suppressed).')
        if report.is_file():
            for finding in json.loads(report.read_text(encoding='utf-8')):
                source = Path(finding['File']).name
                issues.append((lookup.get(source, 'archive-member'), finding['StartLine'], 'gitleaks:'+finding['RuleID']))
        if result.returncode == 1 and not issues:
            raise SystemExit('Security check blocked: secret scanner reported findings without a usable report.')
    for name, line, rule in sorted(set(issues)):
        print(f'BLOCKED {name}:{line} [{rule}]')
    print(f'Security check: {count} entries; {len(set(issues))} findings; mode={args.mode}. Values are never printed.')
    return 1 if issues else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.CalledProcessError):
        raise SystemExit('Security check could not finish; commit/push blocked. No sensitive details printed.')
