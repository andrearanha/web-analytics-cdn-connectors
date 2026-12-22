# Monitoring: spikes, bots and overload

Investigation order when a site goes down or GA4 shows a strange spike:
**Bunny logs → origin errors → statistics → GA4 realtime → GSC**.
GA4 comes last because bots without JavaScript never appear in it; if GA4
shows 200+ visits while the site times out, real edge traffic is probably far
larger than GA4 suggests.

## Bunny queries (replace `<ID>` with the pull zone)

Recent window, errors first:

```bash
bunny.py logs <ID> --status 5xx --limit 200
bunny.py origin-errors <ID>
```

Who is hammering (suspect country, cache MISS = hitting the origin):

```bash
bunny.py logs <ID> --country CN --cache-status MISS --limit 500
bunny.py logs <ID> --search "bot" --limit 500
bunny.py logs <ID> --url-contains "/wp-login.php" --limit 200
```

Volume and cache over a period:

```bash
bunny.py statistics --pull-zone <ID> --date-from 2026-01-01T00:00:00Z --date-to 2026-01-02T00:00:00Z
```

Bot/overload signals: concentration in 1–2 countries outside your audience,
repeated or empty user agent, many distinct URLs with no referer, high
`MISS`/`BYPASS` share, 5xx rising together, origin errors `http_timeout`.

## GA4

Realtime by country (example in `examples/ga4-realtime-country.json`):

```bash
ga4.py realtime --property <ID> --request-file examples/ga4-realtime-country.json
```

Sessions by country/source report (example in
`examples/ga4-report-country-source.json`).

## Search Console

Performance by page/query (example in
`examples/gsc-search-analytics-page.json`); sitemaps and inspection serve the
SEO side, not incidents.

## Cheap alerting sketch

- Deterministic script every 15–60 min, no LLM: pull-zone statistics plus
  5xx/origin-error counts for the last hour.
- State in a local JSON file; alert only on state change or threshold
  crossing (e.g. 5xx > N/hour, origin timeouts > 0, requests > X× median).
- The LLM only summarizes an incident already detected, from log samples
  aggregated by country/UA/status/cache — never the whole raw log in a prompt.
- Silence when nothing changes. Periodic reports only if you ask for them.

Good thresholds come from a baseline: collect for a week before alerting.
