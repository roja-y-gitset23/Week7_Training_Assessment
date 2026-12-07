import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

import boto3  # noqa: E402  (must import after load_dotenv so AWS_ENDPOINT_URL is picked up)
from botocore.config import Config  # noqa: E402

REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
BUCKET = os.environ["S3_BUCKET"]
LOG_GROUP = "/week7/api"


def client(service: str):
    config = Config(signature_version="s3v4", s3={"addressing_style": "path"}) if service == "s3" else None
    return boto3.client(service, region_name=REGION, config=config)