# Receipt Gate

Version: 1.1
Status: CURRENT

A claim is not done because an agent says so. A claim is done when a receipt points to output that a checker can read back.

## What a receipt carries

Each material claim carries a short tag and one receipt line with four parts: build, exact command, output place, and hash.

Example shape:

`RECEIPT[one]: build=b0000 cmd=<exact command> out=<output file> sha256=<hash>`

The output must exist, must not be empty, and must match the hash. The build value must match the build named in the claim.

## Check the right record

Done means verified in the owning record, with identity checked. A receipt for a claim about one record (one customer, one order, one file) shows that the check read that record, not merely that some record exists. Add the part `id=<the record checked>` to such a receipt.

## Valid answers

- A checked claim names its receipt.
- A claim that was not checked says UNVERIFIED in its own sentence.
- A blocked claim names what blocks it.
- A failed check stays failed until the cause is fixed and the check passes on a fresh run.

## The script

`checks/check_receipts.py` finds every line with the word DONE in capitals and fails it unless the line says UNVERIFIED or carries a claim tag with a complete matching receipt line in the same file. With `--out-dir <dir>` it also opens each output file and checks that it exists, is not empty, and matches its hash. With `--require-id` every receipt must also carry `id=`.

Example:

```
- Rebuilt the index. DONE [r1] build=b7
RECEIPT[r1]: build=b7 cmd=python3 build_index.py out=index.txt sha256=<hash> id=index-main
```

## Gate rule

The gate may refuse work that lacks a receipt, a build mark, or check output. The checker should be separate from the worker when the stakes allow it. A worker does not grade its own proof when an independent check is available.
