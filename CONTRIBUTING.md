# Contributing to TimeDensityCandle (TDC)

Thanks for your interest. Bug reports, feature ideas, docs fixes and pull requests are all welcome.

## Setup

```bash
git clone https://github.com/shahabahreini/tdc-charts.git
cd tdc-charts
uv sync --dev
```

## Before you open a pull request

```bash
uv run ruff check .          # lint (CI enforces this)
uv run pytest                # tests (CI runs Python 3.10–3.13)
uv run --group docs mkdocs build --strict   # if you touched docs/
```

- Keep pull requests focused, and describe *why* the change is needed.
- Add or update tests for behavior changes.
- Features must stay **causal**: nothing computed for bar *i* may use data from bar *i+1* or later.
- New outputs that depend on data quality should carry a confidence or warning field, following [docs/accuracy_and_confidence.md](docs/accuracy_and_confidence.md).
- Claims about predictive value belong in `research/`, with a pre-registered procedure. See [research/README.md](research/README.md).

## Reporting bugs

Open an [issue](https://github.com/shahabahreini/tdc-charts/issues/new/choose) and include the command you ran, the ticker, the TDC version, your Python version and OS, and the full error output.

## Development policy

See [docs/development_policy.md](docs/development_policy.md) for coding conventions and [docs/developer_guide.md](docs/developer_guide.md) for architecture.

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE.md), and you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
