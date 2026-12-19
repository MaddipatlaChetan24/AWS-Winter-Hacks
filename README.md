<div align="center">

# Margazhi Planner

**Turn scattered concert posters into a clash-free schedule.**

Upload sabha schedule posters from Chennai's December music season. AI agents read them, you confirm anything unclear, and a planner builds a schedule you can actually attend.

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://python.org)
[![AWS SAM](https://img.shields.io/badge/AWS-SAM-FF9900)](https://aws.amazon.com/serverless/sam/)
[![Amazon Bedrock](https://img.shields.io/badge/Amazon-Bedrock-01A88D)](https://aws.amazon.com/bedrock/)
[![Strands Agents](https://img.shields.io/badge/Strands-Agents-6D4AFF)](https://strandsagents.com)

![Margazhi Planner home page](docs/home.jpg)

</div>

> **Status:** built for AWS Winter Hacks 2026. Tested locally with simulated model answers; not yet run on real Amazon Bedrock or with real posters. Screenshots show the fictional sample poster.

---

## Features

| Feature | Description |
|---|---|
| **Poster Reading** | A reader agent transcribes each poster and a checker agent flags doubtful entries |
| **You Confirm, It Never Guesses** | Unclear entries wait for you, next to the poster image, before they can enter a plan |
| **Clash-Free Planner** | Plain Python picks the best set of concerts for your free hours, travel time, meal break and daily limit |
| **Reasons for Everything** | Every concert shows why it was picked, and every one left out shows what removed it |
| **Plain-Language Preferences** | Type "I love Todi, at most 2 a day" and an agent fills in the settings |
| **Must-Sees and Cancellations** | Pin a concert or mark one cancelled, and the plan rebuilds around it |
| **Take It With You** | Calendar file (`.ics`), WhatsApp sharing, and print or PDF |
| **Installable and Offline** | Add it to your home screen; your saved plan opens without internet |

<table>
<tr>
<td width="50%"><img src="docs/plan.jpg" alt="Plan shown as concert tickets"></td>
<td width="50%"><img src="docs/week.jpg" alt="Week at a glance, including concerts left out"></td>
</tr>
<tr>
<td align="center"><sub>Your plan as concert tickets</sub></td>
<td align="center"><sub>Week at a glance</sub></td>
</tr>
</table>

---

## Architecture

```mermaid
flowchart LR
    A["Web page<br/>(AWS Amplify)"] --> B["API Gateway"] --> C["AWS Lambda"]

    C --> D["Reader agent"]
    C --> E["Checker agent"]
    C --> F["Preferences agent"]
    C --> G["Explainer agent"]
    C --> H["Planner<br/>(plain Python)"]

    D --> I["Amazon Bedrock"]
    E --> I
    F --> I
    G --> I

    C --> J["S3<br/>(poster images)"]
    C --> K["DynamoDB<br/>(cached readings)"]
    H --> L["Plan + calendar file"]
```

| Route | Handled by | Uses Bedrock |
|---|---|---|
| `POST /extract` | Reader agent | Yes, unless this image was already read |
| `POST /check` | Checker agent; can only add doubt, never change an entry | Yes, unless already checked |
| `POST /prefs` | Preferences agent; code keeps only valid settings | Yes |
| `POST /plan` | Planner; the same input always gives the same plan | No |
| `POST /explain` | Explainer agent | Yes |

---

## Tech Stack

- **AI**: [Amazon Bedrock](https://aws.amazon.com/bedrock/) with [Strands Agents](https://strandsagents.com)
- **Backend**: Python 3.13 on AWS Lambda, behind API Gateway
- **Storage**: Amazon S3 and DynamoDB
- **Frontend**: HTML, CSS and vanilla JavaScript, with no external libraries
- **Infrastructure**: [AWS SAM](https://aws.amazon.com/serverless/sam/)
- **Testing**: pytest, and Puppeteer with headless Chrome

---

## Quick Start

Try the app on your computer. No AWS account is needed, because the model answers are simulated.

```bash
git clone https://github.com/MaddipatlaChetan24/AWS-Winter-Hacks.git
cd AWS-Winter-Hacks

python3 -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows

python tests/ui/fake_api.py .
```

Open **http://127.0.0.1:8765** and press **Try a sample poster**. In this mode any poster you upload returns the same made-up concerts.

---

## Deploy to AWS

You need the AWS CLI (logged in), the SAM CLI, Docker, and access to a vision model in Amazon Bedrock. **Set an AWS Budget alert first:** model calls cost money and the API has no login.

```bash
sam build --use-container
sam deploy --guided --region ap-south-1
```

1. Enter your Bedrock model or inference profile ID as `ModelId`, and answer **y** to each "has no authentication" question.
2. Copy the `ApiUrl` output into `API` in `frontend/index.html`.
3. Run `cd frontend && zip -r ../site.zip .` and upload `site.zip` to AWS Amplify ("deploy without Git").

To remove everything, empty the S3 bucket and run `sam delete`.

### Cost controls

- Reading a new poster takes two model calls. Uploading the same image again takes none while its reading is cached.
- The API is limited to 0.5 requests a second, with bursts of 3.
- Posters and readings expire after 14 days, and logs after 7.

---

## Project Structure

```text
├── template.yaml            # AWS resources (SAM)
├── backend/
│   ├── app.py               # Lambda handler, routes and cache
│   ├── agents.py            # Reader, checker, preferences and explainer agents
│   ├── extract.py           # Poster prompt and output parsing
│   ├── prefs.py             # Checks the settings an agent suggests
│   ├── planner.py           # Clash-free planning, no AI
│   └── calendar_ics.py      # Calendar export
├── frontend/                # Web page, icons and offline support
├── scripts/
│   ├── try_posters.py       # Measures accuracy and speed on real posters
│   └── make_icons.py        # Draws the app icons
├── docs/                    # Screenshots
└── tests/                   # Python tests, and browser tests in tests/ui
```

---

## Tests

```bash
# 49 Python tests
pip install -r requirements-dev.txt
python -m pytest tests

# 42 browser checks (needs Node.js and Google Chrome; default path is for macOS, or set CHROME)
npm install --prefix tests/ui
python tests/ui/fake_api.py .          # leave running, then in a second terminal:
node tests/ui/flow.mjs "$PWD"
```

The planner is also checked against a brute-force search on 300 random days.

---

## Limits

- Travel times are numbers you enter, not live traffic.
- When a poster shows no end time, the planner assumes 2 hours and says so.

## AI Tools Used

Claude Code, for code, tests and documentation.

---

<div align="center">
<sub>Built with Amazon Bedrock, Strands Agents, AWS Lambda and Python</sub>
</div>
