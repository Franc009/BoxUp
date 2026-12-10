"""Where files are stored.

- If BUCKET_NAME is set  -> files go to Amazon S3 (the real AWS version).
- If BUCKET_NAME is empty -> files go to the local "local_uploads" folder
  (for testing and the demo without AWS).

app.py only calls save_file(), find_file() and send(), so it works the same
way in both modes.
"""
import os

from flask import redirect, send_file

BUCKET = os.environ.get("BUCKET_NAME")
USE_S3 = bool(BUCKET)
LOCAL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_uploads")

if USE_S3:
    import boto3
    from botocore.config import Config

    REGION = os.environ.get("AWS_REGION", "us-east-1")
    s3 = boto3.client(
        "s3",
        region_name=REGION,
        # Regional endpoint + SigV4 so pre-signed links work in any region,
        # even right after the bucket is created
        endpoint_url=f"https://s3.{REGION}.amazonaws.com",
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def mode():
    return "Amazon S3" if USE_S3 else "local folder"


def save_file(fileobj, code, filename):
    # Same path in both modes: uploads/<CODE>/<filename>
    if USE_S3:
        s3.upload_fileobj(fileobj, BUCKET, f"uploads/{code}/{filename}")
    else:
        folder = os.path.join(LOCAL_DIR, code)
        os.makedirs(folder, exist_ok=True)
        fileobj.save(os.path.join(folder, filename))


def find_file(code):
    """Return the file's key (S3) or path (local), or None if the code doesn't exist."""
    if USE_S3:
        resp = s3.list_objects_v2(Bucket=BUCKET, Prefix=f"uploads/{code}/", MaxKeys=1)
        if resp.get("KeyCount", 0) == 0:
            return None
        return resp["Contents"][0]["Key"]
    folder = os.path.join(LOCAL_DIR, code)
    if not os.path.isdir(folder):
        return None
    files = os.listdir(folder)
    return os.path.join(folder, files[0]) if files else None


def send(key):
    """Send the file to the browser."""
    if USE_S3:
        # Temporary link (5 min) straight to S3; the bucket stays private
        filename = key.split("/")[-1]
        url = s3.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": BUCKET,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=300,
        )
        return redirect(url)
    return send_file(key, as_attachment=True)
