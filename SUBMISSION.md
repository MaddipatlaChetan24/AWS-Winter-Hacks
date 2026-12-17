# Writeup draft (check every claim against what you actually deployed and tested)

## Problem
Margazhi concerts are announced on many separate posters. Listeners have to work out
by hand which ones they can attend.

## Build
Upload posters. A reader agent transcribes them, a checker agent flags doubtful
entries, and you confirm them next to the poster image; the app does not guess. Tell it
what you like in a form or in your own words (a preferences agent fills the form, and code
keeps only valid settings). A planner, in plain code, picks the best set of concerts you
can reach each day: free hours, travel time between venues, concerts per day, a meal break,
and must-see pins, with a 2-hour length when no end is printed. Each concert shows why it
was picked, and every concert left out shows what removed it; these reasons come from the
planner code, not the model. An explainer agent summarises the plan, which downloads as an
.ics calendar file, shares to WhatsApp or prints. The page installs to a phone's home
screen, opens the saved plan offline, and has midnight and light themes. If one poster fails, the others carry on and it
can be retried.

## Where AWS fits
Strands Agents (AWS open source) runs the four agents on Amazon Bedrock. Lambda and
API Gateway serve them, S3 keeps poster images, DynamoDB keeps the first
transcription, and Amplify hosts the page (remove this if you did not deploy it there).

## AI tools used
Claude (code and draft text), including Claude Code (Claude Opus 5.5 and Claude Fable 5.2
models) for code review, code, tests and documentation edits. Add any others.

## Tested so far
- 49 Python tests (planner, including a brute-force check on 300 random days; parsing;
  API handler; calendar export).
- 31 browser checks of the full page in headless Chrome, with the model calls replaced
  by fixed answers.
- Still to do: real posters on Amazon Bedrock. Fill in: number of posters, languages,
  mistakes found, response times.
