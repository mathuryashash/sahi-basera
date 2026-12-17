"""Amazon Polly voice. Kajal (neural) speaks both hi-IN and en-IN. Local mode skips audio."""
from __future__ import annotations

import hashlib
import os

VOICE_ID = "Kajal"
ENGINE = "neural"
LANG_CODES = {"hi": "hi-IN", "en": "en-IN"}
URL_EXPIRY_SECONDS = 3600


def synthesize_to_url(text: str, lang: str) -> str | None:
    """Return a URL to an mp3 of `text`, or None when not running on AWS or on any error.

    On AWS (BUCKET_NAME set and POLLY_ENABLED=1) the mp3 is cached in S3 under audio/<hash>.mp3.
    """
    if os.environ.get("POLLY_ENABLED") != "1" or not os.environ.get("BUCKET_NAME"):
        return None
    try:
        import boto3
        bucket = os.environ["BUCKET_NAME"]
        owner = os.environ["BUCKET_OWNER"]  # account id: refuse a bucket owned by anyone else
        key = "audio/" + hashlib.sha256(f"{lang}|{text}".encode()).hexdigest()[:32] + ".mp3"
        s3 = boto3.client("s3")
        try:
            s3.head_object(Bucket=bucket, Key=key, ExpectedBucketOwner=owner)
        except Exception:
            audio = boto3.client("polly").synthesize_speech(
                Text=text[:2900], OutputFormat="mp3", VoiceId=VOICE_ID, Engine=ENGINE,
                LanguageCode=LANG_CODES.get(lang, "en-IN"))["AudioStream"].read()
            s3.put_object(Bucket=bucket, Key=key, Body=audio, ContentType="audio/mpeg",
                          ExpectedBucketOwner=owner)
        return s3.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key},
                                         ExpiresIn=URL_EXPIRY_SECONDS)
    except Exception as e:
        print("polly failed:", type(e).__name__, e)
        return None
