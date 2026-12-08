# Runbook: <system name>

## 1. What the system does

<two sentences>

## 2. Where it runs

<services, regions, URLs, who owns the accounts>

## 3. How to start and stop it

Start the pilot: `scripts/deploy.sh`. Stop and remove it: `scripts/destroy.sh`.

## 4. How to check it is healthy

Open `/health` of the pilot URL. Read the logs in the log group `<LOG_GROUP>`. Open the dashboard at `/admin/dashboard`.

## 5. Common problems

| Symptom | Likely cause | What to do |
|---|---|---|
| <symptom> | <cause> | <action> |

The secrets of the pilot (the model key, the session secret and the database addresses) are in AWS Systems Manager under `<SSM_PREFIX>`.

## 6. How to run the evals

Score the model on the sealed set: `uv run --env-file .env python -m scripts.score_intents --split sealed`. Import the nightly carrier file: `uv run --env-file .env python -m app.carrier_feed latest`. Score the sealed set once, before go-live; never tune the prompt on it. A person runs the carrier import by hand; a scheduler is a phase two item.

## 7. Who to call

<names and contacts>

## 8. How to remove everything

Sign in first: `aws login`. Then run `scripts/destroy.sh`.
