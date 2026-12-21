const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {stage} = require('../scripts/ci_audit_proofs.cjs');

test('only a complete, stable first main attempt can stage audit digests', async t => {
  const temp = fs.mkdtempSync(fs.realpathSync(require('node:os').tmpdir())+'/audit-');
  t.after(() => fs.rmSync(temp, {recursive: true, force: true}));
  const root = temp+'/repo';
  fs.mkdirSync(root);
  const git = (...args) => execFileSync('git', ['-c','user.name=test','-c','user.email=t@example.invalid',
    '-c','commit.gpgsign=false', ...args], {cwd: root, encoding: 'utf8', timeout: 3000}).trim();
  git('init','-q','-b','main');
  git('commit','-qm','base','--allow-empty');
  const base = git('rev-parse','HEAD');
  git('switch','-qc','tip');
  git('commit','-qm','tip','--allow-empty');
  const tip = git('rev-parse','HEAD');
  git('switch','-q','main');
  git('merge','-q','--no-ff','-m','merge','tip');
  const sha = git('rev-parse','HEAD');
  const repository = {id: 7, full_name: 'Students-of-Local/project-90'};
  const success = {status: 'completed', conclusion: 'success'};
  const digest = i => i.toString(16).repeat(64);

  async function attempt(change) {
    const pr = {number: 1, head: {sha: tip, repo: {...repository}}, base: {ref: 'main', sha: base, repo: repository}};
    const context = {eventName: 'pull_request', ref: 'refs/pull/1/merge', sha, payload: {repository, pull_request: pr},
      repo: {owner: 'Students-of-Local', repo: 'project-90'}};
    const common = {...success, run_attempt: 1, head_sha: base, head_branch: 'main'};
    const run = {...common, id: 3, workflow_id: 4, path: '.github/workflows/ci.yml', event: 'push', repository, head_repository: {...repository}};
    const final = structuredClone(run);
    const job = {...common, workflow_name: 'CI', run_id: 3};
    const jobs = Array.from({length: 16}, (_, i) => ({...job, id: i+1, name: `Stage 2b: Honesty Audit (shard ${i}/16)`,
      steps: ["Audit every skill's scripts and files for honesty faults", 'Compute exhaustive receipt digest',
        `P90 audit v1 ${i} ${digest(i)}`].map((name, k) => ({...success, name, number: k+1}))}));
    jobs.push({...job, name: 'check', id: 17, steps: []});
    let calls = 0;
    const runs = [run];
    const github = {rest: {actions: {listWorkflowRuns: () => ({data: {total_count: runs.length,
      workflow_runs: calls++ ? [final] : runs}})}}, request: (route, opts) => {
      assert.match(route, /attempts\/\{attempt_number\}\/jobs$/);
      assert.equal(opts.attempt_number, 1);
      assert.equal(opts.run_id, 3);
      return {data: {total_count: 17, jobs}};
    }};
    const env = {}, warnings = [];
    const core = {exportVariable: (k,v) => env[k] = v, info() {}, warning: m => warnings.push(m)};
    if (change) change({pr, run, final, runs, jobs, github, steps: jobs[3].steps});
    await stage({context, github, core}, root, temp);
    if (change) {
      assert.deepEqual(env, {}, String(change));
      assert.equal(warnings.length, 1);
    } else {
      assert.equal(calls, 2);
      assert.equal(env.P90_BASE_SHA, base);
      const dir = env.P90_BASE_PROOF_DIR;
      assert.equal(fs.readdirSync(dir).length, 16);
      for (let i = 0; i < 16; i++) assert.equal(fs.readFileSync(`${dir}/audit-${i}.sha256`, 'ascii'), digest(i));
    }
  }
  await attempt();
  for (const change of [
    x => x.pr.head.repo.id++, x => x.pr.head.sha = base, x => x.pr.base.sha = tip, x => x.run.event = 'pull_request',
    x => x.run.path = 'other', x => x.run.head_repository.id++, x => x.run.head_branch = 'topic', x => x.run.head_sha = tip,
    x => x.run.run_attempt++, x => x.runs.push(x.run), x => x.final.run_attempt++, x => x.final.id++,
    x => x.jobs[0].run_id++, x => x.jobs[3].run_attempt++, x => x.jobs[2].id++, x => x.jobs[4].head_sha = tip,
    x => x.jobs[16].conclusion = 'failure', x => x.jobs.pop(), x => x.jobs[0].name = x.jobs[1].name,
    x => x.jobs[15].steps[2].name = `P90 audit v1 16 ${digest(15)}`,
    x => x.jobs[0].steps[2].name = `P90 audit v1 00 ${digest(0)}`,
    x => x.steps[0].conclusion = 'failure', x => x.steps[1].status = 'skipped', x => x.steps[2].number = 1,
    x => x.steps.reverse(), x => x.steps.pop(), x => x.steps.push({...x.steps[2], number: 4}),
    x => x.steps[2].name += 'a', x => x.steps[2].name = x.jobs[0].steps[2].name, x => x.github.request = null,
  ]) await attempt(change);
});
