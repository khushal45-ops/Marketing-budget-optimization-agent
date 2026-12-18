# v1.0.0 release checklist

**Publication status — NO-GO.** Local preparation does not establish permission to publish. This checklist does not create a license or authorize a push.

## Engineering evidence

- [x] Document the Windows and Ubuntu setup, offline defaults, synthetic input, expected output and limitations.
- [x] Run the regression suite, independent decision benchmark and offline language comparison.
- [x] Configure a read-only GitHub Actions matrix for Python 3.12 without provider credentials or live calls.
- [x] Check pinned dependencies and published advisory metadata. Keep downloaded packages out of the candidate.
- [ ] Confirm hosted Windows and Ubuntu jobs pass on the reviewed commit. A local Windows run cannot verify hosted CI.
- [ ] Have a second person reproduce the walkthrough from a clean checkout using only the README.

## Rights and privacy

- [x] Replace the three inherited numerical and test files. Remove unverified award claims.
- [ ] Review the replacement implementation and all other source, documentation and fixtures for public release. Confirm competition, ownership, collaborator and employer obligations. Private storage authorization alone is insufficient.
- [ ] Use a separate empty repository and verify its entire object store. Never make the historical repository public or merge its history.
- [ ] Obtain an explicit licensing decision from the rights holder. Verify dependency notices before any redistribution.
- [x] Confirm prior credential rotation or revocation privately. Do not attach keys, screenshots, logs or account identifiers.

## Final candidate

1. Review the explicit file manifest. Include only the four Python directories, documentation, README, attribution, release checklist, workflow, dependency pins, ignore rules and empty environment template. Exclude private notes, databases, assets, transcripts, reports, local configuration and submission files.
2. Review staged changes, hidden files, all reachable Git objects and the built source archive. Scan for credentials, binary content, personal paths and restricted material. Check ignored-file behavior and reject symlinks or unexpected paths.
3. Repeat a clean install, `python -m pip check`, tests, lint, static typing and benchmarks on the exact candidate. Recheck dependency advisories. Resolve high or critical findings. Verify that the two Kite decisions match the [walkthrough](docs/walkthrough.md).
4. Record the exact candidate commit and archive hash privately. Obtain explicit owner approval for that revision before any external upload. Keep the original competition repository private.
5. Only after approval, verify the public file list and downloadable source archive, check the hosted workflow results, and tag v1.0.0 when the remaining gates pass.
