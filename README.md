# Margazhi Planner

Chennai's Margazhi season has many sabhas, each with its own schedule poster.
This app reads the posters and builds a clash-free concert plan.

## How it uses AWS
    Page -> API Gateway -> Lambda
      /extract  Reader agent    -> Bedrock, then S3 + DynamoDB
      /check    Checker agent   -> Bedrock (can only add doubt)
      /plan     Planner         -> plain Python, repeatable; also returns an .ics calendar
      /explain  Explainer agent -> Bedrock

Agents use Strands Agents, AWS's open-source SDK.

The plan shows, for each concert, why it was picked (favourite artist, favourite raga,
or simply fits without a clash), the gap before it, and a "Not in your plan" list with
the reason each other concert was left out. These reasons come from the planner code,
not from the model. "Add to my calendar" downloads the plan as an .ics file
(times in Chennai time, UTC+5:30).

## Run
    pip install -r requirements-dev.txt
    python -m pytest tests
    sam build --use-container   # needs Docker
    sam deploy --guided --region ap-south-1
Answer **y** to each "has no authentication" question. Paste the `ApiUrl` output into `API`
in `frontend/index.html`, then:

    cd frontend && zip ../site.zip index.html sample-poster.jpg

Upload `site.zip` in Amplify ("deploy without Git").

## Cost safety
The API has no login, so set an AWS Budget alert before sharing the link.
After judging, empty the bucket and run `sam delete`.

## Testing status
- 25 automated tests: planner, poster-output parsing, API handler, calendar file.
- The page was clicked through in headless Chrome against the real handler and planner,
  with the three model calls replaced by fixed answers.
- Not yet tested: real Amazon Bedrock calls, real posters, response times, Amplify hosting.

## Limits
- Travel time between venues is one number you set, not live traffic.
- Entries the model is unsure about wait for you to confirm them.

## AI tools used
Claude Code (Anthropic; Claude Opus 5.5 and Claude Fable 5.2 models): code review, code, tests
and documentation edits. Add any others you use.
