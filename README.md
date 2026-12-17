# Sahi Basera

**Delhi lists 20,940 night-shelter beds. The shelter board's own nightly headcounts never showed more than 7,730 people across all 382 shelters.** Sahi Basera uses those headcounts to tell outreach volunteers which nearby shelters likely have room tonight, in Hindi and English.

Built for WeMakeDevs x AWS Winter Hacks (17 to 20 Dec 2026). Status: the whole app runs locally and is tested. The AWS stack is written and `cdk synth` passes offline, but it is NOT VERIFIED on a live account (the account was not active while this was built).

## The problem

A volunteer meets a family on the street at 11 pm. The official list says a shelter nearby has 540 beds. A Times of India ground check in January 2026 ("Harsh home truths about shelters: ... 20k beds in files", 15 Jan 2026) found 15 usable beds in that shelter (code 028, Motia Khan). The list cannot tell the volunteer where to go. The shelter board does publish a nightly headcount per shelter, and that is the best public signal of where people actually sleep.

## What it does

1. Reads the Delhi shelter board (DUSIB) nightly occupancy report: capacity and day and night headcount per shelter for about 17 days.
2. Works out, with plain code and no AI, for each shelter:
   - **Seen at most**: the highest night headcount in the window. Proof the place has held that many people. Not a bed count.
   - **Likely room**: seen at most minus the last reported night count, never below zero. Always shown as "likely room, last reported DATE, call first". Never shown as free beds.
   - **Stale**: the last report is more than 2 days old, or the shelter never reports.
   - **Confidence** (high, medium, low): from how fresh and how steady the reports are. Rule and tests: `sahibasera/estimator.py`, `tests/test_estimator.py`.
