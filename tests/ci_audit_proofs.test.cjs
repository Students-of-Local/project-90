const test = require('node:test');
const assert = require('node:assert/strict');
const {mkdtempSync, readFileSync, readdirSync, rmSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join} = require('node:path');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const restore = require('../scripts/ci_audit_proofs.cjs');

const sha = '7'.repeat(40);
const repository = {id: 21, full_name: 'example/project'};
function receipt(i) {
  return JSON.stringify({version: 1, repository: repository.full_name, sha, shard: i, count: 8,
    mode: 'exhaustive', passed: true, skills: {}, shared: 'e'.repeat(64)});
}
function zip(name, size = 0, body = receipt(0)) {
  return execFileSync('python3', ['-I', '-c', `
import sys, zipfile
with zipfile.ZipFile(sys.stdout.buffer, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr(sys.argv[1], sys.stdin.buffer.read() + b' ' * int(sys.argv[2]))
`, name, String(size)], {input: body});
}
const files = Array.from({length: 8}, (_, i) => zip('audit-' + i + '.json', 0, receipt(i)));
function metadata(data) {
  return {size_in_bytes: data.length, digest: 'sha256:' + createHash('sha256').update(data).digest('hex')};
}

async function exercise(t, change, eligible = false) {
  const temp = mkdtempSync(join(tmpdir(), 'audit-transport-'));
  t.after(() => rmSync(temp, {recursive: true, force: true}));
  const run = {id: 70, run_attempt: 1, path: '.github/workflows/ci.yml', event: 'push', head_branch: 'main',
    head_sha: sha, repository, head_repository: repository, status: 'completed', conclusion: 'success'};
  const context = {ref: 'refs/pull/12/merge', repo: {owner: 'example', repo: 'project'}, eventName: 'pull_request',
    payload: {repository, pull_request: {number: 12, head: {repo: repository}, base: {ref: 'main', sha, repo: repository}}}};
  const artifacts = files.map((body, i) => ({...metadata(body), id: i+1, name: 'p90-audit-1-' + i, expired: false,
    workflow_run: {id: 70, repository_id: 21, head_repository_id: 21, head_sha: sha, head_branch: 'main'}}));
  let lookups = 0;
  const actions = {
    listWorkflowRuns: async () => {
      lookups++;
      return {data: {total_count: 1, workflow_runs: [run]}};
    },
    listWorkflowRunArtifacts: async () => ({data: {total_count: artifacts.length, artifacts}}),
    downloadArtifact: async ({artifact_id}) => ({data: files[artifact_id-1]}),
  };
  const env = {};
  const core = {info() {}, exportVariable(key, value) {env[key] = value;}};
  change({run, context, artifacts, actions});
  await restore({context, github: {rest: {actions}}, core}, temp);
  if (!eligible) return assert.deepEqual(env, {});
  assert.equal(lookups, 2);
  assert.equal(env.P90_BASE_SHA, sha);
  assert.equal(readdirSync(env.P90_BASE_PROOF_DIR).length, 8);
  for (let i = 0; i < 8; i++) {
    assert.equal(readFileSync(join(env.P90_BASE_PROOF_DIR, 'audit-' + i + '.json'), 'utf8'), receipt(i));
  }
}

test('complete, digest-bound main evidence', t => exercise(t, () => {}, true));
for (const [name, change] of Object.entries({
  fork: ({context}) => {context.payload.pull_request.head.repo = {id: 22};},
  headRef: ({context}) => {context.ref = 'refs/pull/12/head';},
  branch: ({run}) => {run.head_branch = 'other';},
  repository: ({run}) => {run.head_repository = {id: 23};},
  workflow: ({run}) => {run.path = '.github/workflows/other.yml';},
  event: ({run}) => {run.event = 'pull_request';},
  failure: ({run}) => {run.conclusion = 'failure';},
  base: ({run}) => {run.head_sha = 'a'.repeat(40);},
  retry: ({run}) => {run.run_attempt++;},
  missing: ({artifacts}) => {artifacts.pop();},
  duplicate: ({artifacts: a}) => {a[0].name = a[1].name;},
  expired: ({artifacts: a}) => {a[0].expired = true;},
  archiveSize: ({artifacts: a}) => {a[0].size_in_bytes = 1100001;},
  sourceRepo: ({artifacts: a}) => {a[0].workflow_run.repository_id++;},
  attemptName: ({artifacts: a}) => {a[1].name = 'p90-audit-2-1';},
  wrongCommit: ({artifacts: a}) => {a[0].workflow_run.head_sha = 'b'.repeat(40);},
  incompletePage: ({actions, artifacts}) => {actions.listWorkflowRunArtifacts = async () =>
    ({data: {total_count: 101, artifacts}});},
  stale: ({artifacts: a}) => {a[0].workflow_run.id++;},
  digest: ({artifacts: a}) => {a[0].digest = '';},
  timeout: ({actions}) => {actions.listWorkflowRuns = async () => {throw Error('offline');};},
  partial: ({actions}) => {actions.downloadArtifact = async ({artifact_id: n}) => {
    if (n === 6) throw Error('missing');
    return {data: files[n-1]};
  };},
  ambiguous: ({actions, run}) => {
    let calls = 0;
    actions.listWorkflowRuns = async () => ({data: ++calls === 1 ? {total_count: 1, workflow_runs: [run]} :
      {total_count: 2, workflow_runs: [run, {...run, id: 71}]}});
  },
  lateRetry: ({actions, run}) => {actions.listWorkflowRuns = async () =>
    ({data: {total_count: 1, workflow_runs: [{...run, run_attempt: run.run_attempt++}]}});},
  superseded: ({actions, run}) => {actions.listWorkflowRuns = async () =>
    ({data: {total_count: 1, workflow_runs: [{...run, id: run.id++}]}});},
  ...Object.fromEntries([['path', zip('../audit-0.json')], ['mislabeled', zip('audit-0.json', 0, receipt(1))],
    ['unsuccessful', zip('audit-0.json', 0, receipt(0).replace('true', 'false'))], ['oversized', zip('audit-0.json', 1048577)]]
    .map(([name, data]) => [name, ({actions, artifacts}) => {
      Object.assign(artifacts[0], metadata(data));
      actions.downloadArtifact = async ({artifact_id: n}) => ({data: n === 1 ? data : files[n-1]});
    }])),
})) test('full audit on ' + name, t => exercise(t, change));
