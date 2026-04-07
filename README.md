# Prospect Finder — AI-Powered Lead Prospecting CLI

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](#installation)
[![CLI](https://img.shields.io/badge/interface-CLI-black.svg)](#usage)
[![Hunter.io](https://img.shields.io/badge/powered%20by-Hunter.io-orange.svg)](https://hunter.io/)

Professional lead prospecting from your terminal. `prospect-finder` helps you turn a company or domain into structured prospect data by querying the Hunter.io Domain Search API and returning clean JSON you can pipe into other workflows.

Built by **Rico Solano** ([@ImRicoAi](https://x.com/ImRicoAi)) for operators who want fast, scriptable prospecting. Learn more at [swiftrep.io](https://swiftrep.io).

## Why This Exists

- Fast domain-based email discovery from the command line
- JSON-first output for automation pipelines
- Minimal setup with no external Python dependencies
- Sensible error handling, request timeouts, and file export support

## Features

- Accepts `--domain` or `--company`
- Supports prospecting modes with `--type`: `local-biz`, `coach`, `saas`
- Loads your Hunter API key from `HUNTER_API_KEY` or `~/.config/hunter/api_key.env`
- Writes prettified JSON to stdout or to `--output`
- Uses the Python standard library only

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/prospect-finder.git
cd prospect-finder
```

### 2. Confirm Python version

```bash
python3 --version
```

`prospect-finder` targets Python 3.9+.

### 3. Configure your Hunter API key

Option A: environment variable

```bash
export HUNTER_API_KEY="your_hunter_api_key"
```

Option B: config file

```bash
mkdir -p ~/.config/hunter
printf 'HUNTER_API_KEY="your_hunter_api_key"\n' > ~/.config/hunter/api_key.env
```

## Usage

### Find prospects by domain

```bash
python3 prospect_finder.py --domain acme.com --type saas
```

### Find prospects by company name

```bash
python3 prospect_finder.py --company "Acme Labs" --type saas
```

When `--company` is used, the CLI attempts to infer a likely domain before querying Hunter.

### Save output to a file

```bash
python3 prospect_finder.py --domain acme.com --type saas --output prospects.json
```

### Example JSON output

```json
{
  "query": {
    "company": "Acme Labs",
    "domain": null,
    "resolved_domain": "acmelabs.com",
    "type": "saas"
  },
  "meta": {
    "source": "Hunter.io Domain Search API",
    "emails_returned": 3
  },
  "emails": [
    {
      "value": "jane@acmelabs.com",
      "type": "personal",
      "confidence": 92,
      "first_name": "Jane",
      "last_name": "Doe",
      "position": "Founder",
      "department": "executive"
    }
  ]
}
```

## CLI Help

```bash
python3 prospect_finder.py --help
```

## Screenshots

Add screenshots here before publishing to GitHub:

- `docs/screenshots/help.png`
- `docs/screenshots/domain-search.png`
- `docs/screenshots/output-json.png`

## Notes

- Hunter results depend on the quality and availability of public email data for the target domain.
- `--company` mode uses domain inference heuristics. For maximum reliability, pass `--domain` directly.
- This project is designed for legitimate sales, recruiting, and research workflows. Use it responsibly and in compliance with applicable laws and platform terms.

## License

MIT. See [LICENSE](LICENSE).
