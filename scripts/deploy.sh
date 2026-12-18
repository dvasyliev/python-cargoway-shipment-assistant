#!/usr/bin/env bash
# Deploy the mock client systems and the pilot as two AWS Lambda functions with Function URLs.
# Before you run it: both images are in the ECR repositories cargoway-mocks and cargoway-pilot,
# the SSM parameters /cargoway/<NAME> exist, and the role cargoway-lambda from the earlier lesson exists.
set -euo pipefail

ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
AWS_REGION="$(aws configure get region)"
REGISTRY="${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/cargoway-lambda"
ENV_FILE="$(mktemp)"
trap 'rm -f "$ENV_FILE"' EXIT

# Create one function from its image and wait until it is active.
create_function() {
  echo "Creating the function $1"
  aws lambda create-function --function-name "$1" --package-type Image \
    --code "ImageUri=${REGISTRY}/$1:latest" --role "$ROLE_ARN" \
    --memory-size 1024 --timeout 120 "${@:2}" \
    --query FunctionName --output text
  aws lambda wait function-active-v2 --function-name "$1" >/dev/null
}

# Give the function a public address. The address is in FUNCTION_URL, without a slash at the end.
expose_function() {
  echo "Opening the Function URL of $1"
  FUNCTION_URL="$(aws lambda create-function-url-config --function-name "$1" --auth-type NONE \
    --invoke-mode RESPONSE_STREAM --query FunctionUrl --output text)"
  FUNCTION_URL="${FUNCTION_URL%/}"
  aws lambda add-permission --function-name "$1" --statement-id url-invoke-url \
    --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE >/dev/null
  # One permission is not enough: the address still answers 403.
  echo "Health check after the first permission: $(curl -s -o /dev/null -w '%{http_code}' "$FUNCTION_URL/health")"
  aws lambda add-permission --function-name "$1" --statement-id url-invoke-function \
    --action lambda:InvokeFunction --principal '*' --invoked-via-function-url >/dev/null
  # The second permission needs a few seconds to work.
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    CODE="$(curl -s -o /dev/null -w '%{http_code}' "$FUNCTION_URL/health")"
    [ "$CODE" = "200" ] && break
    sleep 3
  done
  echo "Health check after the second permission: $CODE"
}

# The mock client systems go first: the pilot needs their address.
create_function cargoway-mocks
expose_function cargoway-mocks
MOCKS_URL="$(aws lambda get-function-url-config --function-name cargoway-mocks --query FunctionUrl --output text)"
MOCKS_URL="${MOCKS_URL%/}"
# The mocks keep their state in memory, so only one copy may run.
aws lambda put-function-concurrency --function-name cargoway-mocks --reserved-concurrent-executions 1 \
  --query ReservedConcurrentExecutions --output text 2>/dev/null \
  || echo "This account cannot reserve concurrency yet: mocks may run in two copies and lose state"

# The secrets become the environment of the pilot. They go through a temporary file, never to the screen.
aws ssm get-parameters-by-path --path /cargoway/ --with-decryption --query 'Parameters[].[Name,Value]' --output text \
  | python3 -c '
import json, sys
variables = {}
for line in sys.stdin:
    name, value = line.rstrip("\n").split("\t", 1)
    variables[name.rsplit("/", 1)[-1]] = value
variables.update(MOCKS_URL=sys.argv[1], CODE_DELIVERY="log", SHIPMENT_SOURCE="erp", LANGFUSE_TRACING_ENABLED="false")
json.dump({"Variables": variables}, open(sys.argv[2], "w"))
' "$MOCKS_URL" "$ENV_FILE"

create_function cargoway-pilot --environment "file://${ENV_FILE}"
expose_function cargoway-pilot
echo "Pilot URL: ${FUNCTION_URL}"
