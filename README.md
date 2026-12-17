# Sahi Basera

Delhi lists 20,940 night-shelter beds. The shelter board's own nightly headcounts show that its shelters hold far fewer people than that. Sahi Basera uses those headcounts to tell outreach volunteers which nearby shelters likely have room tonight, in Hindi and English.

Built for WeMakeDevs x AWS Winter Hacks (17 to 20 Dec 2026). Status: stage 1 core is working locally. The AWS deployment is written and synthesizes, but is NOT VERIFIED on a live account yet.

## The problem

A volunteer meets a family on the street at 11 pm. The official list says a shelter nearby has 540 beds. A Times of India ground check in January 2026 found 15 usable beds in that shelter (code 028, Motia Khan). The list cannot tell the volunteer where to go.

## What it does

1. Reads the Delhi shelter board (DUSIB) nightly occupancy report: capacity and day and night headcount per shelter for about 17 days.
2. Works out, with plain code and no AI, for each shelter:
   - **Seen at most**: the highest night headcount in the window. This is proof the place has held that many people. It is not a bed count.
   - **Likely room**: seen at most minus the last reported night count, never below zero. It is always shown as "likely room, last reported <date>, call first". It is never shown as free beds.
   - **Stale**: the last report is more than 2 days old, or the shelter never reports.
   - **Confidence** (high, medium, low): from how fresh the reports are and how steady the counts are. The rule is in `sahibasera/estimator.py` with unit tests.
3. Ranks the nearest shelters with likely room for a group of a given size. A replay mode (`?date=YYYY-MM-DD`) shows the state on a past night.
4. Pulls IMD district nowcast warnings (cold wave, fog) for Delhi.
5. An agent answers questions like "where can I take 4 people near Kashmere Gate?" in Hindi or English, and Amazon Polly can read the answer aloud. The model only picks tools and phrases the answer. Every number comes from a tool result.

## The headline number

From the saved snapshot of 18 Dec 2026 (`data/snapshots/`), 382 shelters:

| | Count |
|---|---|
| Listed capacity | 20,940 |
| Sum of each shelter's peak night headcount in 1 to 16 Dec | 7,730 |
| Sum of each shelter's last reported night count | 7,134 |
| Shelters with a stale or missing report | 110 |

So listed capacity is about 2.7 times what the board's own counts ever showed. Peak is not a bed count: a shelter can hold more people than it ever held in these 17 days. It is the most the data can prove.

## Checked against the Times of India ground check

The article (15 Jan 2026) counted real beds in several shelters on 13 Jan 2026. I wrote down what it says in `data/toi_groundcheck.json` before running the estimator. `scripts/toi_check.py` replays the DUSIB report for 1 to 13 Jan 2026 and compares. Result file: `results/toi_check.json`. It is generated, not hand-written.

Of 9 shelter entries in the article, 8 could be matched to one DUSIB code. Yamuna Bazar matched three shelters, so it is not scored.

- In 8 of 8, the peak headcount was closer to the reporter's bed count than the listed capacity was.
- In 4 of 8, the peak was within 25 percent of the reporter's bed count.
- The misses, shown honestly:
  - Motia Khan (028): peak 9, reporter counted 15 beds, listed 540. Headcount undercounts beds here.
  - Chabi Ganj Community Centre (023): peak 12, 18 beds, listed 280. Same direction.
  - Majnu ka Tilla community hall (059): peak 33, 20 beds, listed 100. Headcount is above the reporter's beds.
  - Majnu ka Tilla other 50-bed shelter (081): peak 9, 15 beds. Weak match.
- Citywide, the sum of peaks for 1 to 13 Jan 2026 is 8,349. An activist quoted in the article says Delhi can sleep only 6,500 to 7,000 people. Our number is outside that range, higher by about 1,350 to 1,850.

Caveats: the article is from an earlier winter than the December data the app serves. The capacity figures in the DUSIB report we fetched sum to 20,940, not the 19,724 in the article, so the list has changed. The mapping of article names to DUSIB codes is mine; each one is written in the JSON file.

## Honest limits

