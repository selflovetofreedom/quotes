"""Post the next unposted image from queue.csv to Instagram."""
import csv
import os
import sys
import time

import requests

IG_ID = os.environ["IG_USER_ID"]
TOKEN = os.environ["IG_ACCESS_TOKEN"]
API = "https://graph.facebook.com/v26.0"
BASE_URL = "https://selflovetofreedom.github.io/quotes/images/"
QUEUE = "queue.csv"
LOW_QUEUE_WARNING = 7


def load():
    with open(QUEUE, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def save(fieldnames, rows):
    with open(QUEUE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def image_url(name):
    name = name.strip()
    return name if name.startswith("http") else BASE_URL + name


def check_image(url):
    r = requests.head(url, allow_redirects=True, timeout=20)
    ctype = r.headers.get("Content-Type", "")
    if r.status_code != 200 or "image/jpeg" not in ctype:
        sys.exit(f"Image not reachable as JPEG: {url} (status {r.status_code}, type {ctype})")


def api_call(method, url, **kwargs):
    r = requests.request(method, url, timeout=60, **kwargs)
    if not r.ok:
        sys.exit(f"Instagram API error {r.status_code}: {r.text}")
    return r.json()


def publish(url, caption):
    container = api_call("POST", f"{API}/{IG_ID}/media", data={
        "image_url": url, "caption": caption, "access_token": TOKEN})["id"]

    for _ in range(20):
        status = api_call("GET", f"{API}/{container}", params={
            "fields": "status_code", "access_token": TOKEN}).get("status_code")
        print(f"Container status: {status}")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram rejected the image (status {status}).")
        time.sleep(4)
    else:
        sys.exit("Timed out waiting for Instagram to process the image.")

    return api_call("POST", f"{API}/{IG_ID}/media_publish", data={
        "creation_id": container, "access_token": TOKEN})["id"]


def main():
    fieldnames, rows = load()
    row = next((r for r in rows if r.get("posted", "0").strip() != "1"), None)
    if row is None:
        sys.exit("Queue is empty. Add more images to queue.csv.")

    url = image_url(row["image"])
    print(f"Posting {row['image']} -> {url}")
    check_image(url)

    post_id = publish(url, row["caption"].replace("\r\n", "\n"))
    print(f"Published. Post id: {post_id}")

    # Only mark as posted after a successful publish
    row["posted"] = "1"
    row["posted_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()) + " UTC"
    save(fieldnames, rows)

    remaining = sum(1 for r in rows if r.get("posted", "0").strip() != "1")
    print(f"{remaining} image(s) left in the queue.")
    if remaining <= LOW_QUEUE_WARNING:
        print(f"::warning::Only {remaining} image(s) left in the queue. Add more soon!")


if __name__ == "__main__":
    main()
