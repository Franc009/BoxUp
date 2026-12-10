import secrets
import string

from flask import Flask, render_template, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.utils import secure_filename

import storage

MAX_MB = 200
CODE_LENGTH = 6
# Sin 0/O ni 1/I para que el código sea fácil de escribir en el celular
ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1I")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024

# Cuenta intentos por IP para que no puedan adivinar códigos
limiter = Limiter(get_remote_address, app=app, storage_uri="memory://")


@app.context_processor
def show_storage():
    # Shown in the page footer, so the demo can prove where files are stored
    return {"storage_mode": storage.mode()}


def new_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/upload")
@limiter.limit("5 per minute; 30 per day")
def upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return render_template("index.html", error="Choose a file before uploading.")

    filename = secure_filename(f.filename) or "archivo"
    code = new_code()
    storage.save_file(f, code, filename)
    return render_template("index.html", code=code, filename=filename)


@app.get("/download")
@limiter.limit("10 per minute; 100 per day")
def download():
    code = request.args.get("code", "").strip().upper()
    if len(code) != CODE_LENGTH or any(c not in ALPHABET for c in code):
        return render_template("index.html", error="The code must have 6 characters.")

    key = storage.find_file(code)
    if key is None:
        return render_template("index.html", error=f"No file found with code {code}.")

    return storage.send(key)


@app.errorhandler(413)
def too_big(_):
    return render_template("index.html", error=f"The file is bigger than {MAX_MB} MB."), 413


@app.errorhandler(429)
def too_many(_):
    return render_template(
        "index.html", error="Too many attempts. Wait a minute and try again."
    ), 429


if __name__ == "__main__":
    print(f"BoxUP running. Storage: {storage.mode()}")
    app.run(host="0.0.0.0", port=5000)
