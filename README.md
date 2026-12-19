# Margazhi Planner

Chennai's Margazhi season has many sabhas, each with its own schedule poster.
This app reads the posters and builds a clash-free concert plan.

## How it uses AWS
    Page -> API Gateway -> Lambda
      /extract  Reader agent      -> Bedrock (skipped if this image was read before), S3 + DynamoDB
      /check    Checker agent     -> Bedrock (can only add doubt)
      /prefs    Preferences agent -> Bedrock (plain words to settings; code keeps only valid values)
      /plan     Planner           -> plain Python, repeatable; also returns an .ics calendar
      /explain  Explainer agent   -> Bedrock

Agents use Strands Agents, AWS's open-source SDK.

## What it does
- **Posters:** upload several at once, or drop them on the page. Each poster shows its own
  status; if one fails, the rest carry on and it gets a Retry button.
- **Review:** entries the model was unsure about wait for you, next to the poster image,
  before they can enter a plan. The app does not guess.
- **Preferences:** favourite artists and ragas, free hours, travel minutes between venues
  (one number, plus optional numbers for specific venue pairs), concerts per day, and a
  meal break. Or describe them in words and let the preferences agent fill the form.
- **Plan:** the best set of concerts you can actually reach, per day, with a timeline.
  Each concert says why it was picked, and the gap before it. "Not in your plan" lists
  every other concert with the clash or rule that removed it. These reasons come from
  the planner code, not the model. Pin any concert as a must-see and the plan rebuilds
  around it; mark one cancelled and it replans.
- **Live progress:** a tracker follows the agents as they work, and artists and ragas found
  on your posters become one-tap favourites.
- **Two views:** concert tickets per day with a timeline, or a week-at-a-glance grid that
  also shows the left-out concerts; tap any block for the reason.
- **Take it with you:** download an .ics calendar file (Chennai time, UTC+5:30), share the
  plan on WhatsApp, or print it / save it as a PDF (a clean, ink-friendly page).
- **Installable:** add it to your home screen. Your concerts, settings and last plan are kept
  in this browser, so a reload loses nothing and the saved plan opens offline (poster images
  are not kept; making a new plan needs the internet).
- **Midnight and light themes;** the choice is remembered. Animations stop for people who
  ask their device for reduced motion.

## Run
    pip install -r requirements-dev.txt
    python -m pytest tests
    sam build --use-container   # needs Docker
    sam deploy --guided --region ap-south-1
Answer **y** to each "has no authentication" question. Paste the `ApiUrl` output into `API`
in `frontend/index.html`, then:

    cd frontend && zip -r ../site.zip .

Upload `site.zip` in Amplify ("deploy without Git").

Browser test of the whole page (needs Node and Google Chrome; no AWS):

    cd tests/ui && npm install && cd ../..
    python tests/ui/fake_api.py . &
    node tests/ui/flow.mjs "$PWD"

## Cost safety
Built to run on a free-tier AWS account. Bedrock model calls are the only real cost;
the rest should stay within free allowances at hackathon scale.
- Set an AWS Budget alert before the first model call (the API has no login).
- A poster costs two vision calls (reader, checker). The same image again costs none:
  readings are cached by image hash, so judges pressing "Try a sample poster" are free.
- "Fill in the settings for me" and "Explain this plan" each cost one small text call.
- The API is throttled to 0.5 requests a second (bursts of 3).
- Posters (S3) and readings (DynamoDB) expire after 14 days; Lambda logs after 7.
- Test real posters with `scripts/try_posters.py`: it asks first, calls once per poster,
  and keeps results in `test-posters/` (ignored by git).
- After judging, empty the bucket and run `sam delete`.

## Testing status
- 49 Python tests: planner (including a check against brute force on 300 random days),
  poster and settings parsing, API handler, calendar file.
- 42 browser checks in headless Chrome, run against the real handler and planner with
  the model calls replaced by fixed answers (tests/ui): posters, retry, review, plan,
  pins, themes, week view, print layout, installable app and offline reload.
- Not yet tested: real Amazon Bedrock calls, real posters, response times, Amplify hosting.

## Limits
- Travel times are numbers you set, not live traffic.
- Entries the model is unsure about wait for you to confirm them.

## AI tools used
Claude Code (Anthropic; Claude Opus 5.5 and Claude Fable 5.2 models): code review, code, tests
and documentation edits. Add any others you use.
