// P90 resume plugin for OpenCode 2.x. DRAFT: not installed by this repo.
//
// Every model request gets one short line that points at the resume card, so an agent
// that lost its P90 search to compaction still re-checks before writing by hand.
//
// Install (a human decides, see deploy/hooks/README.md):
//   1. Copy this directory somewhere stable, or keep it in the project-90 checkout.
//   2. Add its absolute path to "plugins" in ~/.config/opencode/opencode.json(c).
//
// The hook name and shape are experimental in OpenCode 2.x. If they change, keep the
// AGENTS.md rule from deploy/hooks/AGENTS-p90-section.md as the durable fallback.

import { Plugin } from "@opencode/plugin"

const RULE =
  'P90: before writing a repetitive answer, run `python3 skill/scripts/resume.py "<task>"` ' +
  "and follow the matched certified skill. Never re-derive a certified skill from memory."

export default Plugin.define({
  id: "p90.resume",
  async setup(ctx) {
    await ctx.session.hook("context", (event) => {
      event.system.push({ type: "text", text: RULE })
    })
  },
})
