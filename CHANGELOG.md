# Changelog

All notable changes to TimeDensityCandle (TDC) are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `tdc-live`: a live, auto-refreshing browser dashboard for any Yahoo Finance symbol, with TDC candles, POC drift, session TWAP/VWAP, session value area, a time-at-price profile, keyboard shortcuts, shareable URLs and `--snapshot` export.
- `tdc-live`: an **instant TWAP slope** (bps/min) that colours the session TWAP line blue / grey / orange (rising / flat / falling, chosen to stay distinct from the teal and red candles and for colour-blind readers), a slope panel under the price chart, a slope tile with a 40-minute sparkline, and a configurable flat band (`--slope-deadband`, Settings).
- `tdc-live`: redesigned dashboard with light and dark themes (follows the OS, `T` to switch, `--theme`), a summary strip with a range / value-area track, and a searchable reference drawer explaining every chart layer, metric and control (`G` or any ⓘ button).
- README and docs: theme-aware screenshots, an animated demo, a feature gallery and a pipeline diagram.
- A documentation site (MkDocs Material) with concepts, FAQ and glossary pages, `llms.txt`, `CITATION.cff`, and community health files.
- A CI test matrix for Python 3.10–3.13.
- A `py.typed` marker, plus PyPI-ready metadata (license, keywords, classifiers, project URLs).

### Fixed

- `tdc-live`: the server no longer prints a traceback when the browser cancels an in-flight request (BrokenPipeError).
- The live dashboard template (`src/tdc/live/dashboard.html`) was excluded by `.gitignore` and missing from built wheels.
- Alpha Vantage tests used fixed calendar dates that aged out of the fetch window.

## 0.1.0

### Added

- Pre-registered predictive-value study and logic/data audit under `research/`.
- Alpha Vantage as a parent-bar and intrabar data source.
- An option to hide traditional candle bodies and wicks.
- Initial release: TDC density profiles, POC with tie policies, value area, shape metrics, indecision flags, POC drift, session-gap handling, synthetic OHLC bridge, Plotly rendering, CSV/Parquet export.

### Fixed

- Removed lookahead bias from the indecision threshold, and aligned profile moments with volume weighting.

[Unreleased]: https://github.com/shahabahreini/tdc-charts/commits/main
