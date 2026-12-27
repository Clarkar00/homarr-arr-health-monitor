#!/usr/bin/env python3
"""Static public-manifest & repo privacy guardrail for Arr Health Monitor.

No network access or third-party dependencies. Review screenshots and git history manually too.
Checks:
  - homarr-custom-widget-v2 schema, resource limits (<=8 sources, <=64 requests, <=64 options)
  - Generic integration sources only (no baseUrl, integrationId, or credentials)
  - Strictly read-only GET queries (auth=inherit, permission=view, no actions/headers/body/invalidates)
  - Option schema & safe public defaults (empty URLs, valid select choices)
  - Template size limit (<= 50,000 chars), forbidden runtime constructs, callback shadowing,
    and zero mutating runtime components (<ActionButton>, <ToggleSwitch>)
  - Privacy checks across manifests and tracked docs: private IPv4/IPv6 addresses,
    local/internal hostnames, local OS user paths, obvious token prefixes, and optional
    external private-pattern checks via env vars

Usage:
  python scripts/check_public.py [manifest.json ...]
  (Defaults to checking repo/widget.json, variants/*/widget.json, and repo markdown docs.)
"""
import ipaddress
import json
import os
from pathlib import Path
import re
import sys

MAX_SOURCES = 8
MAX_REQUESTS = 64
MAX_OPTIONS = 64
MAX_TEMPLATE_CHARS = 50000

VALID_OPTION_CONTROLS = {
    "text", "textarea", "number", "switch", "select", "multiSelect", "slider",
    "date", "time", "color", "icon", "url", "duration", "timeZone", "json",
}

ALLOWED_SOURCES = {
    "default": {"sonarr", "radarr"},
    "radarr": {"radarr"},
}

ALLOWED_REQUESTS = {
    "sonarrHealth": {"source": "default", "path": "/api/v3/health", "kind": "query", "method": "GET", "trigger": "load"},
    "sonarrQueue": {"source": "default", "path": "/api/v3/queue", "kind": "query", "method": "GET", "trigger": "load"},
    "radarrHealth": {"source": ("radarr", "default"), "path": "/api/v3/health", "kind": "query", "method": "GET", "trigger": "load"},
    "radarrQueue": {"source": ("radarr", "default"), "path": "/api/v3/queue", "kind": "query", "method": "GET", "trigger": "load"},
}

ALLOWED_REQUEST_KEYS = {"source", "kind", "method", "path", "trigger", "query", "auth", "permission", "cacheSeconds"}
EMPTY_DEFAULT_OPTIONS = ("sonarrUrl", "radarrUrl")

FORBIDDEN_TEMPLATE_PATTERNS = (
    (r"\bconst\s+", 0),
    (r"\blet\s+", 0),
    (r"\bvar\s+", 0),
    (r"\bfunction\s*\(", 0),
    (r"\bnew\s+(?:Date|Function)\b", 0),
    (r"\bDate\.parse\b", 0),
    (r"\bNumber\.isFinite\b", 0),
    (r"\bIntl\.", 0),
    (r"\bBigInt\b", 0),
    (r"\beval\s*\(", 0),
    (r"\bglobalThis\b", 0),
    (r"\b(?:__proto__|prototype|constructor)\b", 0),
    (r"\blocalStorage\b", 0),
    (r"\bsessionStorage\b", 0),
    (r"\bwindow\.", 0),
    (r"\bdocument\.", 0),
    (r"\bfetch\s*\(", 0),
    (r"\bclassName\s*=", 0),
    (r"<\s*(?:ActionButton|ToggleSwitch)\b", 0),
    (r"<\s*Icon[A-Z][A-Za-z0-9]*\b", 0),
    (r"(?:javascript|vbscript|data):", re.IGNORECASE),
    (r"\(\s*(?:[^)]*,\s*)?(?:data|status|options|inputs)\s*(?:,|\))[^=]*=>", 0),
)

PRIVATE_IPV4_NETWORKS = tuple(
    ipaddress.IPv4Network(cidr)
    for cidr in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "100.64.0.0/10",
    )
)

