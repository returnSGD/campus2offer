"""Preserve compiled releases and advance the README download counter once."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parent.parent
ZONE = ZoneInfo('Asia/Shanghai')
COUNTER = re.compile(r'历史发布版本（成书文件）下载计数：(\d+)次')
STATE = re.compile(r'<!-- campus2offer-downloads\n(.*?)\n-->', re.S)
BUILD = re.compile(r'<!-- campus2offer-build (.*?) -->')


def command(*args, data=None, cwd=ROOT):
    result = subprocess.run(args, input=data, capture_output=True, cwd=cwd, timeout=90)
    if result.returncode:
        raise RuntimeError(f'{args[0]} failed: ' + result.stderr.decode('utf-8', errors='replace'))
    return result.stdout


def timestamp():
    return datetime.now(ZONE).isoformat(timespec='seconds')


class GitHub:
    def __init__(self, repo):
        self.repo = repo

    def api(self, path, method='GET', payload=None):
        args = ['gh', 'api', '--method', method, f'repos/{self.repo}/{path}']
        data = None
        if payload is not None:
            args += ['--input', '-']
            data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        return json.loads(command(*args, data=data))

    def listing(self, path):
        pages = json.loads(command('gh', 'api', '--paginate', '--slurp',
                                   f'repos/{self.repo}/{path}?per_page=100'))
        if not isinstance(pages, list) or any(not isinstance(page, list) for page in pages):
            raise ValueError(f'Unexpected paginated response: {path}')
        return [item for page in pages for item in page]

    def pdf_versions(self):
        versions = []
        seen = set()
        for release in self.listing('releases'):
            if release['draft']:
                continue
            for asset in self.listing(f'releases/{release["id"]}/assets'):
                if asset['name'].startswith('campus2offer-') and asset['name'].endswith('.pdf'):
                    if asset['id'] in seen:
                        raise ValueError('Duplicate PDF asset ID in release listing')
                    seen.add(asset['id'])
                    versions.append({'asset_id': asset['id'], 'name': asset['name'],
                                     'download_count': asset['download_count'],
                                     'url': asset['browser_download_url'], 'release_tag': release['tag_name']})
        return versions

    def main_head(self):
        return self.api('git/ref/heads/main')['object']['sha']

    def source_is_current(self, source, head):
        if source == head:
            return True
        comparison = self.api(f'compare/{source}...{head}')
        # README-only counter commits do not change any compilation input.
        return comparison['status'] == 'ahead' and all(
            item['filename'] == 'README.md' for item in comparison['files'])

    def readme(self, commit):
        document = self.api(f'contents/README.md?ref={commit}')
        if document['encoding'] != 'base64':
            raise ValueError('Unsupported README encoding')
        return base64.b64decode(document['content']).decode('utf-8')

    def commit_readme(self, head, text):
        request = {
            'query': 'mutation($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}',
            'variables': {'input': {'branch': {'repositoryNameWithOwner': self.repo, 'branchName': 'main'},
                          'expectedHeadOid': head,
                          'message': {'headline': '[ci] docs: 更新成书文件下载计数'},
                          'fileChanges': {'additions': [{'path': 'README.md',
                              'contents': base64.b64encode(text.encode('utf-8')).decode('ascii')}]}}},
        }
        result = json.loads(command('gh', 'api', 'graphql', '--input', '-',
                                    data=json.dumps(request, ensure_ascii=False).encode('utf-8')))
        if result.get('errors'):
            raise RuntimeError('README commit rejected: ' + json.dumps(result['errors'], ensure_ascii=False))
        return result['data']['createCommitOnBranch']['commit']['oid']


@dataclass(frozen=True)
class CounterUpdate:
    text: str
    previous: int
    total: int
    increment: int
    baseline: int


def observed_counts(versions):
    counts = {}
    for item in versions:
        ident, count = item['asset_id'], item['download_count']
        if type(ident) is not int or ident <= 0 or str(ident) in counts:
            raise ValueError('Invalid or duplicate PDF asset ID')
        if type(count) is not int or count < 0:
            raise ValueError(f'Invalid download count for PDF asset {ident}')
        counts[str(ident)] = count
    return counts


def update_counter(text, versions, *, initialize=None, checked_at=None):
    counters, states = list(COUNTER.finditer(text)), list(STATE.finditer(text))
    if len(counters) != 1:
        raise ValueError('README must contain exactly one download counter')
    previous = int(counters[0][1])
    live = observed_counts(versions)
    if initialize is not None:
        if states or type(initialize) is not int or initialize < 0 or previous != initialize:
            raise ValueError('Counter initialization requires a matching, uninitialized README baseline')
        state = {'schema_version': 1, 'baseline': initialize, 'assets': {}}
        increment = 0  # Existing downloads are included in the author-supplied baseline.
    else:
        if len(states) != 1:
            raise ValueError('README download checkpoint is missing or duplicated')
        state = json.loads(states[0][1])
        if not isinstance(state, dict) or state.get('schema_version') != 1 or type(state.get('baseline')) is not int or state['baseline'] < 0:
            raise ValueError('Invalid download checkpoint schema or baseline')
        if previous < state['baseline'] or not isinstance(state.get('assets'), dict):
            raise ValueError('README total or checkpoint is inconsistent')
        for ident, count in state['assets'].items():
            if not ident.isdigit() or type(count) is not int or count < 0:
                raise ValueError('Invalid saved download checkpoint')
            if ident not in live:
                raise ValueError(f'Previously counted PDF asset is missing: {ident}')
            if live[ident] < count:
                raise ValueError(f'Download count decreased for PDF asset {ident}')
        increment = sum(count - state['assets'].get(ident, 0) for ident, count in live.items())
        if live == state['assets']:
            return CounterUpdate(text, previous, previous, 0, state['baseline'])
    total = previous + increment
    state.update(assets=live, updated_at=checked_at or timestamp())
    replacement = f'<!-- campus2offer-downloads\n{json.dumps(state, ensure_ascii=False, sort_keys=True)}\n-->'
    text = COUNTER.sub(f'历史发布版本（成书文件）下载计数：{total}次', text, count=1)
    if states:
        text = STATE.sub(lambda _: replacement, text, count=1)
    else:
        position = COUNTER.search(text).end()
        position = text.find('\n', position)
        if position < 0:
            raise ValueError('Counter line must end with a newline')
        text = text[:position + 1] + '\n' + replacement + '\n' + text[position + 1:]
    return CounterUpdate(text, previous, total, increment, state['baseline'])


def prepare(github, *, initialize=None, check=False, path=ROOT / 'README.md'):
    original = path.read_text(encoding='utf-8')
    update = update_counter(original, github.pdf_versions(), initialize=initialize)
    if update.text != original:
        if check:
            raise ValueError('README 下载计数待更新；运行 python .github/release.py prepare 后提交 README。')
        path.write_text(update.text, encoding='utf-8')
    print(f'README downloads: {update.previous} + {update.increment} = {update.total}')
    return update


def sync_readme(github, source, versions):
    head = github.main_head()
    original = github.readme(head)
    update = update_counter(original, versions)
    eligible = github.source_is_current(source, head)
    if eligible and update.text != original:
        head = github.commit_readme(head, update.text)
    elif not eligible:
        print('::notice::main 已有新的构建输入，保留本次历史版本，不回写 README 或回退最新版。')
        return {'commit': head, 'total': update.previous, 'increment': 0, 'baseline': update.baseline}
    print(f'README downloads: {update.previous} + {update.increment} = {update.total}')
    return {'commit': head, 'total': update.total, 'increment': update.increment, 'baseline': update.baseline}


def download_json(github, asset):
    data = command('gh', 'api', f'repos/{github.repo}/releases/assets/{asset["id"]}',
                   '-H', 'Accept: application/octet-stream')
    if asset['digest'] != 'sha256:' + hashlib.sha256(data).hexdigest():
        raise ValueError('Release manifest digest mismatch')
    return json.loads(data)


def upload(github, release, path):
    assets = github.listing(f'releases/{release["id"]}/assets')
    existing = next((item for item in assets if item['name'] == path.name), None)
    digest = 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()
    if existing is None:
        command('gh', 'release', 'upload', release['tag_name'], str(path), '--repo', github.repo)
        existing = next(item for item in github.listing(f'releases/{release["id"]}/assets')
                        if item['name'] == path.name)
    if existing['digest'] != digest:
        raise ValueError(f'Existing asset was preserved; digest mismatch: {path.name}')
    return existing


def publish(github):
    source = os.environ['GITHUB_SHA']
    if command('git', 'rev-parse', 'HEAD').decode().strip() != source:
        raise ValueError('Checkout does not match the triggering commit')
    run_id, attempt = os.environ['GITHUB_RUN_ID'], os.environ['GITHUB_RUN_ATTEMPT']
    if not run_id.isdigit() or not attempt.isdigit():
        raise ValueError('Invalid workflow run identity')
    tag = f'book-{run_id}-{attempt}'
    base = f'https://github.com/{github.repo}/releases/download/{tag}/'
    pdf = ROOT / os.environ['PDFNAME']
    if not pdf.read_bytes().startswith(b'%PDF-'):
        raise ValueError('Expected a compiled PDF')
    pages = len(list((ROOT / 'out/png').glob('page-*.png')))
    if pages < 1:
        raise ValueError('Rendered PDF pages are missing')
    releases = github.listing('releases')
    release = next((item for item in releases if item['tag_name'] == tag), None)
    if release and not release['draft']:
        match = BUILD.search(release['body'])
        identity = json.loads(match[1]) if match else None
        if not identity or (identity['source_commit'], identity['run_id'], identity['attempt']) != (source, run_id, attempt):
            raise ValueError('Published release has a different build identity')
        print(f'Release already published; preserved without changes: {release["html_url"]}')
        return release

    versions = github.pdf_versions()
    counter = sync_readme(github, source, versions)
    meta = {'source_commit': source, 'run_id': run_id, 'attempt': attempt,
            'built_at': timestamp(), 'date': datetime.now(ZONE).strftime('%Y%m%d'), 'pages': pages}
    if release:
        match = BUILD.search(release['body'])
        if not match:
            raise ValueError('Existing draft lacks build identity')
        meta = json.loads(match[1])
        if (meta['source_commit'], meta['run_id'], meta['attempt'], meta['pages']) != (source, run_id, attempt, pages):
            raise ValueError('Existing draft build identity does not match')
    marker = '<!-- campus2offer-build ' + json.dumps(meta, ensure_ascii=False) + ' -->'
    title = f'成书版｜{pages} 页｜{source[:7]}｜{meta["built_at"]}'
    if release is None:
        release = github.api('releases', 'POST', {'tag_name': tag, 'target_commitish': source,
                             'name': title, 'body': marker, 'draft': True, 'prerelease': False,
                             'make_latest': 'false'})

    directory = Path(os.environ['RUNNER_TEMP']) / tag
    directory.mkdir(exist_ok=True)
    target = directory / f'campus2offer-{meta["date"]}.pdf'
    shutil.copy2(pdf, target)
    current = upload(github, release, target)
    # Draft assets can expose temporary URLs; published links use the fixed version tag.
    current['browser_download_url'] = base + current['name']
    archive = directory / 'campus2offer-src.zip'
    command('git', 'archive', '--format=zip', '-o', str(archive), source)
    upload(github, release, archive)

    manifest_asset = next((item for item in github.listing(f'releases/{release["id"]}/assets')
                           if item['name'] == 'campus2offer-downloads.json'), None)
    if manifest_asset:
        stats = download_json(github, manifest_asset)
        if stats['build'] != meta or stats['current_pdf']['asset_id'] != current['id']:
            raise ValueError('Existing release manifest has a different build identity')
    else:
        versions.append({'asset_id': current['id'], 'name': current['name'], 'download_count': current['download_count'],
                         'url': current['browser_download_url'], 'release_tag': tag})
        observed_counts(versions)
        stats = {'schema_version': 2, 'updated_at': timestamp(), 'build': meta,
                 'total_downloads': counter['total'], 'baseline': counter['baseline'],
                 'increment_added': counter['increment'], 'readme_commit': counter['commit'],
                 'observed_pdf_downloads': sum(item['download_count'] for item in versions),
                 'current_pdf': {'asset_id': current['id'], 'name': current['name'],
                                 'url': current['browser_download_url'], 'pages': pages}, 'versions': versions}
        manifest = directory / 'campus2offer-downloads.json'
        manifest.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        upload(github, release, manifest)

    notes = [f'自动编译于 {meta["built_at"]}', '', f'- [成书 PDF：{current["name"]}]({current["browser_download_url"]})',
             f'- 页数：{pages}', f'- 书稿提交：`{source}`', f'- [本版源码]({base}campus2offer-src.zip)', '',
             f'历史发布版本（成书文件）下载计数：{stats["total_downloads"]}次',
             f'计数更新时间：{stats["updated_at"]}；以 README 上次累计值加各 PDF 新增下载更新。',
             f'[本版下载统计快照]({base}campus2offer-downloads.json)', '',
             f'[查看全部历史版本](https://github.com/{github.repo}/releases)', '', marker]
    latest = github.source_is_current(source, github.main_head())
    result = github.api(f'releases/{release["id"]}', 'PATCH', {'draft': False, 'name': title,
                        'body': '\n'.join(notes), 'make_latest': 'true' if latest else 'false'})
    print(f'Published {tag}: {current["name"]}; README downloads: {stats["total_downloads"]}')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'publish'))
    parser.add_argument('--initialize', type=int)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    repo = os.environ.get('GITHUB_REPOSITORY') or command(
        'gh', 'repo', 'view', '--json', 'nameWithOwner', '--jq', '.nameWithOwner').decode().strip()
    github = GitHub(repo)
    if args.action == 'prepare':
        prepare(github, initialize=args.initialize, check=args.check)
    elif args.initialize is not None or args.check:
        parser.error('--initialize and --check are only valid with prepare')
    else:
        publish(github)


if __name__ == '__main__':
    main()
