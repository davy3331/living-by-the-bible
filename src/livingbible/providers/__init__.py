"""Model-provider adapter. The default provider is offline and sends nothing anywhere (NS-7).

An external provider may only write a short plain-language summary of claims that were
already verified. It refers to evidence by claim ID and its text is labeled AI INFERENCE.
"""

import json

DATA_NOTICE = (
    "DATA TRANSMISSION NOTICE: You authorized the external provider '{name}' with --allow-external. The text of "
    "your case and the verified claims of this analysis are now being sent to {destination}. To prevent this in the "
    "future, do not use --allow-external. The offline mode sends nothing."
)


class ProviderError(RuntimeError):
    """A clean, user-facing provider failure. `sent` tells whether data may have left the computer."""

    def __init__(self, message, *, sent=True):
        super().__init__(message)
        self.sent = sent


class OfflineProvider:
    name = "offline"
    external = False

    def summarize(self, case_text, result):
        return None


class AnthropicProvider:
    """Optional provider that uses the official Anthropic Python SDK (pip install anthropic).

    Credentials come from the SDK's normal resolution order (ANTHROPIC_API_KEY or an
    `ant auth login` profile). This provider is not exercised by the offline test suite.
    """

    name = "anthropic"
    external = True
    destination = "the Anthropic API (api.anthropic.com)"
    model = "claude-opus-5-5"

    def __init__(self, model=None):
        self.model = model or self.model
        self.answered_by = None  # The model that wrote the summary. A server-side fallback can change it.
        self.fallback_used = False

    def build_request(self, case_text, result):
        claims = [{"id": c["id"], "label": c["label"], "text": c["text"]} for c in result["claims"]]
        system = (
            "You write a short, plain-English summary (at most 200 words) of a moral-deliberation analysis. Use only "
            "the claims provided. Refer to evidence only by claim ID in square brackets, for example [C3]. "
            "Do not write any Bible reference, book name, chapter or verse number, document name, or paragraph number. "
            "Do not state what a source says. Do not add facts or speak for God. Leave the decision to the user's "
            "conscience and avoid commands. Use simple, direct sentences without idioms.")
        return {
            "model": self.model,
            "max_tokens": 16000,
            "output_config": {"effort": "medium"},
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
            "system": system,
            "messages": [{"role": "user", "content": json.dumps({"case": case_text, "claims": claims},
                                                               ensure_ascii=False)}],
        }

    def summarize(self, case_text, result):
        try:
            import anthropic  # Optional extra, imported only after explicit opt-in.
        except ModuleNotFoundError as exc:
            raise ProviderError("The 'anthropic' package is not installed. Install it with "
                                "'pip install anthropic' to use this provider.", sent=False) from exc

        request = self.build_request(case_text, result)
        client = anthropic.Anthropic()
        try:
            response = client.beta.messages.create(**request)
        except anthropic.APIConnectionError as exc:
            raise ProviderError("The Anthropic API could not be reached.", sent=False) from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"The Anthropic API returned an error (status {exc.status_code}).") from exc
        self.answered_by = getattr(response, "model", None) or self.model
        iterations = getattr(getattr(response, "usage", None), "iterations", None) or []
        self.fallback_used = any(getattr(entry, "type", None) == "fallback_message" for entry in iterations)
        if response.stop_reason == "refusal":
            return None
        text = "".join(block.text for block in response.content if block.type == "text").strip()
        return text or None


PROVIDERS = {"offline": OfflineProvider, "anthropic": AnthropicProvider}


def get_provider(name, *, allow_external=False, model=None, preview=False):
    """Return a provider for offline use, a local preview, or an explicitly authorized call."""
    if name not in PROVIDERS:
        raise ValueError(f"Unknown provider {name!r}. Choose one of: {', '.join(PROVIDERS)}.")
    provider_class = PROVIDERS[name]
    if provider_class.external and not (allow_external or preview):
        raise PermissionError(
            f"The provider {name!r} sends data outside this computer. Add --allow-external to confirm that you "
            "accept this. The default provider 'offline' sends nothing.")
    return provider_class(model) if provider_class.external else provider_class()


def notice(provider):
    return DATA_NOTICE.format(name=provider.name, destination=provider.destination) if provider.external else None
