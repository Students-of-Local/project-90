// Step names are candidates only. Python independently reconstructs every receipt.
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const prefix = 'P90 audit v1 ';
const good = item => item.status === 'completed' && item.conclusion === 'success';
const id = n => Number.isSafeInteger(n) && n > 0;
function check(value) { if (!value) throw Error('unverified audit'); }
function one(items) { check(items.length === 1); return items[0]; }

function digest(jobs, i) {
  const job = one(jobs.filter(j => j.name === `Stage 2b: Honesty Audit (shard ${i}/16)`));
  const steps = job.steps;
  check(good(job) && steps.every((s, k) => id(s.number) && (!k || steps[k-1].number < s.number)));
  const audit = one(steps.filter(s => s.name === "Audit every skill's scripts and files for honesty faults"));
  const compute = one(steps.filter(s => s.name === 'Compute exhaustive receipt digest'));
  const marker = one(steps.filter(s => s.name.startsWith(prefix)));
  check([audit, compute, marker].every(good) && audit.number < compute.number && compute.number < marker.number);
  const match = /^P90 audit v1 (1[0-5]|[0-9]) ([a-f0-9]{64})$/.exec(marker.name);
  check(match && Number(match[1]) === i);
  return match[2];
}

async function candidates(github, context, root) {
  const {repository, pull_request: pr} = context.payload;
  const {owner, repo} = context.repo;
  const same = r => r.id === repository.id && r.full_name === repository.full_name;
  check(id(repository.id) && repository.full_name === owner+'/'+repo && repository.full_name.toLowerCase() === 'students-of-local/project-90');
  check(context.eventName === 'pull_request' && id(pr.number) && context.ref === `refs/pull/${pr.number}/merge`);
  check(pr.base.ref === 'main' && same(pr.head.repo) && same(pr.base.repo));
  const parents = execFileSync('git', ['--no-replace-objects', 'rev-list', '--parents', '-1', 'HEAD'],
    {cwd: root, timeout: 3000, encoding: 'utf8', stdio: ['ignore','pipe','ignore']}).trim().split(' ');
  const sha = parents[1];
  check(parents.length === 3 && parents[0] === context.sha && parents[2] === pr.head.sha);
  check(sha === pr.base.sha && /^[0-9a-f]{40}$/.test(sha));
  const signal = AbortSignal.timeout(15000);
  const opts = {owner, repo, request: {timeout: 5000, signal}};
  async function select() {
    const {data} = await github.rest.actions.listWorkflowRuns({...opts, workflow_id: 'ci.yml',
      event: 'push', branch: 'main', head_sha: sha, per_page: 2});
    const run = one(data.workflow_runs);
    check(data.total_count === 1 && id(run.id) && id(run.workflow_id) && run.path === '.github/workflows/ci.yml');
    check(run.run_attempt === 1 && run.event === 'push' && run.head_branch === 'main' && run.head_sha === sha);
    check(same(run.repository) && same(run.head_repository) && good(run));
    return run;
  }
  const run = await select();
  const {data} = await github.request('GET /repos/{owner}/{repo}/actions/runs/{run_id}/attempts/{attempt_number}/jobs',
    {...opts, run_id: run.id, attempt_number: 1, per_page: 100});
  const jobs = data.jobs;
  check(data.total_count === jobs.length && jobs.length <= 100 && new Set(jobs.map(j => j.id)).size === jobs.length);
  check(jobs.every(j => id(j.id) && j.run_id === run.id && j.run_attempt === 1 &&
    j.head_sha === sha && j.head_branch === 'main' && j.workflow_name === 'CI'));
  check(good(one(jobs.filter(j => j.name === 'check'))));
  check(jobs.filter(j => j.name.startsWith('Stage 2b:')).length === 16);
  check(jobs.flatMap(j => j.steps).filter(s => s.name.startsWith(prefix)).length === 16);
  const hashes = Array.from({length: 16}, (_, i) => digest(jobs, i));
  const final = await select(); // A rerun may have started during lookup.
  check(new Set(hashes).size === 16 && !signal.aborted && final.id === run.id && final.workflow_id === run.workflow_id);
  return {sha, hashes};
}

exports.stage = async function ({github, context, core}, root = process.cwd(), temp = process.env.RUNNER_TEMP) {
  let result, dir;
  try {
    check(path.isAbsolute(temp) && fs.realpathSync(temp) === temp && !temp.startsWith(root+'/') && temp !== root);
    result = await candidates(github, context, root);
    dir = fs.mkdtempSync(path.join(temp, 'p90-base-'));
    result.hashes.forEach((hash, i) => fs.writeFileSync(path.join(dir, `audit-${i}.sha256`), hash, {flag: 'wx', mode: 0o600}));
  } catch {
    core.warning('Main audit evidence unavailable or ambiguous. Run the full shard.');
    return;
  }
  core.exportVariable('P90_BASE_SHA', result.sha);
  core.exportVariable('P90_BASE_PROOF_DIR', dir);
  core.info('Sixteen main audit digests staged for CLI validation.');
};
