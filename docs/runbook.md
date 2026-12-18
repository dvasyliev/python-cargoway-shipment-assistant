# Runbook: Cargoway shipment assistant

## 1. What the system does

The assistant answers the questions Cargoway customers send to support: where a shipment is, what the delivery policy says, and late delivery refund requests. A staff member approves every refund.

## 2. Where it runs

- **Functions:** two AWS Lambda functions from container images, `cargoway-pilot` and `cargoway-mocks` (1024 MB, 120 s timeout). Each has a public Function URL (auth NONE, response streaming). `cargoway-mocks` keeps its state in memory, so it is limited to 1 concurrent copy.
- **Images:** ECR repositories `cargoway-pilot` and `cargoway-mocks`.
- **Database:** RDS instance `cargoway-pilot-db`, security group `cargoway-pilot`.
- **Access and cost:** IAM role `cargoway-lambda` (policy `AWSLambdaBasicExecutionRole`), budget `cargoway-monthly`.
- **Pilot settings set by `scripts/deploy.sh`:** `CODE_DELIVERY=log` (codes are written to the log, not sent), `SHIPMENT_SOURCE=erp`, `LANGFUSE_TRACING_ENABLED=false`, and `MOCKS_URL` set to the mocks URL.
- **Region:** the default region of your AWS CLI (`aws configure get region`). The scripts set no value. Ask Brian and write it here.
- **URLs:** `scripts/deploy.sh` prints `Pilot URL: ...` at the end. Later: `aws lambda get-function-url-config --function-name cargoway-pilot --query FunctionUrl --output text`. For the mocks use `--function-name cargoway-mocks`.
- **Who owns the AWS account:** not recorded. Ask Brian.

## 3. How to start and stop it

Before you run `scripts/deploy.sh` you need:

- `aws login` done, and a default region set.
- `curl` and `python3` installed.
- Both images in the ECR repositories `cargoway-mocks` and `cargoway-pilot`.
- The SSM parameters `/cargoway/<NAME>` (see section 5).
- The IAM role `cargoway-lambda`.

The scripts do not build the images or create the role or the database. Ask Brian where they come from.

Start the pilot: `scripts/deploy.sh`. It creates `cargoway-mocks` first, then `cargoway-pilot`, and prints the pilot URL.

There is no stop, only removal. `scripts/destroy.sh [iam|rds|all|functions|ecr]` removes in stages:

- `functions`: both Function URLs, both functions and their log groups.
- `ecr`: both ECR repositories with their images, and the four SSM parameters.
- `all`: `functions`, then `ecr`.
- `rds`: the database `cargoway-pilot-db` and the security group `cargoway-pilot`.
- `iam`: the role `cargoway-lambda` and the budget `cargoway-monthly`.
- No argument: `all`, then `rds`, then `iam`.

## 4. How to check it is healthy

Open `<pilot URL>/health`. It must answer HTTP 200 (`scripts/deploy.sh` checks for 200). Read the logs in the log groups `/aws/lambda/cargoway-pilot` and `/aws/lambda/cargoway-mocks`. Open the dashboard at `<pilot URL>/admin/dashboard`. How to sign in, and what a good page looks like: ask Brian.

## 5. Common problems

| Symptom | Likely cause | What to do |
|---|---|---|
| A new Function URL answers 403 | The second permission needs a few seconds to work | Wait, then open `/health` again. `scripts/deploy.sh` retries 10 times, 3 s apart. |
| The mocks lose their data | The account cannot reserve concurrency, so two copies run (`scripts/deploy.sh` prints "This account cannot reserve concurrency yet") | `aws lambda put-function-concurrency --function-name cargoway-mocks --reserved-concurrent-executions 1` |
| The pilot still uses an old secret | `scripts/deploy.sh` copies the SSM values into the function when it creates it | Change the parameter, then deploy again |

The secrets of the pilot are in AWS Systems Manager under `/cargoway/`: `OPENAI_API_KEY` (the model key), `SESSION_SECRET`, `DATABASE_URL` and `ERP_DATABASE_URL` (the database addresses).

## 6. How to run the evals

You need `uv`, a `.env` file (which keys it holds: ask Brian) and `data/conversations.csv` with every sealed row labeled; the scorer stops on unlabeled rows.

Score the model on the sealed set: `uv run --env-file .env python -m scripts.score_intents --split sealed`. The splits are `dev`, `validation` and `sealed`. The flag `--write-row` appends the result to `docs/model-comparison.md`. Score the sealed set once, before go-live; never tune the prompt on it.

Import the nightly carrier file: `uv run --env-file .env python -m app.carrier_feed latest`. This command is outside `scripts/` and was not checked. A person runs the nightly carrier import by hand; a scheduler is a phase two item.

## 7. Who to call

- Sponsor: Susan, susan@cargoway.example.
- IT lead: Brian, brian@cargoway.example.
- Support lead: Mike. No contact is recorded; ask Susan.

## 8. How to remove everything

1. Sign in: `aws login`. Check the account: `aws sts get-caller-identity`.
2. Run `scripts/destroy.sh`.

This cannot be undone. It deletes the database `cargoway-pilot-db` without a final snapshot or backups, and deletes the images and the four SSM parameters.

The script ignores every error and always prints "Done.", so "Done." does not prove removal. It is safe to run again. Then check that nothing is left: `aws lambda list-functions`, `aws rds describe-db-instances` and `aws ecr describe-repositories`.
