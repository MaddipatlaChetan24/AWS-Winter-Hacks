# Margazhi Planner

Chennai's Margazhi season has many sabhas, each with its own schedule poster.
This app reads the posters and builds a clash-free concert plan.

## How it uses AWS
    Page -> API Gateway -> Lambda
      /extract  Reader agent    -> Bedrock, then S3 + DynamoDB
      /check    Checker agent   -> Bedrock (can only add doubt)
      /plan     Planner         -> plain Python, repeatable
      /explain  Explainer agent -> Bedrock

Agents use Strands Agents, AWS's open-source SDK.

## Run
    pip install pytest strands-agents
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

## Limits
- Travel time between venues is one number you set, not live traffic.
- Entries the model is unsure about wait for you to confirm them.

## AI tools used
Claude (code). Add any others you use.
