#!/usr/bin/env bash
# Delete the AWS resources of the pilot, by the names the lessons use.
# Usage: scripts/destroy.sh [iam|rds|all|functions|ecr]
# Stage all runs functions, then ecr. Without an argument the stages run in the order all, rds, iam (the role is deleted after the functions that use it).
# Every stage skips what does not exist, so the script is safe to run again.
set -u

STAGE="${1:-everything}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"

stage_functions() {
  echo "Stage functions: the Function URLs and the two Lambda functions"
  for name in cargoway-pilot cargoway-mocks; do
    aws lambda delete-function-url-config --function-name "$name" >/dev/null 2>&1 || true
    aws lambda delete-function --function-name "$name" >/dev/null 2>&1 || true
  done
  # Lambda made both log groups itself.
  aws logs delete-log-group --log-group-name /aws/lambda/cargoway-pilot >/dev/null 2>&1 || true
  aws logs delete-log-group --log-group-name /aws/lambda/cargoway-mocks >/dev/null 2>&1 || true
}

stage_ecr() {
  echo "Stage ecr: images and secrets"
  for repo in cargoway-pilot cargoway-mocks; do
    aws ecr delete-repository --repository-name "$repo" --force >/dev/null 2>&1 || true
  done
  for name in OPENAI_API_KEY SESSION_SECRET DATABASE_URL ERP_DATABASE_URL; do
    aws ssm delete-parameter --name "/cargoway/${name}" >/dev/null 2>&1 || true
  done
}

stage_all() {
  stage_functions
  stage_ecr
}

stage_rds() {
  echo "Stage rds: the database and its security group"
  aws rds delete-db-instance --db-instance-identifier cargoway-pilot-db \
    --skip-final-snapshot --delete-automated-backups >/dev/null 2>&1 || true
  aws rds wait db-instance-deleted --db-instance-identifier cargoway-pilot-db >/dev/null 2>&1 || true
  SG_ID="$(aws ec2 describe-security-groups --filters Name=group-name,Values=cargoway-pilot \
    --query 'SecurityGroups[0].GroupId' --output text 2>/dev/null || echo None)"
  if [ "$SG_ID" != "None" ] && [ -n "$SG_ID" ]; then
    aws ec2 delete-security-group --group-id "$SG_ID" >/dev/null 2>&1 || true
  fi
}

stage_iam() {
  echo "Stage iam: the role and the budget"
  aws iam detach-role-policy --role-name cargoway-lambda \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole >/dev/null 2>&1 || true
  aws iam delete-role --role-name cargoway-lambda >/dev/null 2>&1 || true
  aws budgets delete-budget --account-id "$ACCOUNT_ID" --budget-name cargoway-monthly >/dev/null 2>&1 || true
}

case "$STAGE" in
  all) stage_all ;;
  functions) stage_functions ;;
  ecr) stage_ecr ;;
  rds) stage_rds ;;
  iam) stage_iam ;;
  everything) stage_all; stage_rds; stage_iam ;;
  *) echo "Unknown stage: $STAGE (use iam, rds, all, functions or ecr)"; exit 1 ;;
esac

echo "Done."