- A headcount is not a live bed count. Always call first.
- Delhi only. Shelter type is the building type (RCC, tent, and so on), not who the shelter admits. Some shelters are for women, families or drug rehabilitation. The data does not say which, beyond the name.
- Locations are approximate. DUSIB publishes no coordinates. I looked up each shelter on OpenStreetMap Nominatim by name and locality, so many points are neighbourhood level. 213 of 382 shelters could be placed (157 of the 286 that ever report), and some of those points may still be wrong. Weak matches were dropped by a simple rule in `sahibasera/geo.py`. Shelters without a position are listed but never ranked as "nearest". Only 75 of the 382 shelters could be matched to an address and phone in the DUSIB shelter list, because the two DUSIB pages use different spellings and no shared code.
- The no-model fallback finds a place by matching Latin-script words in shelter names, so Hindi place names typed in Devanagari are not placed unless the app sends a latitude and longitude (the web page does this from the map or the phone's location). The Bedrock agent is not limited this way, but is NOT VERIFIED.
- The IMD feed at the time of the snapshot had no Delhi warnings, so the saved alerts are empty.
- Phone numbers are the shelter staff numbers DUSIB publishes. No data about homeless people is stored.

## Where AWS fits

| Piece | AWS service | Status |
|---|---|---|
| Nightly DUSIB fetch (21:00 IST) and IMD check (every 30 minutes) | EventBridge Scheduler to Lambda | Written, synthesizes. NOT VERIFIED live |
| Raw snapshots, audio, static site | S3 | Same |
| Parsed data | DynamoDB on demand | Same |
| API | API Gateway HTTP API to Lambda (Python 3.13) | Same |
| Site delivery | CloudFront in front of S3 | Same |
| Agent | Strands Agents SDK on Amazon Bedrock, Amazon Nova model | Written. NOT VERIFIED against Bedrock. Falls back to plain code if Bedrock fails |
| Voice | Amazon Polly, voice Kajal, neural, hi-IN and en-IN | Written. NOT VERIFIED |
| Infrastructure as code | AWS CDK in Python | `cdk synth` passes offline (`results/cdk_synth.log`) |

Cost safety: DynamoDB is on demand, no provisioned capacity, no VPC or NAT, log retention one week.

## Run it locally

```
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m sahibasera.local_server        # http://localhost:8000
.venv/Scripts/python.exe -m pytest                         # tests
.venv/Scripts/python.exe scripts/toi_check.py              # regenerate results/toi_check.json
```

The local server serves the API and the `web/` folder. With no AWS access, `/api/ask` uses the deterministic fallback and says `"mode": "fallback"`.

## API

- `GET /api/summary`
- `GET /api/shelters`
- `GET /api/nearest?lat=..&lon=..&people=N[&date=YYYY-MM-DD]`
- `GET /api/alerts`
- `POST /api/ask` with `{question, lang: "hi"|"en", lat?, lon?}`

Example responses are in `web/sample_api/`, generated from the real parsed data by `scripts/make_sample_api.py`.

## Deploy (needs a working AWS account)

```
bash scripts/build_layer.sh            # strands-agents layer, no Docker needed
cd infra
npx aws-cdk@2 deploy                   # uses your CLI profile and region (ap-south-1)
aws lambda invoke --function-name <IngestFunctionName output> out.json   # first data load
```

The model id is one constant, `BEDROCK_MODEL_ID` in `infra/sahibasera_stack.py` and `sahibasera/agent.py`. Confirm it works in your region before relying on it.

## Layout

- `sahibasera/` parser, estimator, dataset join, geocoder, storage adapter (local JSON or DynamoDB and S3), API router, agent, Polly hook, Lambda handlers
- `infra/` CDK app
- `data/snapshots/` dated raw copies of every source, used as test fixtures
- `data/geocode_cache.json` every geocoding result
- `results/` generated check outputs
- `tests/` pytest suite
- `web/` the front end

## Data sources and credit

- Delhi Urban Shelter Improvement Board occupancy report and shelter list, public pages at delhishelterboard.in.
- India Meteorological Department district nowcast RSS.
- Times of India, "Harsh home truths about shelters", 15 Jan 2026, used only as an outside check.
- Place lookups: data from OpenStreetMap contributors (ODbL), via Nominatim, at one request per second.

## Built during the hackathon

- Event: WeMakeDevs x AWS Winter Hacks, 17 Dec 2026 08:00 IST to 20 Dec 2026 midnight IST.
- First commit: 18 Dec 2026. No code from before the event.
- License: MIT.
