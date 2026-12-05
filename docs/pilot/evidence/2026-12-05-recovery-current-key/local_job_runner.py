"""Run postgres-m1's checked-in shell steps locally; never uploads source.

GitHub checkout/setup actions are represented by an immutable git archive and a
Python 3.11 container. The job shell commands and zero-skip guard are unchanged.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from xml.etree import ElementTree

import yaml

root = Path(r'C:\Users\21330\Documents\workflo\.worktrees\pilot-14day')
evidence = root / 'docs/pilot/evidence/2026-12-05-recovery-current-key'
evidence.mkdir(parents=True, exist_ok=True)
config = root.parent / 'pilot-test-tools/docker-empty'
config.mkdir(exist_ok=True)
docker = ['rtk', 'proxy', 'docker', '--config', str(config)]
source = subprocess.check_output(['rtk', 'proxy', 'git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
assert source == '0b911a7b55db04503454b8a7c4151e87a714e0cc', source
workflow = root / '.github/workflows/control-plane.yml'
job = yaml.safe_load(workflow.read_text())['jobs']['postgres-m1']
archive = root.parent / 'pilot-test-tools/p1-ci-source.tar'
subprocess.run(['rtk', 'proxy', 'git', 'archive', '--format=tar', '--output', str(archive), source,
                'apps/control-plane', 'apps/sandbox-executor', 'packages/workflo-schema',
                'packages/workflo-utils', 'packages/sandbox-isolation', 'worker'], cwd=root, check=True)
records, created = [], []
counter = 0

def run(label, arguments, *, check=True):
    global counter
    counter += 1
    print(f'[{counter}] {label}', flush=True)
    result = subprocess.run([*docker, *arguments], cwd=root, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    name = f'{counter:02d}-{label}.txt'
    (evidence / name).write_bytes(result.stdout.encode('utf-8'))
    records.append({'label': label, 'command': [*docker, *arguments], 'exit_code': result.returncode, 'transcript': name})
    (evidence / 'job-commands.json').write_bytes((json.dumps(records, indent=2) + '\n').encode())
    print(result.stdout[-1800:], flush=True)
    if check and result.returncode:
        raise RuntimeError(f'{label} exited {result.returncode}')
    return result

pg_name = 'workflo-p1-key-postgres-0b911a7'
py_name = 'workflo-p1-key-python-0b911a7'
python_image = 'python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1'
try:
    # Never replace or delete a pre-existing container.
    for name in (pg_name, py_name):
        found = run('check-name-' + name, ['container', 'inspect', name], check=False)
        if found.returncode == 0:
            raise RuntimeError('task container name is already in use')
    arguments = ['run', '-d', '--name', pg_name]
    for key, value in job['services']['postgres']['env'].items():
        arguments.extend(['-e', f'{key}={value}'])
    arguments.append(job['services']['postgres']['image'])
    run('start-postgres', arguments)
    created.append(pg_name)
    for _ in range(60):
        ready = subprocess.run([*docker, 'exec', pg_name, 'pg_isready', '-U', 'postgres', '-d', 'workflo_test'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if ready.returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError('isolated PostgreSQL did not become ready')
    run('start-python', ['run', '-d', '--name', py_name, '--network', 'container:' + pg_name,
                         python_image, 'sleep', 'infinity'])
    created.append(py_name)
    run('copy-tracked-source', ['cp', str(archive), py_name + ':/source.tar'])
    run('prepare-runner', ['exec', py_name, 'bash', '-euo', 'pipefail', '-c',
                          'mkdir /work; tar -xf /source.tar -C /work; apt-get update; apt-get install -y --no-install-recommends postgresql-client'])
    run('versions', ['exec', py_name, 'bash', '-euo', 'pipefail', '-c', 'python --version; psql --version'])
    run('postgres-version', ['exec', pg_name, 'postgres', '--version'])
    for step in job['steps']:
        if 'run' not in step:
            continue
        args = ['exec', '-w', '/work/' + step.get('working-directory', '.'),
                '-e', 'PYTHONUNBUFFERED=1']
        for key, value in {**job.get('env', {}), **step.get('env', {})}.items():
            args.extend(['-e', f'{key}={value}'])
        args.extend([py_name, 'bash', '-euo', 'pipefail', '-c', step['run']])
        run('job-' + str(sum(r['label'].startswith('job-') for r in records) + 1), args)
    run('copy-junit', ['cp', py_name + ':/work/apps/control-plane/postgres-m1.xml', str(evidence / 'postgres-m1.xml')])
    totals = {key: 0 for key in ('tests', 'failures', 'errors', 'skipped')}
    for suite in ElementTree.parse(evidence / 'postgres-m1.xml').getroot().iter('testsuite'):
        for key in totals:
            totals[key] += int(suite.get(key, '0'))
    assert totals['tests'] and not any(totals[k] for k in ('failures', 'errors', 'skipped')), totals
    report = {'source_commit': source, 'workflow': '.github/workflows/control-plane.yml',
              'workflow_sha256': hashlib.sha256(workflow.read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
              'job': 'postgres-m1', 'execution': 'LOCAL_CONTAINER_JOB_STEPS, not hosted GitHub Actions',
              'python_image': python_image, 'postgres_image': job['services']['postgres']['image'],
              'source_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
              'totals': totals, 'exit_code': 0,
              'limitations': ['GitHub checkout/setup actions replaced by local tracked source archive and pinned Python image.',
                              'No push or PR; real KVM and other pilot release gates remain incomplete.']}
    (evidence / 'job-result.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())
    print('PASS postgres-m1 job steps: ' + json.dumps(totals), flush=True)
finally:
    for name in reversed(created):
        run('remove-task-' + name, ['rm', '-f', name], check=False)
