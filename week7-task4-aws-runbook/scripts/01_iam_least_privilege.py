import json
from pathlib import Path

from botocore.exceptions import ClientError

from common import BUCKET, client

iam, sts = client("iam"), client("sts")
USER, POLICY = "week7-app-user", "week7-s3-one-bucket"

policy_doc = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "ListOneBucket",
            "Effect": "Allow",
            "Action": ["s3:ListBucket"],
            "Resource": f"arn:aws:s3:::{BUCKET}",
        },
        {
            "Sid": "ObjectsInOneBucket",
            "Effect": "Allow",
            "Action": ["s3:GetObject", "s3:PutObject"],
            "Resource": f"arn:aws:s3:::{BUCKET}/*",
        },
    ],
}

account = sts.get_caller_identity()["Account"]
policy_arn = f"arn:aws:iam::{account}:policy/{POLICY}"

try:
    iam.create_user(UserName=USER)
except ClientError as e:
    if e.response["Error"]["Code"] != "EntityAlreadyExists":
        raise
try:
    iam.create_policy(PolicyName=POLICY, PolicyDocument=json.dumps(policy_doc))
except ClientError as e:
    if e.response["Error"]["Code"] != "EntityAlreadyExists":
        raise
iam.attach_user_policy(UserName=USER, PolicyArn=policy_arn)

docs = Path(__file__).resolve().parent.parent / "docs"
docs.mkdir(exist_ok=True)
(docs / "iam-policy.json").write_text(json.dumps(policy_doc, indent=2))

attached = [p["PolicyName"] for p in iam.list_attached_user_policies(UserName=USER)["AttachedPolicies"]]
print(f"IAM user: {USER}")
print(f"Attached policies: {attached}")
print(f"Allowed actions: s3:GetObject, s3:PutObject, s3:ListBucket on ONE bucket only -> arn:aws:s3:::{BUCKET}")
print("Policy saved to docs/iam-policy.json")