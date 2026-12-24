# Contributing

Thanks for considering a contribution to `jpeg-atlas`.

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -t . -v
```

## Ground rules

1. **Pure Python + NumPy** in the library. Pillow is allowed in tests and
   benchmarks as an independent oracle, never in the codec path.
2. **Every claim needs a test.** New behaviour lands with unit tests that fail
   before and pass after. Reference values should come from the specification
   (ITU-T T.81) or an independent implementation, not from this code base.
3. **Keep modules orthogonal.** `core` knows nothing about `transforms`,
   `forensics`, `quality` or `jepa`; higher layers depend on `core`.
4. **Document limits.** If a feature is partial (e.g. baseline-only decoding),
   say so in the docstring and the README instead of silently approximating.

## Commit style

Conventional commits: `feat(scope): ...`, `fix(scope): ...`, `test: ...`,
`docs: ...`, `bench: ...`, `chore: ...`.

## Releasing

1. bump `__version__` and `pyproject.toml`,
2. add a `CHANGELOG.md` section,
3. merge `develop` into `main` through a `release/vX.Y.Z` branch,
4. tag `vX.Y.Z` (annotated) and push the tag.
