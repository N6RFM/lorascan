# Releasing

The version number lives in one place, `version.py` (`__version__`). `scan.py --version` prints it, the web page shows
it next to the title, the report header carries it and `/api` status includes it.

To cut a release:

1. Move the "Unreleased" items in `CHANGELOG.md` under a new heading `## X.Y.Z (date)`.
2. Set `__version__ = "X.Y.Z"` in `version.py`. (`python3 test/test_version.py` fails if the two disagree.)
3. Commit, push, then tag and publish:

   ```bash
   git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z
   gh release create vX.Y.Z --title "vX.Y.Z" --notes-file notes.md
   ```

Numbering: patch (0.1.x) for fixes, docs and small UI changes; minor (0.x.0) for new options or behaviour;
1.0.0 once the decoder paths have been verified on hardware for every supported radio.

## Authors

Every source file (`.py`, `.sh`, `.html`) starts with the same two lines, and `test/test_version.py` checks it:

```
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
```

Who the authors are is in [AUTHORS.md](../AUTHORS.md); third-party code is credited in
[THIRD_PARTY.md](../THIRD_PARTY.md).
