#!/usr/bin/env python3
"""One-time Pinterest login for the GitHub posting workflow.

Run on your own computer once Pinterest has approved your app:
    python3 scripts/get_token.py
It opens Pinterest's permission page, you click "Give access", paste back the code shown
on https://sageplanstudio.github.io/oauth.html, and it saves PINTEREST_APP_ID,
PINTEREST_APP_SECRET and PINTEREST_REFRESH_TOKEN as secrets of the GitHub repo (needs the
GitHub CLI, logged in). Tokens are never printed. Standard library only.
"""
import base64
import getpass
import json
import secrets
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

REPO = "sageplanstudio/sageplanstudio.github.io"
REDIRECT_URI = "https://sageplanstudio.github.io/oauth.html"
SCOPES = "boards:read,pins:read,pins:write,user_accounts:read"  # last one: stats for the monthly report


def main():
    if not shutil.which("gh"):
        sys.exit("Install the GitHub CLI (gh) and run `gh auth login` first.")
    print("Find these at developers.pinterest.com > My apps > your app.")
    print(f"Your app's redirect URI list must include exactly: {REDIRECT_URI}\n")
    app_id = input("App ID: ").strip()
    app_secret = getpass.getpass("App secret (hidden): ").strip()

    state = secrets.token_urlsafe(12)
    url = "https://www.pinterest.com/oauth/?" + urllib.parse.urlencode({
        "client_id": app_id, "redirect_uri": REDIRECT_URI, "response_type": "code",
        "scope": SCOPES, "state": state})
    print("\nOpening Pinterest. Log in as Sage & Plan Studio and click 'Give access'.")
    print(f"If no browser opens, visit:\n{url}\n")
    webbrowser.open(url)
    code = input("Paste the code shown on the page: ").strip()

    basic = base64.b64encode(f"{app_id}:{app_secret}".encode()).decode()
    req = urllib.request.Request(
        "https://api.pinterest.com/v5/oauth/token", method="POST",
        data=urllib.parse.urlencode({"grant_type": "authorization_code", "code": code,
                                     "redirect_uri": REDIRECT_URI,
                                     "continuous_refresh": "true"}).encode(),
        headers={"Authorization": f"Basic {basic}",
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as err:
        sys.exit(f"Pinterest refused the code ({err.code}): {err.read().decode()[:300]}\n"
                 "Codes expire quickly and work once: run the script again.")
    if "refresh_token" not in data:
        sys.exit("Pinterest didn't return a refresh token. Check the app's settings.")

    for name, value in (("PINTEREST_APP_ID", app_id), ("PINTEREST_APP_SECRET", app_secret),
                        ("PINTEREST_REFRESH_TOKEN", data["refresh_token"])):
        res = subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                             input=value, text=True, capture_output=True)
        if res.returncode != 0:
            sys.exit(f"Saving {name} failed: {res.stderr.strip()}")
        print(f"Saved secret {name}")
    print(f"\nDone. Scopes granted: {data.get('scope', '?')}")
    days = data.get("refresh_token_expires_in")
    if days:
        print(f"The login stays valid for {int(days) // 86400} days and renews itself on every post.")


if __name__ == "__main__":
    main()
