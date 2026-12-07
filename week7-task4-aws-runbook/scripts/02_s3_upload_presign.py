from pathlib import Path

import requests
from botocore.exceptions import ClientError

from common import BUCKET, REGION, client

s3 = client("s3")
KEY = "docs/report.txt"
FILE = Path(__file__).resolve().parent.parent / "sample_docs" / "report.txt"

try:
    if REGION == "us-east-1":
        s3.create_bucket(Bucket=BUCKET)
    else:
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
except ClientError as e:
    if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
        raise

s3.put_public_access_block(
    Bucket=BUCKET,
    PublicAccessBlockConfiguration={
        "BlockPublicAcls": True,
        "IgnorePublicAcls": True,
        "BlockPublicPolicy": True,
        "RestrictPublicBuckets": True,
    },
)
block = s3.get_public_access_block(Bucket=BUCKET)["PublicAccessBlockConfiguration"]
print(f"Bucket {BUCKET} is private: all public access blocked = {all(block.values())}")

s3.upload_file(str(FILE), BUCKET, KEY)
print(f"Uploaded {KEY}")

url = s3.generate_presigned_url(
    "get_object", Params={"Bucket": BUCKET, "Key": KEY}, ExpiresIn=600  # 10 minutes
)
print("Presigned URL (valid 10 minutes = 600 seconds):")
print(url)

resp = requests.get(url, timeout=10)
print(f"Download with presigned URL -> {resp.status_code} | content: {resp.text.strip()}")