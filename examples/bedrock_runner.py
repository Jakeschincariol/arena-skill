#!/usr/bin/env python3
"""A runner for run_models.py that calls Amazon Bedrock. Needs boto3 and AWS credentials.

ARENA_MODEL is a Bedrock model id or inference profile id. Region and credentials come
from the usual AWS settings (AWS_PROFILE, AWS_REGION).
"""
import os
import sys

import boto3
from botocore.config import Config

client = boto3.client("bedrock-runtime", config=Config(read_timeout=880, retries={"max_attempts": 4, "mode": "adaptive"}))
reply = client.converse(
    modelId=os.environ["ARENA_MODEL"],
    messages=[{"role": "user", "content": [{"text": sys.stdin.read()}]}],
    inferenceConfig={"maxTokens": 16000},
)
if reply["stopReason"] != "end_turn":
    sys.exit("stopped early: %s" % reply["stopReason"])
print("".join(block.get("text", "") for block in reply["output"]["message"]["content"]))
usage = reply["usage"]
print("tokens in=%d out=%d" % (usage["inputTokens"], usage["outputTokens"]), file=sys.stderr)
