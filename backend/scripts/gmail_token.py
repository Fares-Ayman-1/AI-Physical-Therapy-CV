"""Get the Gmail API refresh token the app sends e-mail with (EMAIL_BACKEND=gmail). Run it once, on your own
computer, in a terminal:

    python scripts/gmail_token.py

It asks for the OAuth client ID and secret (Google Cloud: an OAuth client of type "Desktop app"), opens Google's
sign-in page in your browser, and asks you to allow "send email on your behalf" (the gmail.send scope only: the
app can send, never read your mail). Google then hands the answer back to this script on 127.0.0.1, and it prints
the three values for Railway. Nothing is saved to disk. With --railway it sets them on the Railway service "web"
directly (the Railway CLI must be signed in and linked to the project), so you never copy them by hand.
"""
import base64
import getpass
import hashlib
import http.server
import json
import secrets
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/gmail.send"


def _wait_for_code(state: str) -> tuple[str, int, http.server.HTTPServer]:
    result: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (the method name is fixed by http.server)
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ok = query.get("state", [""])[0] == state and "code" in query
            if ok:
                result["code"] = query["code"][0]
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal." if ok
                             else b"Something went wrong. Run the script again.")

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    return result, server.server_address[1], server


def main() -> None:
    client_id = input("OAuth client ID: ").strip()
    client_secret = getpass.getpass("OAuth client secret (hidden): ").strip()
    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    result, port, server = _wait_for_code(state)
    redirect = f"http://127.0.0.1:{port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    print("\nOpening Google's sign-in page. If it does not open, paste this address into your browser:\n" + url)
    webbrowser.open(url)
    while "code" not in result:
        server.handle_request()
    server.server_close()

    form = urllib.parse.urlencode({"code": result["code"], "client_id": client_id, "client_secret": client_secret,
                                   "redirect_uri": redirect, "grant_type": "authorization_code",
                                   "code_verifier": verifier}).encode()
    with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=form), timeout=20) as r:
        answer = json.loads(r.read())
    refresh = answer.get("refresh_token")
    if not refresh:
        sys.exit("Google sent no refresh token. Remove the app's access at myaccount.google.com/permissions, "
                 "then run the script again.")

    values = {"GMAIL_CLIENT_ID": client_id, "GMAIL_CLIENT_SECRET": client_secret, "GMAIL_REFRESH_TOKEN": refresh}
    if "--railway" in sys.argv and _set_on_railway(values):
        print("\nSet on the Railway service web: " + ", ".join(values))
        return
    # Without --railway, or when Railway could not be reached: show the values, so the sign-in is never wasted.
    print("\nAdd these three variables to the Railway service web (Variables > New variable). Keep them secret:")
    for name, value in values.items():
        print(f"{name}={value}")


def _set_on_railway(values: dict[str, str]) -> bool:
    """Each value goes to the Railway CLI through stdin, never on a command line; three tries each, because a
    dropped connection must not lose a token that took a browser sign-in to get."""
    railway = shutil.which("railway")  # railway.cmd when the CLI came from npm on Windows
    if railway is None:
        print("\nThe Railway CLI was not found.")
        return False
    for name, value in values.items():
        for attempt in range(1, 4):
            done = subprocess.run([railway, "variables", "--service", "web", "--skip-deploys", "--set-from-stdin",
                                   name], input=value, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            if done.returncode == 0:
                break
            reason = (done.stderr.strip().splitlines() or ["no answer"])[0]
            print(f"Railway did not take {name} (try {attempt} of 3): {reason}")
            time.sleep(3)
        else:
            print("\nCould not reach Railway.")
            return False
    return True


if __name__ == "__main__":
    main()
