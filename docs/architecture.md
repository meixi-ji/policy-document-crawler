# Architecture Notes

## Design goals

1. Keep site-specific values in configuration rather than source code.
2. Make network, parsing and file-download behaviour independently testable.
3. Fail safely: one broken detail page should not discard the whole run.
4. Never embed credentials in source code or logs.
5. Keep the public repository free of downloaded documents and private data.

## Data flow

```text
configs/<site>.json
        |
        v
HttpClient ──> list page HTML ──> parse_list_page()
                                      |
                                      v
                              public metadata items
                                      |
                                      v
                              detail page HTML
                                      |
                         ┌────────────┴────────────┐
                         v                         v
                 extract_detail_content()   attachment candidates
                         |                         |
                         |                    validate domain
                         |                    validate extension
                         |                    stream + size limit
                         v                         v
                    DocumentRecord <──── downloaded filenames
                         |
                         v
                 CSV / XLSX / failure log
```

## Reliability choices

- `requests.Session` keeps connections reusable.
- `urllib3.Retry` handles transient HTTP statuses and connection errors.
- TLS certificate verification remains enabled.
- Only HTTPS URLs under configured domains are accepted.
- Attachment names are sanitised and downloads use a temporary `.part` file
  before an atomic rename.
- Attachment size is bounded before and during streaming.
- Non-public titles are filtered before any detail request is made.

## Security boundaries

The crawler intentionally has no embedded cookie. `POLICY_CRAWLER_COOKIE` is
only read from the process environment when explicitly configured. The
repository ignores `.env`, output exports, attachment folders and logs.
