# Memory System

Version: 1.0
Status: CURRENT

The memory system has three parts: a small index, topic files, and a live status file.

## The index

The index is a map, not a storehouse. It holds durable rules and pointers to topic files. Keep it under a size cap. When it nears the cap, move detail into a topic file and leave a pointer behind.

## Topic files

A topic file holds the facts for one subject. Put one fact in one entry. When a newer source replaces a fact, mark the old entry as replaced and name the newer fact. Do not silently overwrite history.

## The live status file

The live status file holds only current work and open loops. Every item carries an expiry in this form: `exp:<date>`. An expired item is stale until it is reviewed against its owning source.

A status file is a cache, not a source. Before stating a current fact, read the owning record. When a work step changes state, update the source and the status view in the same pass, then verify both by reading them back.

## Core habits

- Read before stating. If the source cannot be reached, say the fact is not verified.
- A claim of done needs a receipt and a readback.
- Keep private facts in the local layer. Only generic lessons move to a shared layer.
