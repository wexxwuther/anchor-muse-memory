# Gotchas and Learning Loop

Version: 1.1
Status: CURRENT

Every reusable workflow carries two records: the steps that do the work and an improvements record that holds its traps.

## The Gotchas record

The improvements record has a Gotchas part. Each entry names the trap, the harm it caused or could cause, the fix, and how the next run proves the fix held. An empty record after real use is a gap, not a pass.

Every reusable workflow names one owner. The owner answers for its Gotchas record. A regular review lists each workflow whose record is empty after real use, by name, with its owner.

## Per-pass review

After each pass, review the work against the known Gotchas before the next pass. Ask three things: what worked, what failed, and what changed in the workflow because of the failure.

## Root cause rule

A failure report is an interim state. Find the cause in the step that produced the defect, fix that step, and rerun the check. A monitor that keeps catching the same defect is evidence against the producer, not proof that the system is healthy.

## Drill rule

Before a workflow touches real work, run a break test on sample data. Draw drill cases from the workflow history first. Add each new trap to the drill set and to Gotchas in the same cycle. A checker is also a drill subject: a script that never gets tested can pass while checking nothing.

Drill every check in both directions. A clean case must pass, a broken case must fail, and a missing or unreadable input must fail loudly, never pass quietly. `checks/self_test.py` does this for every shipped check.

## A check that cannot pass teaches disregard

A check that fails on correct work trains everyone to ignore it, and then it misses the real failure too. When a check's meaning does not match the rule it enforces, fix the check before trusting either. Never let a check skip an input silently.

## Rescope a rule nobody follows

A rule that is never complied with weakens every other rule. When the record shows a rule is not being met, rescope it to what is actually enforced. Record the rescope and its evidence in the rule's home, and keep the honest remainder. Do not leave the dead rule standing.
