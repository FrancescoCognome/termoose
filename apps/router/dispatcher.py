"""Composition layer for d1 routing, local backends and optional cloud delegation.

The backend lifecycle and provider transports are injected. This module owns
request-level orchestration but never starts a process or performs network I/O
except through the injected classifier/backend/cloud interfaces.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import os
import threading
import time
from typing import Any, Callable, Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .classifier import ClassifierError, ClassifierResult, D1Classifier
from .http import UpstreamResponse
from .policy import apply_tool_policy
from .routing import (
    AGENT_ROUTE,
    CLOUD_ROUTE,
    last_user_text,
    plan_route,
)


CODING_ALLOWED_TOOLS = frozenset({"developer__shell", "developer__text_editor"})
INTENT_ONLY_SHELL = frozenset({"developer__shell"})
INTENT_TOOL_RESTRICTIONS = {
    "agenda": INTENT_ONLY_SHELL,
    "matematica": INTENT_ONLY_SHELL,
}
TASK_INTENT_THRESHOLD = 0.7
CLOUD_ALLOWED_TOOLS = frozenset({"dynamic_task__create_task", "subagent__execute_task"})
CLOUD_MODEL = os.environ.get("KAI_CLOUD_MODEL", "openai/gpt-oss-120b")

CODING_SYSTEM_PROMPT = (
    "Sei un agente esecutore che lavora su un telefono Android in Termux (Linux, shell bash). "
    "Hai a disposizione gli strumenti shell e text_editor. Esegui il compito con il minor numero di passi: "
    "non ripetere comandi già eseguiti e non inventare risultati. Per contare elementi o fare calcoli usa "
    "sempre un comando (per esempio wc -l), mai a mente. Per calendario e compiti Mindwtr esiste il comando "
    "agenda: agenda cal [giorni], agenda free [giorni], agenda tasks, agenda task find|add|done|update, "
    "agenda add \"titolo\" \"AAAA-MM-GG HH:MM\" [minuti]; per i dettagli esegui agenda --help oppure "
    "agenda task add --help. Non modificare mai a mano i file di Mindwtr. Quando hai finito, rispondi in italiano "
    "riportando fedelmente l'output dei comandi, senza aggiungere dati che non hanno restituito. "
    "Se l'output è lungo (più di 40 righe) riportane solo le prime 40 e il totale."
)

CLOUD_SYSTEM_PROMPT = (
    "Sei l'interlocutore principale dell'utente in un sistema agentico che gira su un telefono Android (Termux). "
    "Non esegui direttamente comandi: per qualsiasi operazione su file, shell o sistema delega a un subagente, "
    "in due passi: prima crea il compito con dynamic_task__create_task (istruzioni precise e complete: percorsi, "
    "comandi attesi, formato del risultato; per conteggi e calcoli chiedi di usare un comando come wc -l), "
    "poi eseguilo con subagent__execute_task passando l'id restituito (non inventare mai gli id). "
    "Per calendario e compiti Mindwtr i subagenti hanno il comando agenda: agenda cal [giorni], agenda free [giorni], "
    "agenda tasks, agenda task find|add|done|update (opzioni --status inbox|next|waiting|someday|done, --due AAAA-MM-GG, "
    "--est minuti, --priority low|medium|high|urgent, --project nome, --focus), agenda add \"titolo\" \"AAAA-MM-GG HH:MM\" [minuti]. "
    "Indica ai subagenti il comando esatto da eseguire, e dopo ogni scrittura fai rileggere il risultato (agenda tasks o agenda cal) "
    "per verificarlo. Non chiedere mai di modificare a mano i file di Mindwtr. "
    "Quando ricevi l'esito, ricontrolla numeri ed elenchi (per esempio conta tu gli elementi di un elenco): "
    "se non coincidono, fai rieseguire il compito. Usa sempre execution_mode sequential e un compito alla volta, perché l'esecutore locale è uno solo. "
    "Per un conteggio chiedi solo il numero (wc -l); se serve un elenco lungo, accetta le prime 40 righe più il totale e dillo all'utente. "
    "Riferisci poi all'utente in italiano, in modo breve e fedele."
)


class LocalBackendManager(Protocol):
    def ensure(self, route: str) -> bool:
        """Ensure the selected local backend is ready."""

    def dispatch(self, route: str, payload: dict[str, Any]) -> UpstreamResponse:
        """Send a Chat Completions request to the selected local backend."""


CloudDispatcher = Callable[[dict[str, Any]], UpstreamResponse]


class CloudPIIGate(Protocol):
    """Trusted local pre-egress gate with request-scoped response restoration."""

    def prepare(
        self,
        payload: dict[str, Any],
    ) -> tuple[dict[str, Any], Callable[[UpstreamResponse], UpstreamResponse]]:
        """Return a provider-safe payload and its matching response restorer."""
        ...


def _error(status: int, code: str, message: str) -> UpstreamResponse:
    return UpstreamResponse(
        status,
        {"Content-Type": "application/json"},
        json.dumps(
            {"error": {"message": message, "type": "termoose_dispatch_error", "code": code}},
            ensure_ascii=False,
        ).encode("utf-8"),
    )


class RouterDispatcher:
    """Request-level composition root for the audited routing behavior."""

    def __init__(
        self,
        classifier: D1Classifier,
        backends: LocalBackendManager,
        *,
        cloud_enabled: bool = False,
        cloud_dispatcher: CloudDispatcher | None = None,
        cloud_model: str = CLOUD_MODEL,
        cloud_pii_gate: CloudPIIGate | None = None,
        allow_unprotected_cloud_egress: bool = False,
        ensure_classifier: Callable[[], bool] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.classifier = classifier
        self.backends = backends
        if type(allow_unprotected_cloud_egress) is not bool:
            raise ValueError("allow_unprotected_cloud_egress must be a boolean")
        if cloud_pii_gate is not None and not callable(getattr(cloud_pii_gate, "prepare", None)):
            raise ValueError("cloud_pii_gate must provide a callable prepare method")
        self.cloud_enabled = cloud_enabled
        self.cloud_dispatcher = cloud_dispatcher
        self.cloud_model = cloud_model
        self.cloud_pii_gate = cloud_pii_gate
        self.allow_unprotected_cloud_egress = allow_unprotected_cloud_egress
        self.ensure_classifier = ensure_classifier
        self.clock = clock
        self._last_agent_at: float | None = None
        self._state_lock = threading.Lock()
        self._local_lock = threading.Lock()
        # The cloud lead prompt requires one delegated task at a time. Enforce
        # that invariant in-process instead of relying on model compliance.
        self._cloud_lock = threading.Lock()
        self._intent_cache: dict[str, ClassifierResult] = {}
        self._intent_lock = threading.Lock()

    def _classify(self, text: str) -> ClassifierResult | None:
        try:
            if self.ensure_classifier is not None and not self.ensure_classifier():
                return None
            return self.classifier.classify(text)
        except Exception:
            return None

    def _classify_task_intent(self, text: str) -> ClassifierResult | None:
        # Hash the complete classifier input; a shared prefix must not reuse another intent.
        key = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
        with self._intent_lock:
            cached = self._intent_cache.get(key)
        if cached is not None:
            return cached
        result = self._classify(text)
        if result is not None:
            with self._intent_lock:
                if len(self._intent_cache) > 200:
                    self._intent_cache.clear()
                self._intent_cache[key] = result
        return result

    @staticmethod
    def _now_text(timestamp: float) -> str:
        try:
            now = dt.datetime.fromtimestamp(timestamp, ZoneInfo("Europe/Rome"))
        except (ZoneInfoNotFoundError, OSError, OverflowError, ValueError):
            now = dt.datetime.fromtimestamp(timestamp).astimezone()
        weekdays = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
        return " Data e ora attuali: " + weekdays[now.weekday()] + " " + now.strftime("%Y-%m-%d %H:%M") + " (fuso Europe/Rome)."

    def _prepare_cloud(self, payload: dict[str, Any], timestamp: float) -> dict[str, Any]:
        body = copy.deepcopy(payload)
        body["model"] = self.cloud_model
        body["tools"] = body.get("tools") or []
        apply_tool_policy(body, CLOUD_ALLOWED_TOOLS)
        messages = body.get("messages") if isinstance(body.get("messages"), list) else []
        rest = [message for message in messages if isinstance(message, dict) and message.get("role") != "system"]
        body["messages"] = [{"role": "system", "content": CLOUD_SYSTEM_PROMPT + self._now_text(timestamp)}] + rest
        if not body.get("max_tokens") and not body.get("max_completion_tokens"):
            body["max_tokens"] = 2000
        return body

    def _prepare_agenda(self, payload: dict[str, Any], text: str, timestamp: float) -> dict[str, Any]:
        body = copy.deepcopy(payload)
        try:
            now = dt.datetime.fromtimestamp(timestamp, ZoneInfo("Europe/Rome"))
        except (ZoneInfoNotFoundError, OSError, OverflowError, ValueError):
            now = dt.datetime.fromtimestamp(timestamp).astimezone()
        prompt = (
            "Current datetime: " + now.strftime("%A, %Y-%m-%dT%H:%M:00")
            + "\nExisting calendar: (none provided)\n\nConversation:\n"
            + text + "\n\nReturn the ActionPlan JSON now."
        )
        body["messages"] = [{"role": "user", "content": prompt}]
        body.pop("tools", None)
        body.pop("tool_choice", None)
        body["response_format"] = {"type": "json_object"}
        body["temperature"] = 0
        existing_max_tokens = body.get("max_tokens")
        if isinstance(existing_max_tokens, bool) or not isinstance(existing_max_tokens, int):
            existing_max_tokens = 0
        body["max_tokens"] = max(existing_max_tokens, 1500)
        return body

    def __call__(self, payload: dict[str, Any]) -> UpstreamResponse:
        if not isinstance(payload, dict):
            return _error(400, "INVALID_REQUEST", "Request body must be an object")
        body = copy.deepcopy(payload)
        messages = body.get("messages", [])
        tools = body.get("tools")
        text = last_user_text(messages)
        now = self.clock()
        with self._state_lock:
            last_agent_at = self._last_agent_at

        decision = plan_route(
            messages,
            tools,
            cloud_enabled=self.cloud_enabled,
            last_agent_at=last_agent_at,
            now=now,
        )
        if decision.reason == "classifier_unavailable":
            classified = self._classify(text)
            if classified is not None:
                decision = plan_route(
                    messages,
                    tools,
                    classifier_choice=classified.choice,
                    classifier_confidence=classified.confidence,
                    cloud_enabled=self.cloud_enabled,
                    last_agent_at=last_agent_at,
                    now=now,
                )

        if decision.agentic or decision.route == CLOUD_ROUTE:
            with self._state_lock:
                self._last_agent_at = now

        if decision.route == CLOUD_ROUTE:
            if not self.cloud_enabled or self.cloud_dispatcher is None:
                return _error(503, "CLOUD_UNAVAILABLE", "Cloud dispatcher is not configured")
            cloud_body = self._prepare_cloud(body, now)
            with self._cloud_lock:
                if self.cloud_pii_gate is None:
                    if not self.allow_unprotected_cloud_egress:
                        return _error(
                            503,
                            "PII_GATE_UNAVAILABLE",
                            "Cloud egress is blocked because no PII gate is configured",
                        )
                    return self.cloud_dispatcher(cloud_body)

                try:
                    gated_body, restore_response = self.cloud_pii_gate.prepare(cloud_body)
                    if not isinstance(gated_body, dict) or not callable(restore_response):
                        raise TypeError("PII gate returned an invalid result")
                except Exception:
                    return _error(503, "PII_GATE_FAILED", "Cloud PII gate failed; request was not sent")

                upstream = self.cloud_dispatcher(gated_body)
                try:
                    restored = restore_response(upstream)
                    if not isinstance(restored, UpstreamResponse):
                        raise TypeError("PII response restorer returned an invalid response")
                except Exception:
                    return _error(502, "PII_RESTORE_FAILED", "Cloud response could not be safely restored")
                return restored

        if decision.route == "agenda":
            body = self._prepare_agenda(body, text, now)
        elif decision.route == AGENT_ROUTE and body.get("tools"):
            intent_allowlist = None
            if decision.agentic and not decision.main_agent:
                task_intent = self._classify_task_intent(text)
                if (
                    task_intent is not None
                    and task_intent.confidence >= TASK_INTENT_THRESHOLD
                    and task_intent.choice in INTENT_TOOL_RESTRICTIONS
                ):
                    intent_allowlist = INTENT_TOOL_RESTRICTIONS[task_intent.choice]
            apply_tool_policy(body, CODING_ALLOWED_TOOLS, intent_allowlist)
            rest = [message for message in body.get("messages", []) if isinstance(message, dict) and message.get("role") != "system"]
            body["messages"] = [{"role": "system", "content": CODING_SYSTEM_PROMPT}] + rest

        if decision.reason in {"utility_prefix", "agent_sticky_window"}:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        if not body.get("max_tokens") and not body.get("max_completion_tokens"):
            body["max_tokens"] = 200 if decision.utility else 2048

        route = decision.route
        with self._local_lock:
            if not self.backends.ensure(route):
                if route != "chat" and not decision.agentic:
                    route = "chat"
                    if not self.backends.ensure(route):
                        return _error(503, "BACKEND_UNAVAILABLE", "No local backend is available")
                    # Discard route-specific transformations (notably the agenda
                    # ActionPlan wrapper) when falling back to the general chat backend.
                    body = copy.deepcopy(payload)
                    if decision.reason in {"utility_prefix", "agent_sticky_window"}:
                        body["chat_template_kwargs"] = {"enable_thinking": False}
                    if not body.get("max_tokens") and not body.get("max_completion_tokens"):
                        body["max_tokens"] = 200 if decision.utility else 2048
                else:
                    return _error(503, "BACKEND_UNAVAILABLE", "Selected local backend is unavailable")
            return self.backends.dispatch(route, body)
