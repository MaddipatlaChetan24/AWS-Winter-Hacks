# Writeup draft (check every claim against what you actually deployed and tested)

## Problem
Margazhi concerts are announced on many separate posters. Listeners have to work out
by hand which ones they can attend.

## Build
Upload posters. A reader agent transcribes them, a checker agent flags doubtful
entries, you confirm them, and a planner picks a schedule without overlaps, using one
travel time you set and a 2-hour length when no end is printed. An explainer agent summarises it.

## Where AWS fits
Strands Agents (AWS open source) runs the three agents on Amazon Bedrock. Lambda and
API Gateway serve them, S3 keeps poster images, DynamoDB keeps the first
transcription, and Amplify hosts the page (remove this if you did not deploy it there).

## AI tools used
Claude (code and draft text). Add any others.

## Tested so far
Fill in: number of posters, languages, mistakes found.
