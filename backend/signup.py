"""openmib.org access-request endpoint.

Lambda served at openmib.org/api/signup through CloudFront. Takes the form POST from index.html,
stores one item per email in DynamoDB, then redirects to the thanks page.
No IP address or user agent is stored.
"""
import base64
import os
import re
import time
from urllib.parse import parse_qs

import boto3

TABLE = os.environ.get("TABLE", "openmib-signups")
SITE = os.environ.get("SITE", "")  # empty = same-origin relative redirects
INTERESTS = {"follow", "test", "code", "reverse", "docs"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_BODY = 8000

table = boto3.resource("dynamodb").Table(TABLE)


def redirect(path):
    return {"statusCode": 303, "headers": {"Location": SITE + path, "Cache-Control": "no-store"}, "body": ""}


def text(status, message):
    return {"statusCode": status, "headers": {"Content-Type": "text/plain; charset=utf-8"}, "body": message}


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    if method != "POST":
        return redirect("/#join")

    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8", "replace")
    if len(body) > MAX_BODY:
        return text(413, "That submission is too large.")

    form = parse_qs(body, keep_blank_values=False)

    def one(name, limit):
        return (form.get(name, [""])[0]).strip()[:limit]

    # Honeypot: bots fill it, people never see it. Pretend it worked.
    if one("_gotcha", 10):
        return redirect("/thanks.html")

    email = one("email", 254).lower()
    if not EMAIL.match(email):
        return text(400, "That email address doesn't look right. Go back and try again.")

    item = {"email": email, "ts": int(time.time())}
    vehicle = one("vehicle", 120)
    note = one("note", 1000)
    interests = sorted({v for v in form.get("interest", []) if v in INTERESTS})
    if vehicle:
        item["vehicle"] = vehicle
    if note:
        item["note"] = note
    if interests:
        item["interests"] = interests

    table.put_item(Item=item)
    return redirect("/thanks.html")
