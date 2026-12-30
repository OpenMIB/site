"""openmib.org access-request endpoint.

Lambda served at openmib.org/api/signup through CloudFront. Takes the form POST from index.html,
stores one item per email in DynamoDB, posts a notification to a Discord webhook, then
redirects to the thanks page.
No IP address or user agent is stored.
"""
import base64
import json
import os
import re
import time
import urllib.request
from urllib.parse import parse_qs

import boto3

TABLE = os.environ.get("TABLE", "openmib-signups")
SITE = os.environ.get("SITE", "")  # empty = same-origin relative redirects
WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "")  # secret; empty = no notification
INTERESTS = {"follow", "test", "code", "reverse", "docs"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
GITHUB = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
GITHUB_PREFIX = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/", re.I)
MAX_BODY = 8000

table = boto3.resource("dynamodb").Table(TABLE)


def github_user(raw):
    """Accepts a username, @username or a profile URL; returns the username or ''."""
    name = GITHUB_PREFIX.sub("", raw.strip()).lstrip("@").split("/")[0]
    return name if GITHUB.match(name) else ""


def notify(item):
    if not WEBHOOK:
        return
    lines = ["**New OpenMIB access request**", "Email: " + item["email"]]
    if "github" in item:
        lines.append("GitHub: <https://github.com/" + item["github"] + ">")
    if "vehicle" in item:
        lines.append("Car: " + item["vehicle"])
    if "interests" in item:
        lines.append("Wants to: " + ", ".join(item["interests"]))
    if "note" in item:
        lines.append("> " + item["note"].replace("\n", "\n> "))
    # allowed_mentions is empty so submitted text can never ping @everyone or a role.
    payload = {"content": "\n".join(lines)[:1900], "allowed_mentions": {"parse": []}}
    request = urllib.request.Request(
        WEBHOOK,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "openmib-signup/1 (+https://openmib.org)"},
    )
    try:
        urllib.request.urlopen(request, timeout=3).close()
    except Exception as err:  # a failed notification must not lose the signup
        print("notify failed:", type(err).__name__)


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
    github = github_user(one("github", 100))
    vehicle = one("vehicle", 120)
    note = one("note", 1000)
    interests = sorted({v for v in form.get("interest", []) if v in INTERESTS})
    if github:
        item["github"] = github
    if vehicle:
        item["vehicle"] = vehicle
    if note:
        item["note"] = note
    if interests:
        item["interests"] = interests

    table.put_item(Item=item)
    notify(item)
    return redirect("/thanks.html")
