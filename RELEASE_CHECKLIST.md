# v1.0.0 release checklist

**Owner approval recorded.** Public publication of the standalone repository is authorized. Release verification is tracked separately from permission to publish.

## Engineering evidence

- [x] Document the Windows and Ubuntu setup, offline defaults, synthetic input, expected output and limitations.
- [x] Run the regression suite, independent decision benchmark and offline language comparison.
- [x] Configure a read-only GitHub Actions matrix for Python 3.12 without provider credentials or live calls.
- [x] Check pinned dependencies and published advisory metadata. Keep downloaded packages out of the candidate.
- [x] Windows and Ubuntu passed on [the implementation baseline](https://github.com/khushal45-ops/Marketing-budget-optimization-agent/actions/runs/50285779214). Verify both jobs again on the exact release commit.
- **Waived by the owner for v1.0.0 only.** Second-person reproduction from a clean checkout using only the README was not verified and is not counted as a pass.

## Rights and privacy

- [x] Replace the three inherited numerical and test files. Remove unverified award claims.
- [x] Review the source and synthetic fixtures. The owner confirms HackerRank permits publication, individual participation with no collaborators, and authorization to publish this portfolio. See [source attribution](SOURCES.md).
- [x] Verify the separate repository started empty with isolated history. Keep the original Marketing-Agent repository private.
- [x] Record the owner decision to grant no open-source license. No third-party distributions are bundled.
- [x] Confirm prior credential rotation or revocation privately. Do not attach keys, screenshots, logs or account identifiers.

## Final candidate

1. Review the explicit file manifest. Include only the four Python directories, documentation, README, attribution, release checklist, workflow, dependency pins, ignore rules and empty environment template. Exclude private notes, databases, assets, transcripts, reports, local configuration and submission files.
2. Review staged changes, hidden files, all reachable Git objects and the built source archive. Scan for credentials, binary content, personal paths and restricted material. Check ignored-file behavior and reject symlinks or unexpected paths.
3. Repeat a clean install, `python -m pip check`, tests, lint, static typing and benchmarks on the exact candidate. Recheck dependency advisories. Resolve high or critical findings. Verify that the two Kite decisions match the [walkthrough](docs/walkthrough.md).
4. Record the exact candidate commit and archive hash privately. Owner authorization covers this standalone repository only.
5. Check hosted CI, the remote file list and downloadable archive for the exact candidate. After these checks pass, make the standalone repository public, verify public access, then publish v1.0.0.
