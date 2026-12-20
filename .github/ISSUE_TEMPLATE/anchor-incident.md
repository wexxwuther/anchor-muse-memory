---
name: Anchor incident
about: A structured failure report from an Anchor install, built by checks/anchor_incident.py. Counts, refs, hashes and verdicts only.
title: "[incident] {{stage}} on {{version}}"
---
<!-- Built by checks/anchor_incident.py from this template, field for field. It holds counts, refs, hashes, verdict lines and environment facts only: never memory content, personal names, file paths that identify a user, or file contents. Issues on this repository are public. -->

### Anchor version
{{version}}

### Build
{{build}}

### Stage
{{stage}}

### Failing output (verbatim, refs hashed)
```text
{{output}}
```

### Verdict lines
```text
{{verdicts}}
```

### Artifacts (counts, refs, hashes)
```text
{{artifacts}}
```

### Environment
OS: {{os}}
Python: {{python}}

### Failure time (UTC)
{{utc}}
