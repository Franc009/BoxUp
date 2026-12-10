# BoxUP

BoxUP is a simple file-sharing web app. You upload a file on one device, get a 6-character code, and type that code on another device to download the file. There's no account and no login.

**Stack:** Python, Flask, Gunicorn, boto3, HTML/CSS
**AWS services:** Amazon EC2 (runs the app), Amazon S3 (stores the files), IAM role (gives EC2 access to S3)

## How it works

```
Browser  --HTTP-->  EC2 (Flask + Gunicorn)  --boto3-->  S3 bucket (private)
   ^                                                        |
   +------ download via pre-signed URL (expires in 5 min) --+
```

- **Upload:** the app generates a code (for example `K7PX3M`) and saves the file in S3 as `uploads/<CODE>/<filename>`.
- **Download:** the app looks in S3 for a key that starts with `uploads/<CODE>/` and redirects the browser to a temporary pre-signed URL.
- **No database:** the code is part of the S3 path, so S3 handles both storage and lookup.

## Security

- The S3 bucket is private, with all public access blocked.
- EC2 uses an IAM role, so there are no access keys in the code.
- Rate limiting allows 10 download attempts per minute per IP and 5 uploads per minute.
- Uploads are limited to 200 MB, and file names are sanitized with `secure_filename`.
- Codes leave out characters that look alike (0/O, 1/I).

## Project structure

```
app.py               Flask routes, code generator, rate limits
storage.py           All S3 logic (uses a local folder when BUCKET_NAME is not set)
templates/index.html The page
static/style.css     Styles
requirements.txt     Python dependencies
setup.sh             EC2 deployment script (Ubuntu 24.04)
```

## Deploy on AWS

Use the same region for the bucket, the EC2 instance and setup.sh (for example us-east-1 or us-west-2).

### 1. Create the S3 bucket
S3 → Create bucket → choose a unique name (for example `boxup-yourname-1234`) → keep **Block all public access** on → Create.

*Optional:* in the bucket, go to Management → Create lifecycle rule → prefix `uploads/` → Expire current versions after **1 day**.

### 2. Create the IAM policy and role
IAM → Policies → Create policy → JSON (replace `YOUR-BUCKET`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:PutObject", "s3:GetObject"], "Resource": "arn:aws:s3:::YOUR-BUCKET/*"},
    {"Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::YOUR-BUCKET"}
  ]
}
```

Name it `BoxUP-S3-Access`. Then go to IAM → Roles → Create role → AWS service → **EC2**, attach `BoxUP-S3-Access`, and name the role `BoxUP-EC2-Role`.

### 3. Launch the EC2 instance
EC2 → Launch instance:
- **AMI:** Ubuntu Server 24.04 LTS
- **Instance type:** t3.micro (or t2.micro), free tier eligible
- **Key pair:** create one, or use EC2 Instance Connect
- **Security group inbound rules:**
  - SSH, port 22, source **My IP**
  - Custom TCP, port **5000**, source Anywhere (0.0.0.0/0)
- **Advanced details → IAM instance profile:** `BoxUP-EC2-Role`

### 4. Install and start the app
Connect to the instance (EC2 → Connect → EC2 Instance Connect) and run:

```bash
git clone https://github.com/<your-user>/boxup.git
cd boxup
bash setup.sh YOUR-BUCKET us-east-1
```

`setup.sh` installs Python, creates a virtual environment, installs the dependencies, and runs the app as a `systemd` service with Gunicorn. The service restarts on its own after a reboot.

Open `http://<EC2-public-IP>:5000`. The footer should say **Storage: Amazon S3**. Make sure the address starts with `http://`, not `https://`.

### Useful commands
```bash
sudo systemctl status boxup      # is it running?
sudo journalctl -u boxup -n 50   # logs
sudo systemctl restart boxup     # restart after changes
```

## Run locally (without AWS)

If `BUCKET_NAME` is not set, files are saved in a local `local_uploads/` folder.

```bash
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000`.

## Clean up (avoid charges)

Terminate the EC2 instance, empty and delete the S3 bucket, and delete the IAM role and policy.