3. Shows the 3 nearest shelters with likely room for a group of a given size, with "show more" for the next 2. Each card shows the NS code, building type and agency next to the name, because many DUSIB names are addresses.
4. Pulls IMD district nowcast warnings (cold wave, fog) for Delhi.
5. An ask box answers "where can I take 4 people near Kashmere Gate?" in Hindi or English. The model only picks tools and phrases the answer. Every number comes from a tool result. Without a model, a deterministic fallback answers, including Hindi place names in Devanagari (42 well-known Delhi places in `data/delhi_places.json`, coordinates from OpenStreetMap).
6. **DEMO switch** (clearly labelled): replays the real cold night of 13 Jan 2026 with that night's real shelter counts, so the alert flow can be shown without faking a live IMD alert. IMD's January 2026 monthly report lists cold wave conditions in Delhi on 11 to 15 Jan. The switch is a replay, never a live alert.

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    D[DUSIB occupancy report]
    L[DUSIB shelter list]
    I[IMD nowcast RSS]
  end
  EB[EventBridge Scheduler<br/>21:00 IST and every 30 min] --> ING[Lambda ingest + imd]
  D --> ING
  L --> ING
  I --> ING
  ING --> S3[(S3 raw snapshots)]
  ING --> DDB[(DynamoDB on demand)]
  U[Volunteer on phone] --> CF[CloudFront]
  CF --> SITE[S3 static site]
  CF -->|/api/*| APIGW[API Gateway HTTP API]
  APIGW --> API[Lambda api<br/>summary, nearest, alerts]
  APIGW -->|POST /api/ask| AG[Lambda agent<br/>Strands Agents SDK]
  API --> DDB
  AG -->|tools| DDB
  AG --> BR[Amazon Bedrock<br/>Nova]
  AG --> PO[Amazon Polly<br/>Kajal hi-IN en-IN]
  PO --> S3
```

The agent has three tools: `nearest_shelters`, `shelter_history`, `active_alerts`. If Bedrock fails, `ask()` runs the same tools with fixed templates and returns `"mode": "fallback"`. The storage adapter has a local JSON backend and a DynamoDB and S3 backend, so everything runs on a laptop.

## The headline number

From the saved snapshot of 18 Dec 2026 (`data/snapshots/`), 382 shelters:

| | Count |
|---|---|
| Listed capacity | 20,940 |
| Sum of each shelter's peak night headcount in 1 to 16 Dec | 7,730 |
| Sum of each shelter's last reported night count | 7,134 |
| Shelters with a stale or missing report | 110 |

So listed capacity is about 2.7 times what the board's own counts ever showed. Peak is not a bed count: a shelter can hold more people than it held in these 17 days. It is the most the data can prove. The web page shows this as its first line, with the numbers read from `/api/summary`.

## Checked against the Times of India ground check

The article counted real beds in several shelters on 13 Jan 2026. What it says is written down in `data/toi_groundcheck.json` before the estimator was run. `scripts/toi_check.py` replays the DUSIB report for 1 to 13 Jan 2026 and compares. The table below is generated from `results/toi_check.json` by `scripts/readme_table.py`, and a test fails if it drifts.

<!-- TOI TABLE START -->
| Shelter (article name) | NS code | Listed | Reporter counted | Peak seen | Peak closer than listed | Within 25 percent |
|---|---|---|---|---|---|---|
| Motia Khan Commercial | 028 | 540 | 15 | 9 | yes | no |
| Chabi Ganj Ward1 Hall | 629 | 100 | 38 | 44 | yes | yes |
| Chabi Ganj Community Centre | 023 | 280 | 18 | 12 | yes | no |
| Yamuna Bazar | 098/116/215 | 50 | 19 | not scored | not scored | not scored |
| Mori Gate Gole Chakkar | 136 | 50 | 18 | 22 | yes | yes |
| Majnu Ka Tilla Hall | 059 | 100 | 20 | 33 | yes | no |
| Majnu Ka Tilla First Floor | 756 | 50 | 19 | 22 | yes | yes |
| Majnu Ka Tilla Other 50 | 081 | 50 | 15 | 9 | yes | no |
| Nizamuddin Basti | 010 | 300 | 91 | 98 | yes | yes |
<!-- TOI TABLE END -->

Of 9 shelter entries in the article, 8 could be matched to one DUSIB code. Yamuna Bazar matched three shelters, so it is not scored.

- In 8 of 8, the peak headcount was closer to the reporter's bed count than the listed capacity was.
- In 4 of 8, the peak was within 25 percent of the reporter's bed count.
- The 4 misses, shown honestly:
  - Motia Khan (028): peak 9, reporter counted 15 beds, listed 540. Headcount undercounts beds here.
  - Chabi Ganj Community Centre (023): peak 12, 18 beds, listed 280. Same direction.
  - Majnu ka Tilla community hall (059): peak 33, 20 beds, listed 100. Headcount is above the reporter's beds.
  - Majnu ka Tilla other 50-bed shelter (081): peak 9, 15 beds. Weak match.
- Citywide, the sum of peaks for 1 to 13 Jan 2026 is 8,349. An activist quoted in the article says Delhi can sleep only 6,500 to 7,000 people. Our number is outside that range, higher by about 1,350 to 1,850.

Caveats: the article is from an earlier winter than the December data the app serves. The capacity figures in the DUSIB report we fetched sum to 20,940, not the 19,724 in the article, so the list has changed. The mapping of article names to DUSIB codes is mine; each one is written in the JSON file.

## Run it locally (3 commands)

```
uv venv --python 3.13 .venv && uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m pytest
.venv/Scripts/python.exe -m sahibasera.local_server 8000     # open localhost:8000
```

On macOS or Linux use `.venv/bin/python`. The local server serves the API and the `web/` folder on 127.0.0.1 only. With no AWS access, `/api/ask` uses the deterministic fallback and says `"mode": "fallback"`.

## Deploy (3 commands, needs a working AWS account)

```
bash scripts/build_layer.sh                     # strands-agents Lambda layer, no Docker needed
cd infra && npx aws-cdk@2 deploy                # your CLI profile, region ap-south-1
aws lambda invoke --function-name <IngestFunctionName output> out.json   # first data load
```

The model id is one constant, `BEDROCK_MODEL_ID` in `infra/sahibasera_stack.py` and `sahibasera/agent.py`. Confirm it works in your region before relying on it. `cdk synth` runs without credentials (`results/cdk_synth.log`).

## Criteria and proof

| Criterion | What to look at |
|---|---|
| Idea and impact | The 20,940 vs 7,730 gap above, checked against an outside ground check in `results/toi_check.json`, including the misses |
| Built on AWS | `infra/sahibasera_stack.py`: Lambda, API Gateway, DynamoDB, S3, CloudFront, EventBridge Scheduler, Bedrock via Strands, Polly. Synth proof in `results/cdk_synth.log`. Live deploy NOT VERIFIED |
| Design and usability | Mobile first page in Hindi and English, large buttons, labelled inputs, "call first" on every result, 3 nearest cards, DEMO switch. Code in `web/` |
| Execution | `pytest` covers parser, estimator, geography, API, ask fallback (5 Hindi and 5 English questions), CDK stack, and that every README number matches the code. Runs offline |
| Demo video | Not in this repo. The DEMO switch exists so the cold wave flow can be shown without a live alert |

## API

- `GET /api/summary`
- `GET /api/shelters`
- `GET /api/nearest?lat=..&lon=..&people=N[&date=YYYY-MM-DD]`
- `GET /api/alerts`
- `POST /api/ask` with `{question, lang: "hi"|"en", lat?, lon?}`
- Add `demo=cold` to any call (or `"demo": "cold"` in the ask body) for the labelled cold wave replay.

Example responses are in `web/sample_api/`, generated from the real parsed data by `scripts/make_sample_api.py`.

## Limits

- A headcount is not a live bed count. Always call first.
- Delhi only. Shelter type is the building type (RCC, tent, and so on), not who the shelter admits. Some shelters are for women, families or drug rehabilitation. The data does not say which, beyond the name.
- Locations are approximate. DUSIB publishes no coordinates. Each shelter was looked up on OpenStreetMap Nominatim by name and locality, so many points are neighbourhood level. 213 of 382 shelters could be placed (157 of the 286 that ever report), and some of those points may still be wrong. Shelters without a position are listed but never ranked as "nearest". Only 75 of the 382 shelters could be matched to an address and phone in the DUSIB shelter list, because the two DUSIB pages use different spellings and no shared code.
- The no-model fallback understands 42 Delhi place names in Latin and Devanagari script, plus shelter-name words. Other places need a map tap or the phone's location. The Bedrock agent is not limited this way, but is NOT VERIFIED.
- The DEMO replay uses the January 2026 headcount report with the December 2026 shelter list for addresses and phones.
- The IMD feed at the time of the snapshot had no Delhi warnings, so the saved live alerts are empty.
- The DEMO switch needs the API; the static sample mode does not support it.
- Phone numbers are the shelter staff numbers DUSIB publishes. No data about homeless people is stored.
- Code quality scan: SonarQube Cloud is configured in `.sonarcloud.properties` (our code only, raw snapshots excluded). Gate result after the latest push is NOT VERIFIED.

## Layout

- `sahibasera/` parser, estimator, dataset join, geocoder, storage adapter, API router, agent, Polly hook, Lambda handlers, local server
- `infra/` CDK app
- `data/snapshots/` dated raw copies of every source, used as test fixtures
- `data/geocode_cache.json` every shelter geocoding result; `data/delhi_places.json` the Hindi place dictionary
- `results/` generated check outputs
- `scripts/` geocoder, place dictionary builder, TOI check, README table, sample API writer
- `tests/` pytest suite
- `web/` the front end (Leaflet map loaded with a subresource integrity hash)

## Data sources and credit

- Delhi Urban Shelter Improvement Board occupancy report and shelter list, public pages at delhishelterboard.in.
- India Meteorological Department district nowcast RSS, and its Delhi monthly weather report for January 2026 (cold wave dates for the DEMO replay).
- Times of India, "Harsh home truths about shelters", 15 Jan 2026, used only as an outside check.
- Map and place lookups: data from OpenStreetMap contributors (ODbL), via Nominatim at one request per second.

## Built during the hackathon

- Event: WeMakeDevs x AWS Winter Hacks, 17 Dec 2026 08:00 IST to 20 Dec 2026 midnight IST.
- First commit: 18 Dec 2026. No code from before the event.
- License: MIT.
