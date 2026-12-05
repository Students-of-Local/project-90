# Factory daemon as a systemd user unit

`p90-factory.service` runs `p90 factory daemon` under the operator's own user. It is a template:
nothing in this repo installs or starts it.

## Install

1. Write the wrapper `~/.local/bin/p90-factory-start` and make it executable (`chmod 700`).
2. `mkdir -p ~/.cache/p90-tmp ~/.config/systemd/user`
3. `cp deploy/systemd/p90-factory.service ~/.config/systemd/user/`
4. `systemctl --user daemon-reload && systemctl --user enable --now p90-factory.service`
5. `loginctl enable-linger "$USER"` so the unit runs while nobody is logged in.
6. The first boot starts paused (reason `installed`). Check `p90 factory status`, then run `p90 factory unpause`.

Logs go to the journal: `journalctl --user -u p90-factory -f`.

## The wrapper's job

The wrapper gets the provider keys, the admin bearer and any alert URL into the daemon's environment
through the operator's secret manager, reading references from an env file that holds no secret values,
then hands over with `exec`:

```sh
#!/bin/sh
cd /path/to/project-90 || exit 1
export PYTHONPATH=src
exec <secret-manager> run --env-file "$HOME/.config/p90/factory.env" -- \
  python3 -m p90 factory daemon --start-paused --runner module:function --grader module:function
```

Keys live only in the process environment. They are never written to disk, to the unit, or to logs.

The same env file sets `P90_DECISION_BASE_URL` to the decision server's root on hosts that run one. With it set,
dev_eval tries the decision model on each family with an enum or boolean output field and keeps it only where it
lowers dev failures, and the held-out grader probes the server before grading a skill that names one. Unset, the
factory never tries one. This repo names no URL.

## Operating it

- `p90 factory pause --reason TEXT` and `p90 factory unpause` flip `<state dir>/factory/PAUSED`.
- Below `P90_FACTORY_MIN_FREE_GB` (default 20) free disk, the daemon pauses itself and posts one alert to
  `P90_ALERT_WEBHOOK_URL` when set. It never unpauses itself.
- Below `P90_FACTORY_MIN_MEM_GB` (default 3) available memory, it skips the pass and retries in 60 s.
- `systemctl --user stop p90-factory` sends SIGTERM: the daemon stops the credits post, flushes the webhook
  and exits 0.
- A stop or restart while an author stage (spec, generator, dev_eval) is running abandons that stage, which is
  redone on the next start, and gives the try back, so restarts never spend the 3-try cap or fail a family.
- A stop that arrives once a held-out stage (heldout, certified, pr) holds the held-out lock is deferred: the
  daemon logs `stop deferred until the <stage> stage of <family> finishes`, lets the stage run through its
  commit, then exits without starting another. A stop while a worker only waits for that lock stops at once
  and keeps the try (no blind attempt was logged). The unit uses `KillMode=mixed`, so SIGTERM reaches only the
  daemon and not the grading checks, and `TimeoutStopSec=3600`, so systemd does not SIGKILL a held-out stage.
  Any other unit that runs the daemon (an extra worker such as `p90-factory-worker@.service`) needs the same
  two settings, for example in `~/.config/systemd/user/<unit>.d/stop.conf`, then `systemctl --user
  daemon-reload`; check with `systemctl --user show <unit> -p KillMode -p TimeoutStopUSec` (`mixed`, `1h`)
  before any restart. Without them systemd sends SIGTERM to the grading checks, which then fail.
  A stop or kill after a stage committed costs nothing: the next pass only pushes it. Any other kill
  (SIGKILL, power loss) always counts.
- Pause, stop and the disk floor are checked before every family and every stage, so a running stage
  finishes (or is abandoned on stop) and no new one starts.
- A family moves through the stages claimed, spec, generator, dev_eval, heldout, certified and pr.
  `<state dir>/factory/heldout-only.txt`, beside PAUSED, holds the held-out stage for every family it does
  not list (one id per line; blank lines and `#` comments ignored). A held family runs spec, generator and
  dev_eval, then waits at dev_eval with status queued and reason `heldout hold: heldout-only.txt`, posted
  once. The hold spends none of its 3 tries and never fails it. Every family, listed or not, is also held
  until each stage commit since its latest claim carries a `P90-Factory` commit at or after `HELDOUT_FLOOR`
  (reason `heldout hold: built before factory floor <sha>; rewind`); `p90 factory rewind` clears that one.
  With no file only the floor holds a family; an empty, comment-only or unreadable file holds every family. Set it with `p90 factory heldout-only --set a,b`,
  remove it with `--clear`, and show it with no flag; `p90 factory status` prints `held-out only: a, b`
  while it exists, and the floor line without it. Every command on this state directory reads it on every pass, so once the file is
  cleared or names the family, the next pass grades it with no `p90 factory retry`.
