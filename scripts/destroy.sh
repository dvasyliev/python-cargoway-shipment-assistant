#!/usr/bin/env bash
# Delete the AWS resources of the pilot, by the names the lessons use.
# Usage: scripts/destroy.sh [iam|rds|ecs|services|ecr]
# Stage ecs runs services, then ecr. Without an argument all stages run in the order ecs, rds, iam (a service without its role hangs in DRAINING).
# Every stage skips what does not exist, so the script is safe to run again.
set -u

STAGE="${1:-all}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
REGION="$(aws configure get region)"

stage_services() {
  echo "Stage services: the two ECS Express services"
  for name in cargoway-pilot cargoway-mocks; do
    aws ecs delete-express-gateway-service \
      --service-arn "arn:aws:ecs:${REGION}:${ACCOUNT_ID}:service/default/${name}" >/dev/null 2>&1 || true
  done
  # A service in DRAINING blocks a new one with the same name, so wait until both are gone.
  # One wait per service: the waiter returns as soon as any listed service is inactive.
  for name in cargoway-pilot cargoway-mocks; do
    aws ecs wait services-inactive --cluster default --services "$name" >/dev/null 2>&1 || true
  done
}

stage_ecr() {
  echo "Stage ecr: images, secrets and logs"
  for repo in cargoway-pilot cargoway-mocks; do
    aws ecr delete-repository --repository-name "$repo" --force >/dev/null 2>&1 || true
  done
  for name in OPENAI_API_KEY SESSION_SECRET DATABASE_URL ERP_DATABASE_URL; do
    aws ssm delete-parameter --name "/cargoway/${name}" >/dev/null 2>&1 || true
  done
  aws logs delete-log-group --log-group-name /cargoway/pilot >/dev/null 2>&1 || true
}

stage_ecs() {
  stage_services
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
  echo "Stage iam: roles and the budget"
  for role in cargoway-ecs-execution cargoway-ecs-infrastructure; do
    for policy in $(aws iam list-attached-role-policies --role-name "$role" \
      --query 'AttachedPolicies[].PolicyArn' --output text 2>/dev/null); do
      aws iam detach-role-policy --role-name "$role" --policy-arn "$policy" >/dev/null 2>&1 || true
    done
    for policy in $(aws iam list-role-policies --role-name "$role" --query 'PolicyNames[]' --output text 2>/dev/null); do
      aws iam delete-role-policy --role-name "$role" --policy-name "$policy" >/dev/null 2>&1 || true
    done
    aws iam delete-role --role-name "$role" >/dev/null 2>&1 || true
  done
  aws budgets delete-budget --account-id "$ACCOUNT_ID" --budget-name cargoway-monthly >/dev/null 2>&1 || true
}

case "$STAGE" in
  ecs) stage_ecs ;;
  services) stage_services ;;
  ecr) stage_ecr ;;
  rds) stage_rds ;;
  iam) stage_iam ;;
  all) stage_ecs; stage_rds; stage_iam ;;
  *) echo "Unknown stage: $STAGE (use iam, rds, ecs, services or ecr)"; exit 1 ;;
esac

echo "Done."
