// Only transport candidate evidence. The audit must still check every input.
const { createHash } = require('node:crypto');
const { execFileSync } = require('node:child_process');
const { mkdtempSync, realpathSync, writeFileSync } = require('node:fs');
const { isAbsolute, join } = require('node:path');

function requireMatch(condition) {
  if (!condition) throw Error('ineligible evidence');
}

// Never extract archive paths. Bound both the transport and the decoded file.
const unpack = `
import io, stat, sys, zipfile
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
    entry, = z.infolist()
    if (entry.orig_filename != sys.argv[1] or not 0 < entry.file_size <= 1048576
            or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
        sys.exit(1)
    data = z.read(entry)
    if len(data) != entry.file_size:
        sys.exit(1)
    sys.stdout.buffer.write(data)
`;

async function restore({github, context, core}, temp = process.env.RUNNER_TEMP) {
  try {
    requireMatch(isAbsolute(temp) && realpathSync(temp) === temp &&
      !temp.startsWith(process.cwd() + '/') && temp !== process.cwd());
    const {repository, pull_request: pr} = context.payload;
    const sha = pr.base.sha;
    const repo = context.repo;
    const same = r => Number.isSafeInteger(repository.id) && r?.id === repository.id && r.full_name === repository.full_name;
    requireMatch(context.eventName === 'pull_request' && context.ref === 'refs/pull/' + pr.number + '/merge' &&
      Number.isSafeInteger(pr.number) && pr.base.ref === 'main' &&
      same(pr.base.repo) && same(pr.head.repo) && /^[a-f0-9]{40}$/.test(sha) &&
      repository.full_name === repo.owner + '/' + repo.repo);
    const signal = AbortSignal.timeout(15000);
    const opts = {...repo, request: {signal, timeout: 5000}};
    const api = github.rest.actions;
    async function select() {
      const {data} = await api.listWorkflowRuns({...opts, workflow_id: 'ci.yml',
        event: 'push', branch: 'main', head_sha: sha, per_page: 2});
      const [run] = data.workflow_runs;
      requireMatch(data.total_count === 1 && data.workflow_runs.length === 1 &&
        Number.isSafeInteger(run.id) && run.run_attempt === 1 &&
        run.path === '.github/workflows/ci.yml' && run.event === 'push' &&
        run.head_branch === 'main' && run.head_sha === sha &&
        same(run.repository) && same(run.head_repository) &&
        run.status === 'completed' && run.conclusion === 'success');
      return run.id;
    }
    const id = await select();
    const {data} = await api.listWorkflowRunArtifacts({...opts, run_id: id, per_page: 100});
    const artifacts = data.artifacts.filter(a => a.name.startsWith('p90-audit-'));
    requireMatch(data.total_count === data.artifacts.length && artifacts.length === 8 &&
      new Set(artifacts.map(a => a.id)).size === 8);
    const dir = mkdtempSync(join(temp, 'p90-base-'));
    for (let i = 0; i < 8; i++) {
      const a = artifacts.find(x => x.name === 'p90-audit-1-' + i);
      requireMatch(a && !signal.aborted);
      const run = a.workflow_run;
      requireMatch(Number.isSafeInteger(a.id) && a.expired === false &&
        a.size_in_bytes > 0 && a.size_in_bytes <= 1100000 &&
        run.id === id && run.repository_id === repository.id &&
        run.head_repository_id === repository.id && run.head_branch === 'main' && run.head_sha === sha);
      const response = await api.downloadArtifact({...opts, artifact_id: a.id, archive_format: 'zip'});
      const bytes = Buffer.from(response.data);
      requireMatch(bytes.length === a.size_in_bytes &&
        'sha256:' + createHash('sha256').update(bytes).digest('hex') === a.digest);
      const file = 'audit-' + i + '.json';
      const body = execFileSync('python3', ['-I', '-c', unpack, file],
        {input: bytes, timeout: 2000, maxBuffer: 1048576, env: {PATH: process.env.PATH},
         stdio: ['pipe', 'pipe', 'pipe']});
      const record = JSON.parse(body.toString('utf8'));
      requireMatch(record.version === 1 && record.repository === repository.full_name.toLowerCase() &&
        record.shard === i && record.count === 8 && record.sha === sha &&
        record.mode === 'exhaustive' && record.passed === true);
      writeFileSync(join(dir, file), body, {flag: 'wx', mode: 0o600});
    }
    requireMatch(await select() === id && !signal.aborted);
    core.exportVariable('P90_BASE_SHA', sha);
    core.exportVariable('P90_BASE_PROOF_DIR', dir);
    core.info('Staged eight audit candidates from main run ' + id + '. Input validation still required.');
  } catch {
    core.info('No complete trusted audit evidence. Running the full shard.');
  }
}

module.exports = restore;
