# Memory System

Version: 1.1
Status: CURRENT

The memory system has three parts: a small index, topic files, and a live status file.

## The index

The index is a map, not a storehouse. It holds durable rules and pointers to topic files. Keep it under a size cap. When it nears the cap, move detail into a topic file and leave a pointer behind.

## Topic files

A topic file holds the facts for one subject. Put one fact in one entry. When a newer source replaces a fact, mark the old entry as replaced and name the newer fact. Do not silently overwrite history.

## One home for every rule and fact

Each rule and each fact lives in exactly one place, its home. Everywhere else it appears as a one-line pointer to that home. A copied rule drifts: one copy gets edited and the other keeps saying the old thing.

- When a rule changes, edit the home and any pointer in the same pass.
- When text is superseded, delete it or mark it on its own line with the word SUPERSEDED, in the same edit. Do not leave it standing to contradict the new text.
- A fact that other files or checks depend on can be written in the keyed form `fact:<key>=<value>`, so a check can find two live values for one key.

`checks/check_one_home.py` fails on a rule line stored twice and on a keyed fact with two live values. It compares exact lines and keyed facts only; a contradiction written in prose still needs a reader.

## Standing numbers carry provenance

A count or amount stored in memory goes stale the moment its source changes, and then gets repeated as current. Every stored count, total, dollar amount, or percent carries, on the same line, the date it was read from its source (YYYY-MM-DD), a build mark (`build=<id>`), or the word SUPERSEDED. A number with none of these is a stale number waiting to be quoted.

`checks/check_provenance.py` fails on a standing number with no provenance. With `--max-age-days N` it also fails on a dated number older than N days: re-read the owning source and restamp it, or mark it SUPERSEDED.

## The live status file

The live status file holds only current work and open loops. Every item carries an expiry in this form: `exp:<date>`. An expired item is stale until it is reviewed against its owning source.

A status file is a cache, not a source. Before stating a current fact, read the owning record. When a work step changes state, update the source and the status view in the same pass, then verify both by reading them back.

An item closes only on a recorded outcome: `- [x] <item> exp:<date> outcome=<where the result is recorded>`. A reply, an acknowledgement, or someone saying it is handled does not close an item.

A status file rots within days when nobody owns it. Name who reconciles it, and run `checks/check_now.py` on it every day. It fails on a missing expiry, an open item past its expiry date, and a closed item with no outcome pointer.

## What counts as current

- A summary is not a receipt. A path, count, or status taken from a summary, a handoff note, or a condensed conversation is re-read from the live source before it is trusted or repeated.
- The owner's word on what they just did is the current state. An older snapshot never outranks it. Re-read the live source to match it, and give the time of that check with the answer.
- "Did it run?" is answered from recorded run history, never from the last report. See `09-FAILURE-LOG.md`.
- An identifier copied from a picture, a scan, or handwriting is checked against the live system before it is written anywhere. Look-alike characters (1 and l, 0 and O) turn into wrong references.

## Durable state lives in files

Anything that must survive the end of a session lives in a file, not in conversation memory. A conversation can be condensed or cut off at any time.

For long work that runs in steps, keep a cursor file: before presenting anything else, write the ruling just made and a pointer to the next item. Present only the item the pointer names. A restart then picks up exactly where the record says, not where memory guesses.

## Load the gate first

Before a kind of task starts, load the check that governs it: what proof a done claim needs, what must be asked first. Keep a short map from each kind of task to its gate. Verification is a starting step, not a repair after the fact.

## Core habits

- Read before stating. If the source cannot be reached, say the fact is not verified.
- A claim of done needs a receipt and a readback.
- Keep private facts in the local layer. Only generic lessons move to a shared layer.
