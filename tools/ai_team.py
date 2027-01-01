#!/usr/bin/env python3
"""Gemini-primary, OpenAI-backup multi-model editorial team for Fact.xGalaxy.

Configure API keys as environment variables / GitHub Actions secrets.
No key is required for the existing offline renderer.
Meta Llama is accessed through an OpenAI-compatible hosted endpoint.
Gemini credentials are checked using the FACTXGALAXY_GEMINI_KEY secret first.
"""
import argparse
import json
import os
import urllib.request
import urllib.error
import urllib.parse
import time
from pathlib import Path


def post(url, headers, payload):
    data = json.dumps(payload).encode("utf-8")
    for attempt in range(3):
        req = urllib.request.Request(
            url, data=data,
            headers={**headers, "Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(detail)
                detail = parsed.get("error", {}).get("message", detail)
            except (ValueError, AttributeError):
                pass
            if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                delay = 2 ** (attempt + 1)
                print(f"Transient provider HTTP {exc.code}; retrying in {delay}s.")
                time.sleep(delay)
                continue
            reason = getattr(exc, "reason", "request failed")
            raise RuntimeError(
                f"HTTP {exc.code} ({reason}): {detail[:1200] or 'Provider returned no error body.'}"
            ) from None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 2:
                delay = 2 ** (attempt + 1)
                print(f"Transient provider network error; retrying in {delay}s.")
                time.sleep(delay)
                continue
            raise RuntimeError(f"Provider network request failed: {exc}") from None
    raise RuntimeError("Provider request failed after retries.")


def openai_compatible(base, key, model, prompt):
    result = post(
        base.rstrip("/") + "/chat/completions",
        {"Authorization": "Bearer " + key},
        {"model": model, "messages": [{"role": "user", "content": prompt}],
         "temperature": 0.4}
    )
    return result["choices"][0]["message"]["content"]


def call_openai(prompt):
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    return openai_compatible(
        os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        key, os.getenv("OPENAI_MODEL", "gpt-4o-mini"), prompt
    )


def call_claude(prompt):
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    result = post(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
        {"model": os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
         "max_tokens": 1800,
         "messages": [{"role": "user", "content": prompt}]}
    )
    return "\n".join(
        x.get("text", "") for x in result.get("content", [])
        if x.get("type") == "text"
    )


def call_gemini(prompt):
    key = (
        os.getenv("FACTXGALAXY_GEMINI_KEY")
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
    )
    if not key:
        return None
    configured = os.getenv("GEMINI_MODEL")
    models = [configured] if configured else [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    errors = []
    for model in models:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?"
            + urllib.parse.urlencode({"key": key})
        )
        try:
            result = post(url, {}, payload)
            parts = result.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            answer = "\n".join(
                p.get("text", "") for p in parts if not p.get("thought")
            )
            if not answer.strip():
                raise RuntimeError("Gemini returned no text candidate.")
            return answer
        except Exception as exc:
            errors.append(f"{model}: {exc}")
    raise RuntimeError("All configured Gemini model attempts failed: " + " | ".join(errors))


def call_llama(prompt):
    key = os.getenv("LLAMA_API_KEY")
    base = os.getenv("LLAMA_BASE_URL")
    if not key or not base:
        return None
    return openai_compatible(
        base, key, os.getenv("LLAMA_MODEL", "llama-3.3-70b-versatile"), prompt
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("brief")
    ap.add_argument("--output", default="output/ai-team-review.md")
    args = ap.parse_args()
    brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
    context = json.dumps(
        {k: brief.get(k) for k in
         ("title", "hook", "voiceover", "key_points", "sources")},
        ensure_ascii=False, indent=2
    )
    jobs = [
        ("Gemini — primary research review", call_gemini,
         "Review this Hindi science short for factual accuracy. Do not invent sources. Identify each claim that needs verification and suggest trustworthy primary sources. Clearly label uncertainty.\n\n" + context),
        ("OpenAI — backup script/editorial review", call_openai,
         "You are the Hindi science Shorts scriptwriter. Improve the hook and narration for clarity and retention. Keep claims cautious. Return a revised Hindi/Hinglish script and list any claims needing sources.\n\n" + context),
        ("Claude — editorial review", call_claude,
         "Act as a strict Hindi/Hinglish short-form editor. Improve clarity, pacing and natural spoken language. Flag unsupported claims; do not silently turn uncertainty into fact.\n\n" + context),
        ("Meta Llama — independent second opinion", call_llama,
         "Give an independent review of this Hindi science short: confusing wording, possible misinformation, and one alternate hook. Do not fabricate citations.\n\n" + context),
    ]
    out = [
        "# Fact.xGalaxy AI team review", "",
        "> AI output is a draft only. A human must verify every factual claim and approve the final script.", ""
    ]
    used = 0
    completed_providers = []
    skipped_providers = []
    for title, fn, prompt in jobs:
        out += ["## " + title, ""]
        try:
            answer = fn(prompt)
            if answer:
                out += [answer, ""]
                used += 1
                completed_providers.append(title)
            else:
                skipped_providers.append(title)
                out += ["Skipped: API credentials are not configured.", ""]
        except Exception as exc:
            skipped_providers.append(title)
            out += [f"Provider call failed: {type(exc).__name__}: {exc}", ""]
    coverage = "COMPLETE" if used == len(jobs) else "PARTIAL — missing provider reviews are not counted as passes"
    out += ["## Review coverage", "", f"**Status: {coverage}**", f"**Providers completed: {used}/{len(jobs)}**", ""]
    out += ["### Completed", *([f"- {name}" for name in completed_providers] or ["- None"]), ""]
    out += ["### Missing or failed", *([f"- {name}" for name in skipped_providers] or ["- None"]), ""]
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text("\n".join(out), encoding="utf-8")
    print(f"AI team review saved: {args.output}; providers used: {used}/4")


if __name__ == "__main__":
    main()
