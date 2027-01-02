"""Client for the audited d1-omni-600M systemone intent endpoint."""
from __future__ import annotations

import ipaddress
import json
import math
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from .providers import build_local_opener


DEFAULT_D1_ENDPOINT = "http://127.0.0.1:8083/v1/systemone"
DEFAULT_TIMEOUT_SECONDS = 120.0
MAX_RESPONSE_BYTES = 64 * 1024

INTENT_CRITERIA = {
    "agenda": "Gestire il calendario e i compiti: creare, spostare o consultare appuntamenti, eventi, impegni, scadenze, compiti da fare e progetti",
    "coding": "Lavorare con il computer e il terminale: comandi, script, programmi, file e cartelle, servizi da avviare o controllare",
    "matematica": "Fare calcoli numerici: operazioni, percentuali, equazioni, conversioni di unità",
    "traduzione": "Tradurre una frase o un testo da una lingua a un'altra",
    "memoria": "Ritrovare cose già scritte o dette in passato: note, documenti, conversazioni precedenti",
    "previsioni": "Stimare cosa succederà in futuro a partire da dati numerici passati",
    "chat": "Conversare, salutare, spiegare concetti o rispondere a domande di cultura generale",
}


class ClassifierError(RuntimeError):
    """Raised when the local d1 classifier is unavailable or returns invalid data."""


@dataclass(frozen=True)
class ClassifierResult:
    choice: str
    confidence: float


def _validate_loopback_endpoint(endpoint: str) -> str:
    parsed = urllib.parse.urlparse(endpoint)
    if parsed.scheme != "http" or not parsed.hostname:
        raise ValueError("d1 endpoint must be an HTTP loopback URL")
    hostname = parsed.hostname.lower()
    is_loopback = hostname == "localhost"
    try:
        is_loopback = is_loopback or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        pass
    if not is_loopback or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("d1 endpoint must use loopback without credentials, query or fragment")
    if parsed.path not in ("", "/", "/v1/systemone"):
        raise ValueError("d1 endpoint path must be /v1/systemone")
    if parsed.path in ("", "/"):
        return endpoint.rstrip("/") + "/v1/systemone"
    return endpoint.rstrip("/")


class D1Classifier:
    """Small synchronous client; tests can inject an opener without network."""

    def __init__(
        self,
        endpoint: str = DEFAULT_D1_ENDPOINT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a finite positive number")
        self.endpoint = _validate_loopback_endpoint(endpoint)
        self.timeout = timeout
        self._opener = opener if opener is not None else build_local_opener().open

    @staticmethod
    def build_payload(text: str) -> dict[str, Any]:
        if not isinstance(text, str):
            raise TypeError("classifier text must be a string")
        return {
            "state": "L'utente scrive: \"" + text[:600] + "\"",
            "questions": {
                "intent": {
                    "type": "choice",
                    "instructions": "Qual è l'intento principale della richiesta?",
                    "criteria": INTENT_CRITERIA,
                }
            },
        }

    def classify(self, text: str) -> ClassifierResult:
        payload = self.build_payload(text)
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = None
        try:
            response = self._opener(request, timeout=self.timeout)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ClassifierError("d1 response exceeds configured limit")
        except ClassifierError:
            raise
        except Exception as exc:
            raise ClassifierError("d1 classifier request failed") from exc
        finally:
            if response is not None:
                close = getattr(response, "close", None)
                if callable(close):
                    close()

        try:
            result = json.loads(raw.decode("utf-8"))
            answer = result["answers"]["intent"]
            choice = answer["choice"]
            probability = answer["probabilities"][choice]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise ClassifierError("d1 classifier returned an invalid response shape") from exc

        if not isinstance(choice, str) or not choice:
            raise ClassifierError("d1 classifier returned an invalid intent")
        if isinstance(probability, bool) or not isinstance(probability, (int, float)):
            raise ClassifierError("d1 classifier returned an invalid confidence")
        confidence = float(probability)
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ClassifierError("d1 classifier confidence is outside [0, 1]")
        return ClassifierResult(choice, confidence)
