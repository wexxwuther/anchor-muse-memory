# Legacy Manifest

Version: 1.0
Status: TEMPLATE

Copy this file next to your provenance config when you declare the cutoff (Stage 3). It lists the files and lines written before the cutoff. Those lines are legacy: not verified and not excused. Provenance rules apply from the cutoff forward.

This file holds three kinds of line and nothing else:

- references, each a path and the sha256 of that file;
- one table row per legacy entry: a file, its lines (`all`, or ranges like `1-40, 52`), and the id of the triage decision that covers it;
- the headings and this text.

It never says what the cutoff date is: the provenance config holds that, once. It never says what a decision was: the remediation record holds that, once. `checks/check_disjoint.py` fails if either is restated here.

## References

- provenance_config: <path to provenance config> sha256:<sha256 of that file>
- findings: <findings-vNNNN.json> sha256:<sha256 of that file>

## Entries

| file | lines | decision |
|---|---|---|
