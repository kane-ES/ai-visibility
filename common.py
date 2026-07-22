"""
common.py - shared infrastructure for the AI-visibility hook pipeline.

Ported from linkfarm's conventions (pandas + requests + ThreadPoolExecutor +
checkpoint/resume + per-row result dicts + emoji logging), with the repeated
per-script boilerplate pulled up into one place:

  - claude_call()   fail-CLOSED Claude wrapper. On any API error it returns
                    ok=False so the caller SKIPS the domain. This is the
                    deliberate change from linkfarm, whose ICP check failed
                    open (default-keep). Per PLAN.md, we never silently pass an
                    unvetted domain.
  - strip_em_dashes() enforce the no-em-dash rule on generated copy at output.
  - run_batch()     the ThreadPoolExecutor + checkpoint + resume loop that both
                    linkfarm scripts copy-pasted. One implementation now.
  - CSV IO + domain normalization helpers.
"""

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from urllib.parse import urlparse

import pandas as pd
import requests

import config


# ── DOMAIN HELPERS ───────────────────────────────────────────────────────────
def normalize_domain(domain):
    """'Example.com/' -> 'https://example.com'."""
    domain = str(domain).strip().lower()
    if not domain.startswith("http"):
        domain = "https://" + domain
    return domain.rstrip("/")


def host_of(url_or_domain):
    """Bare registrable-ish host: 'https://www.example.com/x' -> 'example.com'."""
    s = str(url_or_domain).strip().lower()
    if not s.startswith("http"):
        s = "https://" + s
    host = urlparse(s).netloc
    if host.startswith("www."):
        host = host[4:]
    return host


# ── EM DASH RULE ─────────────────────────────────────────────────────────────
# Em dash, en dash, and the horizontal-bar variants, collapsed to a comma-space
# or a plain hyphen so hook copy never ships a dash the model likes to reach for.
_DASH_RE = re.compile(r"\s*[—–―]\s*")


def strip_em_dashes(text):
    """Remove em/en dashes from generated copy. Call on every hook before output."""
    if not text:
        return text
    return _DASH_RE.sub(", ", str(text)).strip()


# ── CLAUDE (FAIL CLOSED) ─────────────────────────────────────────────────────
class ClaudeResult:
    """Result of a Claude call. `ok` is the gate: if False, the caller must skip
    the domain and log it, never fall through as if the check passed."""

    __slots__ = ("ok", "text", "error")

    def __init__(self, ok, text="", error=""):
        self.ok = ok
        self.text = text
        self.error = error


def claude_call(prompt, max_tokens=150, model=None, timeout=None):
    """
    Single fail-closed entry point to the Anthropic Messages API.

    Uses config.MODEL by default (never pass a hardcoded string from a stage).
    Returns ClaudeResult(ok=True, text=...) on success, or
    ClaudeResult(ok=False, error=...) on ANY failure. Callers treat ok=False as
    "skip this domain", so an API hiccup can never pass an unvetted row.
    """
    model = model or config.MODEL
    timeout = timeout or config.REQUEST_TIMEOUT
    try:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            return ClaudeResult(False, error=f"http {resp.status_code}: {resp.text[:120]}")
        body = resp.json()
        import usage
        usage.record_claude(model, body.get("usage"))
        text = body["content"][0]["text"].strip()
        return ClaudeResult(True, text=text)
    except Exception as e:
        return ClaudeResult(False, error=f"api error: {str(e)[:120]}")


# ── HTTP FETCH ───────────────────────────────────────────────────────────────
def fetch(url, timeout=None):
    """GET with the shared UA. Returns the response or None (never raises)."""
    try:
        return requests.get(
            url,
            timeout=timeout or config.REQUEST_TIMEOUT,
            allow_redirects=True,
            headers={"User-Agent": config.USER_AGENT},
        )
    except Exception:
        return None


# ── CSV IO ───────────────────────────────────────────────────────────────────
def read_input_csv(path):
    """Read the domain export. Domain in column A (PLAN.md stage 1). Adds a
    `domain` column from the first column if it isn't already named."""
    df = pd.read_csv(path)
    if "domain" not in df.columns:
        first = df.columns[0]
        df = df.rename(columns={first: "domain"})
    df["domain"] = df["domain"].astype(str).str.strip()
    df = df[df["domain"] != ""].drop_duplicates(subset="domain").reset_index(drop=True)
    return df


def resolve_market(row, batch_market=None):
    """Market is per-row if present, else the batch default, else config default.
    Validated against VALID_MARKETS."""
    m = str(row.get("market", "")).strip().upper() if hasattr(row, "get") else ""
    m = m or (batch_market or "").upper() or config.DEFAULT_MARKET
    return m if m in config.VALID_MARKETS else config.DEFAULT_MARKET


def write_output_csv(records, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pd.DataFrame(records).to_csv(path, index=False)


# ── BATCH RUNNER (checkpoint + resume) ───────────────────────────────────────
def run_batch(df, process_row, output_csv, key="domain",
              threads=None, checkpoint_every=None):
    """
    The shared ThreadPoolExecutor + checkpoint/resume loop.

    process_row(i, total, row) -> (result_dict, log_line)
      result_dict MUST include the `key` column so resume can dedupe.

    Resumes from `<output_csv>.checkpoint` if present, checkpoints every N rows,
    and deletes the checkpoint on clean completion (same contract as linkfarm:
    re-running a finished job starts over).
    """
    threads = threads or config.THREADS
    checkpoint_every = checkpoint_every or config.CHECKPOINT_EVERY

    total = len(df)
    checkpoint_file = output_csv + ".checkpoint"
    done, results = set(), []
    if os.path.exists(checkpoint_file):
        existing = pd.read_csv(checkpoint_file)
        done = set(existing[key].astype(str).tolist())
        results = existing.to_dict("records")
        print(f"♻️  Resuming — {len(done)} already processed\n")

    todo = df[~df[key].astype(str).isin(done)].reset_index(drop=True)
    remaining = len(todo)
    print(f"\U0001f504 Processing {remaining} of {total} with {threads} threads\n")

    lock = Lock()
    processed = 0
    args_list = [(i + len(done) + 1, total, row) for i, row in todo.iterrows()]

    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = {executor.submit(process_row, *a): a for a in args_list}
        for future in as_completed(futures):
            try:
                result, log = future.result()
                with lock:
                    results.append(result)
                    processed += 1
                    print(log)
                    if processed % checkpoint_every == 0:
                        pd.DataFrame(results).to_csv(checkpoint_file, index=False)
                        print(f"\n\U0001f4be Checkpoint ({processed}/{remaining})\n")
            except Exception as e:
                print(f"Error: {e}")

    write_output_csv(results, output_csv)
    if os.path.exists(checkpoint_file):
        os.remove(checkpoint_file)
    print(f"\n\U0001f4be Output saved to: {output_csv}")
    return results
