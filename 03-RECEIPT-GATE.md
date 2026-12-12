# Receipt Gate

Version: 1.0
Status: CURRENT

A claim is not done because an agent says so. A claim is done when a receipt points to output that a checker can read back.

## What a receipt carries

Each material claim carries a short tag and one receipt line with four parts: build, exact command, output place, and hash.

Example shape:

`RECEIPT[one]: build=b0000 cmd=<exact command> out=<output file> sha256=<hash>`

The output must exist, must not be empty, and must match the hash. The build value must match the build named in the claim.

## Valid answers

- A checked claim names its receipt.
- A claim that was not checked says UNVERIFIED in its own sentence.
- A blocked claim names what blocks it.
- A failed check stays failed until the cause is fixed and the check passes on a fresh run.

## Gate rule

The gate may refuse work that lacks a receipt, a build mark, or check output. The checker should be separate from the worker when the stakes allow it. A worker does not grade its own proof when an independent check is available.
