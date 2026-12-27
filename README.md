# Policy Document Crawler

A configurable Python crawler for public government policy documents.

This repository turns paginated public policy listings into structured,
auditable records containing document metadata, body text and public attachment
links. The included configuration targets the Fengcheng City government
portal and can be adapted to other sites with similar HTML structures.

## Highlights

- Config-driven county, pagination and attachment settings
- Session reuse with TLS verification and HTTP retry/backoff
- Non-public document filtering
- Multi-level body extraction fallbacks
- Public attachment download with filename and size safeguards
- CSV, Excel and JSON failure-page exports
- Offline parser tests using synthetic HTML fixtures
- No credentials, session cookies or scraped data committed to Git

## Architecture

```mermaid
flowchart LR
    A[County configuration] --> B[HTTP client]
    B --> C[List-page parser]
    C --> D[Public metadata records]
    D --> E[Detail-page parser]
    E --> F[Body text]
    E --> G[Attachment candidates]
    G --> H[Download and sanitisation]
    F --> I[Structured export]
    H --> I
    I --> J[CSV / XLSX]
    B --> K[Failed-page log]
```

### Modules

| Module | Responsibility |
| --- | --- |
| `config.py` | Load and validate JSON crawl settings |
| `client.py` | Retry-enabled HTTPS client, domain checks and rate limiting |
| `parsers.py` | List-page metadata, body text and attachment extraction |
| `attachments.py` | Safe public-file download with size and extension checks |
| `pipeline.py` | End-to-end crawl, export and failure reporting |
| `cli.py` | Command-line entry point |

## Quick start

Python 3.10 or newer is required.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

Run a small smoke crawl:

```sh
policy-crawler \
  --config configs/fengcheng.json \
  --max-pages 1 \
  --output output
```

Or run it as a module:

```sh
PYTHONPATH=src python -m policy_crawler \
  --config configs/fengcheng.json \
  --max-pages 1
```

Generated files are written to:

```text
output/fengcheng/
├── attachments/          # Downloaded public attachments
├── fengcheng_*.csv       # UTF-8 CSV export
├── fengcheng_*.xlsx      # Excel export
└── failed_pages.json     # Present only when a list page fails
```

`output/` is ignored by Git. Do not commit full scraped datasets, downloaded
attachments or crawl logs.

## Configuration

Each site has a JSON file in `configs/`. Important fields include:

```json
{
  "key": "fengcheng",
  "county": "凤城市",
  "county_code": "210682",
  "base_url": "https://www.lnfc.gov.cn",
  "list_url": "https://www.lnfc.gov.cn/articleweb/searchMessageOpenList.ct",
  "site_code": "FCSZF",
  "page_size": 20,
  "max_pages": 42,
  "allowed_domains": ["www.lnfc.gov.cn", "lnfc.gov.cn"],
  "attachment_extensions": [".pdf", ".docx", ".xlsx", ".png"]
}
```

### Optional session cookie

The crawler should normally access public pages without credentials. If a
public site requires a session, set it through an environment variable rather
than editing source code:

```sh
export POLICY_CRAWLER_COOKIE="name=value; another=value"
```

`.env.example` contains an empty template. Real values must never be committed.

## Output schema

| Field | Description |
| --- | --- |
| `province`, `province_id` | Province name and administrative code |
| `city`, `city_id` | City name and administrative code |
| `county`, `county_id` | County name and administrative code |
| `title` | Document title |
| `document_no` | Official document number when available |
| `document_type` | Configured document category |
| `date` | Publication or writing date |
| `url` | Public detail-page URL |
| `content` | Extracted body text |
| `attachments` | Comma-separated downloaded attachment filenames |

A small synthetic example is available in
[`examples/sample_records.csv`](examples/sample_records.csv).

## Testing

Parser tests run entirely offline against synthetic HTML fixtures:

```sh
pytest -q
```

## Responsible use

- Crawl only publicly accessible pages and respect the site's terms and
  `robots.txt`.
- Do not bypass login, payment, access-control or non-public document rules.
- Keep request rates conservative. Default delays are configurable.
- Do not commit cookies, session identifiers, personal data or full downloaded
  datasets.
- Validate the legal and licensing position before redistributing documents or
  attachments beyond the original public source.

## Limitations and next steps

This repository is a clean reference implementation rather than a universal
crawler. Websites with different DOM structures require a new parser or a
site-specific adapter.

Potential extensions:

- Persistent checkpointing and resumable page-level runs
- SQLite/PostgreSQL storage and incremental updates
- Chinese document-number normalisation
- Playwright fallback for JavaScript-rendered lists
- Data-quality checks and deduplication across runs
- Docker-based packaging and scheduled execution