PRIVATE_IPV6_NETWORKS = tuple(
    ipaddress.IPv6Network(cidr)
    for cidr in (
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)


def load_private_patterns(repo_root: Path) -> list[str]:
    patterns = os.environ.get("CHECK_PUBLIC_PRIVATE_PATTERNS", "").splitlines()
    pattern_file = os.environ.get("CHECK_PUBLIC_PRIVATE_PATTERNS_FILE")
    if pattern_file:
        local_path = Path(pattern_file).resolve()
        if local_path.is_relative_to(repo_root.resolve()):
            raise ValueError("Pattern file must live outside the repository.")
        patterns.extend(local_path.read_text(encoding="utf-8").splitlines())
    return [p.strip() for p in patterns if p.strip()]


def scan_privacy_text(text: str, private_patterns: list[str], allow_local_mock_hints: bool = False) -> list[str]:
    errors: list[str] = []

    # Private IPv4 addresses (skip CIDR documentation ranges)
    for match in re.finditer(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", text):
        if text[match.end() : match.end() + 1] == "/":
            continue
        if allow_local_mock_hints and match.group() == "127.0.0.1":
            continue
        try:
            addr = ipaddress.IPv4Address(match.group())
        except ValueError:
            continue
        if any(addr in net for net in PRIVATE_IPV4_NETWORKS):
            errors.append("Contains a private IPv4 address.")
            break

    # Private IPv6 addresses (loopback, ULA fc00::/7, link-local fe80::/10, IPv4-mapped)
    for match in re.finditer(r"(?<![:\w])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F.]{0,15}(?![:\w])", text):
        token = match.group()
        if text[match.end() : match.end() + 1] == "/":
            continue
        if "::" not in token and token.count(":") < 3:
            continue
        try:
            addr6 = ipaddress.IPv6Address(token)
        except ValueError:
            continue
        mapped = addr6.ipv4_mapped
        if any(addr6 in net for net in PRIVATE_IPV6_NETWORKS) or (
            mapped is not None and any(mapped in net for net in PRIVATE_IPV4_NETWORKS)
        ):
            errors.append("Contains a private IPv6 address.")
            break

    # Local or internal hostnames
    if re.search(
        r"(?<![\w.-])(?:[a-z0-9-]+\.)+(?:localhost|local|lan|internal|home|home\.arpa|ts\.net|localdomain|corp)\.?(?![\w.-])"
        r"|(?:://|@)(?:localhost|local|lan|internal)(?::\d+)?(?![\w.-])"
        r"|(?<![\w.-])localhost:\d+",
        text,
        re.IGNORECASE,
    ):
        errors.append("Contains a local or internal hostname.")

    # Local OS user filesystem paths (handles raw paths and JSON-escaped \\ paths)
    if re.search(r"(?:[A-Za-z]:[/\\]+Users[/\\]+[^/\\\s\"']+|/(?:Users|home)/[^/\s\"']+)", text):
        errors.append("Contains a local user filesystem path.")

    # Obvious secret token prefixes (anchored with boundary + realistic length)
    if re.search(r"(?<![A-Za-z0-9_-])(?:ghp_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-[A-Za-z0-9_-]{16,})", text):
        errors.append("Contains a token-like secret prefix.")

    folded = text.casefold()
    if any(p.casefold() in folded for p in private_patterns):
        errors.append("Matched an external private pattern.")

    return errors


def validate_manifest(path: Path, repo_root: Path) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["Could not read or parse JSON manifest."]

    if not isinstance(data, dict) or data.get("$schema") != "homarr-custom-widget-v2":
        errors.append("Missing or invalid $schema (expected homarr-custom-widget-v2).")
        return errors

    for key, kind in (("name", str), ("sources", dict), ("requests", dict), ("options", dict), ("template", str)):
        if not isinstance(data.get(key), kind):
            errors.append(f"Invalid or missing top-level field: {key}.")
    if errors:
        return errors

    template = data["template"]
    if not template.strip():
        errors.append("Template is empty.")
    if len(template) > MAX_TEMPLATE_CHARS:
        errors.append(f"Template exceeds {MAX_TEMPLATE_CHARS} character limit ({len(template)} chars).")

    for pat, flags in FORBIDDEN_TEMPLATE_PATTERNS:
        if re.search(pat, template, flags):
            errors.append(f"Template matches forbidden runtime construct: {pat}")

    # Validate sources
    sources = data["sources"]
    if len(sources) > MAX_SOURCES:
        errors.append(f"Sources exceed Homarr cap of {MAX_SOURCES}.")
    if "default" not in sources:
        errors.append("sources.default is required.")
    for sid, src in sources.items():
        if sid not in ALLOWED_SOURCES:
            errors.append(f"Unexpected source ID: {sid}")
            continue
        if not isinstance(src, dict):
            errors.append(f"Source {sid} must be an object.")
            continue
        if src.get("type") != "integration":
            errors.append(f"Source {sid} must use type='integration'.")
        if src.get("integrationKind") not in ALLOWED_SOURCES[sid]:
            errors.append(f"Source {sid} has unexpected integrationKind.")
        disallowed_keys = set(src.keys()) - {"type", "name", "integrationKind"}
        if disallowed_keys:
            errors.append(f"Source {sid} contains disallowed fields: {sorted(disallowed_keys)}")

    # Validate requests: strictly read-only GET queries
    requests = data["requests"]
    if not requests or len(requests) > MAX_REQUESTS:
        errors.append(f"Requests count must be between 1 and {MAX_REQUESTS}.")
    for rid, req in requests.items():
        if rid not in ALLOWED_REQUESTS:
            errors.append(f"Unexpected request ID: {rid}")
            continue
        if not isinstance(req, dict):
            errors.append(f"Request {rid} must be an object.")
            continue
        spec = ALLOWED_REQUESTS[rid]
        expected_sources = spec["source"] if isinstance(spec["source"], tuple) else (spec["source"],)
        if req.get("source") not in expected_sources or req.get("source") not in sources:
            errors.append(f"Request {rid} references invalid or missing source.")
        for field in ("path", "kind", "method", "trigger"):
            if req.get(field) != spec[field]:
                errors.append(f"Request {rid} failed read-only check on {field}.")
        if req.get("auth") != "inherit":
            errors.append(f"Request {rid} must use auth='inherit'.")
        if req.get("permission", "view") != "view":
            errors.append(f"Request {rid} must use view permission.")
        extra_keys = set(req.keys()) - ALLOWED_REQUEST_KEYS
        if extra_keys:
            errors.append(f"Request {rid} contains disallowed fields: {sorted(extra_keys)}")

    # Validate options schema & public defaults
    options = data["options"]
    if len(options) > MAX_OPTIONS:
        errors.append(f"Options exceed Homarr cap of {MAX_OPTIONS}.")
    for opt_name, opt in options.items():
        if not isinstance(opt, dict):
            errors.append(f"Option {opt_name} must be an object.")
            continue
        if not isinstance(opt.get("label"), str) or not opt["label"].strip():
            errors.append(f"Option {opt_name} requires a non-empty label.")
        ctrl = opt.get("control")
        if ctrl not in VALID_OPTION_CONTROLS:
            errors.append(f"Option {opt_name} has invalid control: {ctrl}")
        if "default" not in opt:
            errors.append(f"Option {opt_name} requires a default value.")
        if ctrl == "select":
            choices = opt.get("choices")
            if not isinstance(choices, list) or not choices:
                errors.append(f"Select option {opt_name} must declare non-empty choices.")
            else:
                values = [c.get("value") for c in choices if isinstance(c, dict)]
                if opt.get("default") not in values:
                    errors.append(f"Select option {opt_name} default is not in choices.")
    for opt_name in EMPTY_DEFAULT_OPTIONS:
        if opt_name in options and options[opt_name].get("default") != "":
            errors.append(f"Option {opt_name} must default to an empty string.")

    try:
        private_patterns = load_private_patterns(repo_root)
    except (OSError, ValueError):
        errors.append("Failed to load external private pattern list.")
        return errors

    errors.extend(scan_privacy_text(json.dumps(data, ensure_ascii=False), private_patterns))
    return errors


def validate_docs(repo_root: Path) -> list[tuple[Path, list[str]]]:
    try:
        private_patterns = load_private_patterns(repo_root)
    except (OSError, ValueError):
        return [(repo_root, ["Failed to load external private pattern list."])]

    results: list[tuple[Path, list[str]]] = []
    doc_paths = [
        p
        for p in (repo_root / "README.md", repo_root / "CHANGELOG.md", *sorted((repo_root / "docs").glob("*.md")))
        if p.is_file()
    ]
    for p in doc_paths:
        errs = scan_privacy_text(p.read_text(encoding="utf-8"), private_patterns, allow_local_mock_hints=True)
        results.append((p, errs))
    return results


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    repo_root = Path(__file__).resolve().parents[1]
    check_repo_docs = not args

    if args:
        targets = [Path(a) for a in args]
    else:
        targets = [repo_root / "widget.json"]
        variants_dir = repo_root / "variants"
        if variants_dir.is_dir():
            targets.extend(sorted(variants_dir.glob("*/widget.json")))

    failed = False
    for target in targets:
        errs = validate_manifest(target, repo_root)
        label = target.relative_to(repo_root) if target.is_relative_to(repo_root) else target.name
        if errs:
            failed = True
            print(f"FAIL: {label}", file=sys.stderr)
            for err in errs:
                print(f"  - {err}", file=sys.stderr)
        else:
            print(f"PASS: {label}")

    if check_repo_docs:
        for doc_path, errs in validate_docs(repo_root):
            label = doc_path.relative_to(repo_root)
            if errs:
                failed = True
                print(f"FAIL: {label}", file=sys.stderr)
                for err in errs:
                    print(f"  - {err}", file=sys.stderr)
            else:
                print(f"PASS: {label}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
