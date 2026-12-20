# Inventory Report Template

Version: 1.0
Status: TEMPLATE

`checks/anchor_findings.py report <findings-vNNNN.json>` fills everything below the marker line: {summary} with the plain-words summary, {counts} with the counts, {list_version} with the version number. It reads nothing but the findings list, so the report and the list cannot disagree.

<!-- report starts -->
# What the check found (findings list version {list_version})

{summary}

Nothing was changed. This report only reads.

## Counts

{counts}
