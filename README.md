# env-audit

A zero-dependency Python CLI tool that audits `.env` files against `.env.example` templates.

## Features

- Detects **missing keys** defined in `.env.example` but absent from `.env`
- Flags **duplicate keys** inside `.env`
- Reports **extra/undocumented keys** not listed in `.env.example`
- Identifies **empty values** and common **placeholder strings** (e.g. `your_api_key`, `changeme`, `<token>`)
- Supports `--json` output and `--strict` mode for CI pipelines

## Usage

```bash
python env_audit.py --env .env --example .env.example
python env_audit.py --strict --json
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```
