"""dev_eval runs 5 continuous fix rounds and exits via DeterministicGate; Queue.resume prioritizes advanced and fresh rows."""
from __future__ import annotations

import unittest

from p90.factory.author import FIX_ROUNDS
from p90.factory.queue import DeterministicGate, QueueError
import tests.test_factory_dev_passes_twice as _dpt
from tests.test_factory_autocorrect import failing
from tests.test_factory_queue import QueueHarness


class DevEvalFixRounds(_dpt.DevPassesTwice):
    def test_dev_eval_runs_five_fix_rounds_and_raises_deterministic_gate(self) -> None:
        self.assertEqual(FIX_ROUNDS, 5)
        with self.assertRaisesRegex(
            DeterministicGate,
            r"^dev 2 failures \(1 dev, 1 validation\) after 5 fix rounds$",
        ):
            self.run_dev([_dpt.TWO] * 6, [_dpt.fix(n) for n in range(1, 6)])
        self.assertEqual(len(self.router.calls), 5)

    def test_dev_eval_can_converge_on_round_five(self) -> None:
        self.run_dev([_dpt.TWO] * 5 + [_dpt.CLEAN, _dpt.CLEAN], [_dpt.fix(n) for n in range(1, 6)])
        self.assertEqual(len(self.router.calls), 5)


class QueueResumeOrder(QueueHarness):
    def test_resume_prioritizes_advanced_stages_then_fewer_attempts_then_fresh_over_parked(self) -> None:
        for fid in ("a-rewound", "b-retry", "c-fresh", "d-spec", "e-gen"):
            self.queue.add(fid)
        self.queue._update("a-rewound", stage="claimed", status="queued", attempts=0,
                           parked_reason="dev_eval failed: rewound automatically (1 of 1)")
        self.queue._update("b-retry", stage="claimed", status="queued", attempts=1,
                           parked_reason="spec gate failed")
        self.queue._update("c-fresh", stage="claimed", status="queued", attempts=0, parked_reason="")
        self.queue._update("d-spec", stage="spec", status="queued", attempts=0, parked_reason="")
        self.queue._update("e-gen", stage="generator", status="queued", attempts=0, parked_reason="")

        self.assertEqual([r["id"] for r in self.queue.rows()],
                         ["a-rewound", "b-retry", "c-fresh", "d-spec", "e-gen"])

        seen: list[str] = []

        def record_and_park(ctx) -> None:
            seen.append(ctx.family_id)
            raise QueueError("parked for ordering test")

        self.queue.resume(record_and_park)
        self.assertEqual(seen, ["e-gen", "d-spec", "c-fresh", "a-rewound", "b-retry"])

    def test_dev_miss_deterministic_gate_rewinds_once_without_repeating_same_generator(self) -> None:
        self.queue.add("fam-a")
        seen: list[str] = []
        miss = DeterministicGate("dev 3 failures (1 dev, 2 validation) after 5 fix rounds")
        self.queue.resume(failing("dev_eval", miss, seen))
        self.assertEqual([ctx.stage for ctx in seen], ["spec", "generator", "dev_eval"])
        row = self.queue.row("fam-a")
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("claimed", "queued", 0))


if __name__ == "__main__":
    unittest.main()
