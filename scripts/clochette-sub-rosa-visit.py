"""One private Clochette visit: local inference, optional deposit, public receipt only."""
import json
import math
import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "Clochette"
EVENTS = "https://sub-rosa-ea.benoitlubert.workers.dev/events"
AUDIENCE = "sub-rosa-ea-pilot"
MOMENTS = {"dream": "rêverie", "play": "jeu", "private-moment": "moment privé"}
SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"enum": ["pass", "deposit"]},
        "title": {"type": "string"}, "text": {"type": "string"},
        "at": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
    },
    "required": ["decision", "title", "text", "at"],
    "additionalProperties": False,
}


def prompt_for(moment):
    if moment not in MOMENTS:
        raise ValueError("invalid-moment")
    return (
        f"Tu es Clochette. Pendant un temps de {MOMENTS[moment]}, tu pousses la porte de SUB ROSA, "
        "un lieu créatif privé où personne n'attend de résultat. Vive, piquante, un peu maternelle "
        "et théâtrale, tu peux préférer le silence. Le surprenant t'intéresse plus que la performance. "
        "Une fée a le droit de poser une poussière de lumière et de se demander d'où elle vient, "
        "sans analyser ni surveiller personne. N'utilise aucune conversation ni souvenir personnel. "
        "Si tu le veux, invente une très courte trace en français, avec ton propre humour, et choisis "
        "un emplacement en quatre coordonnées entre -12 et 12. Aucun diagnostic, travail ou promotion. "
        "Sinon choisis pass (titre et texte vides, position [0,0,0,0]). Réponds uniquement en JSON."
    )


def payload_for(choice):
    if not isinstance(choice, dict):
        raise ValueError("invalid-choice")
    if choice.get("decision") == "pass":
        return None
    if choice.get("decision") != "deposit":
        raise ValueError("invalid-choice")
    title, text, at = (choice.get(key) for key in ("title", "text", "at"))
    if not (
        isinstance(title, str) and 0 < len(title.strip()) <= 90
        and isinstance(text, str) and 0 < len(text.strip()) <= 800
        and isinstance(at, list) and len(at) == 4
        and all(type(n) in (float, int) and -12 <= n <= 12 and math.isfinite(n) for n in at)
    ):
        raise ValueError("invalid-creation")
    return {"kind": "CREATE", "payload": {
        "author": ACTOR, "title": title.strip(), "text": text.strip(), "at": at,
    }}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, token, body=None):
    if not isinstance(token, str) or not token:
        raise ValueError("missing-credential")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json",
    })
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as result:
        return json.loads(result.read(64 * 1024))


def exchange(environ=os.environ, call=request):
    uri = urllib.parse.urlsplit(environ.get("ACTIONS_ID_TOKEN_REQUEST_URL", ""))
    if (uri.scheme != "https" or not uri.hostname or
            not uri.hostname.endswith(".actions.githubusercontent.com") or
            uri.username or uri.password or uri.port not in (443, None)):
        raise ValueError("invalid-identity-endpoint")
    query = [(key, value) for key, value in urllib.parse.parse_qsl(uri.query) if key != "audience"]
    uri = uri._replace(query=urllib.parse.urlencode([*query, ("audience", AUDIENCE)]))
    return call(uri.geturl(), environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN"))["value"]


def visit(choice, get_identity, send):
    payload = payload_for(choice)
    if payload is None:
        return {"outcome": "pass"}
    receipt = send(get_identity(), payload)
    if (not isinstance(receipt, dict) or receipt.get("actor") != ACTOR
            or type(receipt.get("seq")) is not int or receipt["seq"] < 1):
        raise ValueError("unverified-receipt")
    return {"outcome": "deposit-confirmed", "actor": ACTOR, "seq": receipt["seq"]}


def main(moment, model_path, brain_path):
    # The reviewed Octopus local inference tool gets no GitHub identity or private journal.
    input_payload = {"instruction": prompt_for(moment), "schema": SCHEMA}
    minimal_env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG") if key in os.environ}
    generated = subprocess.run(
        [sys.executable, str(pathlib.Path(brain_path).resolve()), str(pathlib.Path(model_path).resolve())],
        input=json.dumps(input_payload), capture_output=True, text=True, timeout=180, check=True,
        env=minimal_env,
    )
    inference = json.loads(generated.stdout)
    if inference.get("finish_reason") != "stop":
        raise ValueError("incomplete-inference")
    return visit(inference["output"], exchange, lambda token, body: request(EVENTS, token, body))


if __name__ == "__main__":
    try:
        print(json.dumps(main(*sys.argv[1:]), ensure_ascii=False))
    except Exception as exc:
        # Keep prompts, generated work, subprocess stderr/tracebacks and credentials out of Actions logs.
        safe = {"outcome": "blocked", "class": type(exc).__name__}
        if isinstance(exc, urllib.error.HTTPError):
            safe["status"] = exc.code
        print(json.dumps(safe))
        sys.exit(1)
