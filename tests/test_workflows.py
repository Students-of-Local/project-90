"""Guard checks for GitHub Actions workflow structure (Pages two-job deploy and CI install retries)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / ".github" / "workflows" / "pages.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"


def top_level_section(text: str, name: str) -> str:
    match = re.search(rf"^{re.escape(name)}:\n((?:[ \t]+.*\n|\n)*)", text, re.M)
    return match.group(1) if match else ""


def job_blocks(text: str) -> dict[str, str]:
    jobs_text = top_level_section(text, "jobs")
    matches = list(re.finditer(r"^  ([A-Za-z0-9_-]+):\n", jobs_text, re.M))
    blocks: dict[str, str] = {}
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(jobs_text)
        blocks[m.group(1)] = jobs_text[start:end]
    return blocks


class WorkflowContracts(unittest.TestCase):
    def test_verification_runs_once_before_browser_scope(self):
        job = job_blocks(CI.read_text(encoding="utf-8"))["verify"]
        steps = re.split(r"^      - ", job, flags=re.M)[1:]
        checks = [step for step in steps if "python3 scripts/verify_ci.py" in step]
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0].strip().splitlines()[1:], [
            "        run: PYTHONPATH=src python3 scripts/verify_ci.py --out-dir /tmp/p90-site",
        ])
        self.assertTrue(checks[0].startswith("name: "))
        self.assertLess(job.index(checks[0]), job.index("id: site-scope"))
        self.assertIn('[[ "$path" == "scripts/verify_ci.py" ]]', job.split("id: site-scope")[1])

    def test_only_the_optional_browser_cache_is_hosted_only(self):
        verify = job_blocks(CI.read_text(encoding="utf-8"))["verify"]
        steps = re.split(r"^      - ", verify, flags=re.M)[1:]

        def condition(command):
            matches = [s for s in steps if re.search(command, s, re.M)]
            self.assertEqual(len(matches), 1, command)
            return matches[0].splitlines()[0]

        site = "if: steps.site-scope.outputs.run_browser == 'true'"
        hosted = site + " && runner.environment == 'github-hosted'"
        guards = [condition(s) for s in (
            r"^        uses: actions/cache@\S+$",
            r"^            if /tmp/p90-pw/node_modules/\.bin/playwright install --with-deps chromium; then$",
            r'^        run: NODE_PATH=/tmp/p90-pw/node_modules node tests/test_site_browser\.mjs --write-screenshots "\$RUNNER_TEMP/site-shots"$',
        )]
        for runner in ("github-hosted", "self-hosted"):
            for changed in (True, False):
                with self.subTest(runner=runner, changed=changed):
                    active = {site: changed, hosted: changed and runner == "github-hosted"}
                    self.assertEqual([active[guard] for guard in guards],
                                     [changed and runner == "github-hosted", changed, changed])

    def test_pages_workflow_splits_build_and_deploy_with_serialized_concurrency_and_retry(self) -> None:
        text = PAGES.read_text(encoding="utf-8")
        concurrency = top_level_section(text, "concurrency")
        self.assertRegex(concurrency, r"(?m)^  group:\s+pages\s*$", "workflow concurrency group must stay 'pages'")
        self.assertRegex(concurrency, r"(?m)^  cancel-in-progress:\s+false\s*$", "live Pages deploys must never be cancelled")

        jobs = job_blocks(text)
        self.assertEqual(list(jobs), ["build", "deploy"], "pages.yml must have separate build then deploy jobs")

        build, deploy = jobs["build"], jobs["deploy"]
        self.assertIn("actions/upload-pages-artifact@v3", build)
        self.assertNotIn("actions/deploy-pages", build, "deploy-pages must not run in the upload job")

        self.assertRegex(deploy, r"(?m)^    needs:\s+build\s*$", "deploy job must wait for build")
        self.assertRegex(deploy, r"(?m)^      name:\s+github-pages\s*$", "deploy job must hold the github-pages environment")
        self.assertNotIn("actions/upload-pages-artifact", deploy)
        self.assertIn("actions/deploy-pages@v4", deploy)
        self.assertIn("for attempt in 1 2 3 4 5 6; do", deploy)
        self.assertIn("artifacts?name=github-pages", deploy)
        self.assertNotIn("continue-on-error: true", deploy)

    def test_ci_workflow_retries_playwright_install(self) -> None:
        text = CI.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"fetch-depth:.*&&\s*0\s*\|\|", "numeric 0 is falsy in GitHub Actions expressions")
        jobs = job_blocks(text)
        scan, verify = jobs["security-and-virus-scan"], jobs["verify"]
        self.assertIn("fetch-depth: 0", scan)
        self.assertIn("git diff --no-renames --name-only -z", scan)
        self.assertIn("read -r -d ''", scan)
        self.assertIn("^skills?/", scan)
        self.assertIn("clamscan --recursive --infected --no-summary skills/ skill/", scan)
        self.assertIn("fetch-depth: 0", verify)
        self.assertIn("git diff --no-renames --name-only -z", verify)
        self.assertIn("read -r -d ''", verify)
        self.assertIn("playwright install --with-deps chromium", verify)
        self.assertIn("for attempt in 1 2 3; do", verify)


if __name__ == "__main__":
    unittest.main()
