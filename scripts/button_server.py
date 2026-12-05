"""The board's client for a repo's button server: its own dev tools, on this machine (board/CONTRACT.md).

Everything the board sends a button server goes through here, so the rules that keep it on the machine are in one place.
"""

import http.client
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from feature_files import ApiError

LIST_TIMEOUT = 3
PRESS_TIMEOUT = 120
MAX_ANSWER = 1_000_000
OUTPUT_LINES = 200
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
INPUT_TYPES = {"choice", "number", "text", "datetime"}


def local_url(url, setting):
    """The URL, if it is plain http to this machine. A login part (`localhost@elsewhere`) or a bad port is refused."""
    refused = ApiError(500, "bad-server-url", f"actions.json's server {setting} must be an http://localhost URL.")
    if not isinstance(url, str):
        raise refused
    try:
        parts = urlsplit(url)
        host = parts.hostname
        parts.port
    except ValueError:
        raise refused
    if parts.scheme.lower() != "http" or "@" in parts.netloc or host not in LOCAL_HOSTS:
        raise refused
    return url.rstrip("/")


def configured(settings):
    """actions.json's `server`, checked: `{ url, status, start }`, or None when there is none."""
    if not settings:
        return None
    if not isinstance(settings, dict):
        raise ApiError(500, "bad-server", "actions.json's server must be an object with a url.")
    status = settings.get("status")
    return {"url": local_url(settings.get("url"), "url"),
            "status": local_url(status, "status") if status else None,
            "start": str(settings.get("start") or "")}


class NoRedirects(HTTPRedirectHandler):
    """A redirect could send the request off this machine, so none is followed."""

    def redirect_request(self, *args, **kwargs):
        return None


# No proxy: one set for the machine would be sent every button press, and can't reach this machine's localhost anyway.
OPENER = build_opener(ProxyHandler({}), NoRedirects)


def call(url, body=None, timeout=PRESS_TIMEOUT):
    """GET, or POST `body` as JSON. Answers (status, parsed JSON or None); status 0 when nothing answered."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(url, data=data, method="GET" if body is None else "POST",
                      headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with OPENER.open(request, timeout=timeout) as response:
            status, raw = response.status, response.read(MAX_ANSWER + 1)
    except HTTPError as error:
        status, raw = error.code, error.read(MAX_ANSWER + 1)
    except (URLError, OSError, ValueError, http.client.HTTPException):
        return 0, None
    if len(raw) > MAX_ANSWER:
        return 502, {"message": "The app that serves the buttons answered with over 1 MB."}
    try:
        return status, json.loads(raw.decode("utf-8-sig")) if raw else None
    except ValueError:
        return status, None


def clean_input(item):
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        return None
    kind = item.get("type") if item.get("type") in INPUT_TYPES else "text"
    options = [{"value": option.get("value"), "label": str(option.get("label", option.get("value")))}
               for option in item.get("options") or [] if isinstance(option, dict) and "value" in option]
    return {"id": item["id"], "label": str(item.get("label") or item["id"]), "type": kind, "options": options}


def buttons(server):
    """The server's buttons, and whether it answered."""
    status, listed = call(server["url"], timeout=LIST_TIMEOUT)
    if status != 200 or not isinstance(listed, list):
        return [], False
    found = []
    for item in listed:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        inputs = [clean_input(entry) for entry in item.get("inputs") or []]
        found.append({"id": item["id"], "label": str(item.get("label") or item["id"]), "tab": "tests",
                      "confirm": item.get("confirm"), "inputs": [entry for entry in inputs if entry],
                      "source": "server"})
    return found, True


def state(server):
    """What the server says about the app now: `{ items: [{ label, value }], buttons: [id], reachable }`."""
    status, content = call(server["status"], timeout=LIST_TIMEOUT)
    if status != 200 or not isinstance(content, dict):
        return {"items": [], "buttons": [], "reachable": False}
    items = [{"label": str(item.get("label", "")), "value": str(item.get("value", ""))}
             for item in content.get("items") or [] if isinstance(item, dict)]
    named = [button for button in content.get("buttons") or [] if isinstance(button, str)]
    return {"items": items, "buttons": named, "reachable": True}


def press(server, button_id, inputs):
    """Posts the inputs to the button. Answers `{ exitCode, output }`, as a command does."""
    status, answer = call(server["url"] + "/" + quote(button_id, safe=""), inputs)
    if status == 0:
        raise ApiError(502, "server-unreachable", "The app that serves the buttons didn't answer. Is it running?")
    answer = answer if isinstance(answer, dict) else {}
    if 200 <= status < 300:
        changes = [str(line) for line in answer.get("changes") or []]
        return {"exitCode": 0, "output": "\n".join(changes[-OUTPUT_LINES:])}
    return {"exitCode": 1, "output": str(answer.get("message") or f"The app that serves the buttons answered {status}.")}
