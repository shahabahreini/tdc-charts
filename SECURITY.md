# Security Policy

## Supported versions

Security fixes are applied to the latest release on `main`.

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Report them privately through GitHub's [private vulnerability reporting](https://github.com/shahabahreini/tdc-charts/security/advisories/new). You should get an acknowledgement within a few days.

## Scope notes

- `tdc-live` binds to `127.0.0.1` by default. Binding it to a public interface with `--host 0.0.0.0` exposes an unauthenticated server. Only do that on trusted networks.
- API keys (for example `ALPHA_VANTAGE_API_KEY`) are read from the environment or a local `.env` file. Never commit `.env`.
