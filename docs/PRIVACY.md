# Privacy

## Stays on your device
- Pasted or uploaded references and manuscripts are parsed and matched in the browser. They are not uploaded or logged.
- Watchlist, context annotations and claim judgements are kept in the browser's local storage. Each screen has export or delete controls; clearing site data removes everything.
- There are no accounts, analytics or cookies. Opening each of the 19 screens made no request to another server (checked in Chromium).

## Goes online, and when
| Action | Sent | To |
|---|---|---|
| Opening a DOI that is not in the collected corpus | the DOI, then queries for its citing works | OpenAlex, Crossref |
| Title search that goes beyond the corpus | the search text | OpenAlex |
| "Send DOIs to Crossref" on Reference Shield | the extracted DOIs only | Crossref |
| Adding or checking a watchlist item | the DOI | OpenAlex, Crossref |

Those providers see your IP address. Whoever hosts the site can log page addresses, which include the publication id or DOI you open.

## Optional API
`POST /api/references/check` receives reference text. It is not logged by the app, but it does leave the browser. The web app does not use this API. Keep it on your own machine, or add authentication and transport encryption before exposing it.

Browser storage is not encrypted. Do not annotate confidential material on a shared computer.
