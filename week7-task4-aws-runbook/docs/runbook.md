# Runbook: Week 7 API (EC2, S3, CloudWatch)

## 1. Architecture
API (FastAPI) and Postgres run with Docker Compose on one EC2 instance.
Documents are in a private S3 bucket and logs go to CloudWatch Logs (`/week7/api`).
Security group: port 8000 open to the world, SSH (22) only from my IP.

## 2. Git push to live URL
1. Local: `git add . && git commit -m "message" && git tag v1.1 && git push origin main --tags`
2. SSH to the server: `ssh -i week7-key.pem ec2-user@<ec2-public-ip>`
3. On the server: `cd ~/app && git pull origin main`
4. Rebuild and restart: `docker compose up -d --build`
5. Wait about 30 seconds, then check: `docker compose ps` (api shows healthy)
6. Verify the live URL: `curl http://<ec2-public-ip>:8000/health`
   Expected: `{"status":"ok","db":"ok","llm":"ok"}`

## 3. Rollback
1. SSH to the server and list tags: `git tag --sort=-creatordate | head`
2. Check out the last good version: `git checkout v1.0`
3. Rebuild: `docker compose up -d --build`
4. Verify: `curl http://<ec2-public-ip>:8000/health`
5. Back on main later: `git checkout main`
Data is safe: Postgres lives in the `pg_data` volume, so never run `docker compose down -v`.

## 4. Top 5 failures and fixes
| # | Symptom | Cause | Fix |
|---|---------|-------|-----|
| 1 | /health returns 503 with `"db":"down"` | Postgres container stopped or unhealthy | `docker compose ps`, `docker compose logs db`, then `docker compose up -d db` |
| 2 | URL times out from outside | Security group missing port 8000, or API not running | Add inbound TCP 8000 rule; check `docker compose ps` |
| 3 | SSH times out | My public IP changed, so the SG rule is stale | Update the port 22 rule to the new `<my-ip>/32` |
| 4 | No logs in CloudWatch | EC2 role missing logs permissions, wrong region, or log group typo | Attach `logs:CreateLogGroup/CreateLogStream/PutLogEvents` to the role; check `docker compose logs api` for "cloudwatch shipping failed" |
| 5 | S3 `AccessDenied` or presigned URL gives 403 | Wrong bucket in IAM policy, or the URL is older than 10 minutes | Fix the bucket ARN in the policy; generate a new presigned URL |

## 5. CloudWatch Logs Insights (slowest requests)
```
fields @timestamp, request_id, path, status, duration_ms
| filter ispresent(duration_ms)
| sort duration_ms desc
| limit 5
```

## 6. Billing alarm
Alarm `week7-billing-50usd` on `AWS/Billing EstimatedCharges > 50 USD` (us-east-1).
When it fires: stop the instance (`aws ec2 stop-instances --instance-ids <id>`) and check the Billing console.

## 7. Exact deployment commands (real AWS account)
```bash
# IAM: least privilege for one bucket (policy in docs/iam-policy.json)
aws iam create-user --user-name week7-app-user
aws iam create-policy --policy-name week7-s3-one-bucket --policy-document file://docs/iam-policy.json
aws iam attach-user-policy --user-name week7-app-user --policy-arn arn:aws:iam::<account-id>:policy/week7-s3-one-bucket

# S3 private bucket, upload, presigned URL (10 minutes)
aws s3api create-bucket --bucket <unique-bucket> --region us-east-1
aws s3api put-public-access-block --bucket <unique-bucket> --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3 cp sample_docs/report.txt s3://<unique-bucket>/docs/report.txt
aws s3 presign s3://<unique-bucket>/docs/report.txt --expires-in 600

# Security group: API port + SSH from my IP only
MYIP=$(curl -s https://checkip.amazonaws.com)
SG=$(aws ec2 create-security-group --group-name week7-api-sg --description "api and ssh" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 22 --cidr $MYIP/32
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 8000 --cidr 0.0.0.0/0

# EC2 instance (Amazon Linux 2023)
AMI=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 --query Parameter.Value --output text)
aws ec2 create-key-pair --key-name week7-key --query KeyMaterial --output text > week7-key.pem
aws ec2 run-instances --image-id $AMI --instance-type t3.micro --key-name week7-key --security-group-ids $SG

# On the instance
ssh -i week7-key.pem ec2-user@<ec2-public-ip>
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -SL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
git clone <your-repo-url> app && cd app
cp .env.example .env   # remove AWS_ENDPOINT_URL and the test keys; use an EC2 instance role instead
sudo docker compose up -d --build
curl http://<ec2-public-ip>:8000/health

# Billing alarm (us-east-1, billing alerts enabled)
aws cloudwatch put-metric-alarm --alarm-name week7-billing-50usd --namespace AWS/Billing --metric-name EstimatedCharges --dimensions Name=Currency,Value=USD --statistic Maximum --period 21600 --evaluation-periods 1 --threshold 50 --comparison-operator GreaterThanThreshold --region us-east-1
```

## 8. Local simulation used for this submission
No AWS account was available, so LocalStack (Docker) replaced S3, IAM and CloudWatch.
The Docker host stood in for the EC2 instance, and only port 8000 was published.
The same scripts run on real AWS by removing `AWS_ENDPOINT_URL` from `.env`.