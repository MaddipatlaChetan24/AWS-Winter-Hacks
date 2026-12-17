# Writeup draft (check every claim against what you actually deployed and tested)

## Problem
Margazhi concerts are announced on many separate posters. Listeners have to work out
by hand which ones they can attend.

## Build
Upload posters. A reader agent transcribes them, a checker agent flags doubtful
entries, you confirm them, and a planner picks a schedule without overlaps, using one
travel time you set and a 2-hour length when no end is printed. Each concert in the plan
shows why it was picked, and every concert left out shows the clash that removed it; these
reasons come from the planner code, not the model. An explainer agent summarises the plan,
and the plan downloads as an .ics file for any calendar app.

## Where AWS fits
Strands Agents (AWS open source) runs the three agents on Amazon Bedrock. Lambda and
API Gateway serve them, S3 keeps poster images, DynamoDB keeps the first
transcription, and Amplify hosts the page (remove this if you did not deploy it there).

## AI tools used
Claude (code and draft text), including Claude Code (Claude Opus 5.5 and Claude Fable 5.2
models) for code review, code, tests and documentation edits. Add any others.

## Tested so far
- 25 automated tests (planner, parsing, API handler, calendar export).
- Full page flow in headless Chrome with the model calls replaced by fixed answers.
- Still to do: real posters on Amazon Bedrock. Fill in: number of posters, languages,
  mistakes found, response times.
