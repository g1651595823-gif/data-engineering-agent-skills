#!/usr/bin/env python3
"""Inspect a YARN Spark application through read-only HTTP APIs."""

import argparse
import html
import json
import os
import re
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


APP_ID_PATTERN = re.compile(r"(application_\d+_\d+)")
TRACEBACK_PATTERN = re.compile(r"^\s*Traceback \(most recent call last\):\s*$")
ERROR_PATTERN = re.compile(
    r"traceback|caused by|\b(?:exception|error)\b|outofmemory|timed?\s*out|killed",
    re.IGNORECASE,
)
SCRIPT_STYLE_PATTERN = re.compile(
    r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>",
    re.IGNORECASE | re.DOTALL,
)
TAG_PATTERN = re.compile(r"<[^>]+>")
URI_CREDENTIALS_PATTERN = re.compile(
    r"(?P<prefix>\b[a-z][a-z0-9+.-]*:(?://)?[^:/@\s]+:)[^@\s/]+@",
    re.IGNORECASE,
)
SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"(?P<key>\b(?:access[_-]?token|api[_-]?key|password|passwd|secret|token)"
    r"\s*[=:]\s*)(?P<quote>[\"']?)[^\s,;\"']+(?P=quote)",
    re.IGNORECASE,
)
SECRET_QUERY_PATTERN = re.compile(
    r"(?P<key>[?&](?:access_token|api_key|password|secret|token)=)[^&#\s]+",
    re.IGNORECASE,
)


def normalize_app_id(value: str) -> str:
    """Return an application ID found in a bare value or YARN UI URL."""
    match = APP_ID_PATTERN.search((value or "").strip())
    if not match:
        raise ValueError("invalid application id: {!r}".format(value))
    return match.group(1)


def _split_candidates(values: Sequence[str]) -> List[str]:
    candidates = []
    for value in values:
        for item in value.split(","):
            candidate = item.strip().rstrip("/")
            if candidate and candidate not in candidates:
                candidates.append(candidate)
    return candidates


def rm_candidates(
    cli_values: Optional[Sequence[str]], environ: Mapping[str, str] = os.environ
) -> List[str]:
    """Return explicit CLI RMs, or comma-separated environment RMs."""
    if cli_values:
        return _split_candidates(cli_values)
    configured = environ.get("YARN_RESOURCE_MANAGERS", "")
    return _split_candidates([configured]) if configured else []


def redact_sensitive(text: Any) -> str:
    """Apply conservative redaction to common credentials and tokens."""
    value = str(text)
    value = URI_CREDENTIALS_PATTERN.sub(
        lambda match: "{}[REDACTED]@".format(match.group("prefix")), value
    )
    value = SECRET_ASSIGNMENT_PATTERN.sub(
        lambda match: "{}[REDACTED]".format(match.group("key")), value
    )
    return SECRET_QUERY_PATTERN.sub(
        lambda match: "{}[REDACTED]".format(match.group("key")), value
    )


def require_http_url(value: str, label: str) -> str:
    """Return a stripped http(s) URL, or raise if the scheme is not allowed."""
    url = (value or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError(
            "{} must be an http or https URL: {!r}".format(
                label, redact_sensitive(url)
            )
        )
    return url.rstrip("/")


def _base_url(value: str) -> str:
    """Normalize a host:port or URL into an http(s) ResourceManager base."""
    candidate = (value or "").strip().rstrip("/")
    if "://" in candidate:
        return require_http_url(candidate, "ResourceManager")
    if not candidate:
        raise ValueError("ResourceManager must be an http or https URL: ''")
    return "http://{}".format(candidate)


def bounded_output(text: Any, max_chars: int = 12000) -> str:
    """Redact and cap output, including the truncation marker."""
    if max_chars < 1:
        return ""
    value = redact_sensitive(text)
    if len(value) <= max_chars:
        return value
    marker = "\n... [truncated]"
    if max_chars <= len(marker):
        return marker[:max_chars]
    return value[: max_chars - len(marker)] + marker


def _http_get(
    url: str, timeout: float, accept: Optional[str] = None
) -> Tuple[bytes, str]:
    safe_url = require_http_url(url, "request URL")
    headers = {"User-Agent": "debug-spark-yarn/1.0"}
    if accept:
        headers["Accept"] = accept
    request = Request(safe_url, headers=headers)
    try:
        response = urlopen(request, timeout=timeout)
        return response.read(), response.headers.get("Content-Type", "")
    except HTTPError as error:
        raise RuntimeError(
            "HTTP {} for {}".format(error.code, redact_sensitive(safe_url))
        ) from error
    except URLError as error:
        raise RuntimeError(
            "URL error for {}: {}".format(
                redact_sensitive(safe_url), redact_sensitive(error.reason)
            )
        ) from error
    except OSError as error:
        raise RuntimeError(
            "request failed for {}: {}".format(
                redact_sensitive(safe_url), redact_sensitive(error)
            )
        ) from error


def _get_json(url: str, timeout: float) -> Any:
    body, _ = _http_get(url, timeout=timeout, accept="application/json")
    try:
        return json.loads(body.decode("utf-8", "replace"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(
            "invalid JSON response from {}".format(redact_sensitive(url))
        ) from error


def resolve_rm(candidates: Sequence[str], timeout: float) -> str:
    """Probe configured HA candidates and return the first reachable RM."""
    if not candidates:
        raise ValueError(
            "no YARN ResourceManager configured; repeat --rm or set "
            "YARN_RESOURCE_MANAGERS"
        )
    errors = []
    for candidate in candidates:
        url = "{}/ws/v1/cluster/info".format(_base_url(candidate))
        try:
            data = _get_json(url, timeout=timeout)
            if isinstance(data, dict) and "clusterInfo" in data:
                return candidate
            errors.append("{}: response lacks clusterInfo".format(candidate))
        except (RuntimeError, ValueError) as error:
            errors.append("{}: {}".format(candidate, error))
    raise RuntimeError(
        "no reachable YARN ResourceManager:\n{}".format(
            bounded_output("\n".join(errors), 4000)
        )
    )


def fetch_app(rm: str, app_id: str, timeout: float) -> Dict[str, Any]:
    """Fetch one application summary from the ResourceManager."""
    url = "{}/ws/v1/cluster/apps/{}".format(
        _base_url(rm), quote(normalize_app_id(app_id), safe="")
    )
    data = _get_json(url, timeout=timeout)
    app = data.get("app") if isinstance(data, dict) else None
    if not isinstance(app, dict):
        raise RuntimeError("application response does not contain an app object")
    return app


def fetch_spark_jobs(
    tracking_url: str, app_id: str, timeout: float
) -> List[Dict[str, Any]]:
    """Fetch Spark jobs for a running application."""
    base = require_http_url(tracking_url, "trackingUrl")
    url = "{}/api/v1/applications/{}/jobs".format(
        base, quote(normalize_app_id(app_id), safe="")
    )
    data = _get_json(url, timeout=timeout)
    if not isinstance(data, list):
        raise RuntimeError("Spark jobs response is not a list")
    return data


def fetch_spark_stages(
    tracking_url: str, app_id: str, status: str, timeout: float
) -> List[Dict[str, Any]]:
    """Fetch Spark stages with a caller-selected status filter."""
    base = require_http_url(tracking_url, "trackingUrl")
    url = "{}/api/v1/applications/{}/stages?status={}".format(
        base,
        quote(normalize_app_id(app_id), safe=""),
        quote(status, safe=""),
    )
    data = _get_json(url, timeout=timeout)
    if not isinstance(data, list):
        raise RuntimeError("Spark stages response is not a list")
    return data


def strip_html(raw: str) -> str:
    """Remove scripts, styles, tags, and empty lines from an HTML log page."""
    text = SCRIPT_STYLE_PATTERN.sub("\n", raw)
    text = TAG_PATTERN.sub("\n", text)
    text = html.unescape(text)
    return "\n".join(line.rstrip() for line in text.splitlines() if line.strip())


def fetch_am_log(
    app: Mapping[str, Any],
    log_name: str,
    start: int,
    timeout: float,
) -> str:
    """Fetch a bounded-offset ApplicationMaster log."""
    base = require_http_url(
        str(app.get("amContainerLogs") or ""), "amContainerLogs"
    )
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", log_name):
        raise ValueError("invalid log name: {!r}".format(log_name))
    url = "{}/{}/?start={}".format(base, quote(log_name, safe=""), int(start))
    body, content_type = _http_get(url, timeout=timeout)
    raw = body.decode("utf-8", "replace")
    if "html" in content_type.lower() or "<html" in raw.lower():
        return strip_html(raw)
    return raw


def extract_error_context(text: str, max_lines: int = 200) -> str:
    """Prefer the final Python traceback, then generic exception context."""
    lines = text.splitlines()
    tracebacks = [
        index for index, line in enumerate(lines) if TRACEBACK_PATTERN.match(line)
    ]
    if tracebacks:
        return "\n".join(lines[tracebacks[-1] : tracebacks[-1] + max_lines])

    matching = [
        index for index, line in enumerate(lines) if ERROR_PATTERN.search(line)
    ]
    if not matching:
        return "\n".join(lines[-max_lines:])
    keep = set()
    for index in matching:
        keep.update(range(max(0, index - 2), min(len(lines), index + 3)))
    selected = [lines[index] for index in sorted(keep)]
    return "\n".join(selected[-max_lines:])


def _fetch_am_logs(
    app: Mapping[str, Any],
    log_names: Sequence[str],
    log_start: int,
    timeout: float,
) -> Dict[str, str]:
    logs = {}
    for name in log_names:
        try:
            raw = fetch_am_log(app, name, log_start, timeout)
            logs[name] = extract_error_context(raw)
        except (RuntimeError, ValueError) as error:
            logs[name] = "unavailable: {}".format(error)
    return logs


def investigate_application(
    rm: str,
    app_id: str,
    timeout: float,
    stage_status: str = "active",
    log_names: Sequence[str] = ("stdout", "stderr"),
    log_start: int = -120000,
) -> Dict[str, Any]:
    """Collect state-appropriate diagnostics without performing writes."""
    app = fetch_app(rm, app_id, timeout)
    result = {"app": app}
    state = str(app.get("state") or "").upper()
    tracking_url = str(app.get("trackingUrl") or "").strip()
    spark_tracking = None
    if state == "RUNNING" and tracking_url:
        try:
            spark_tracking = require_http_url(tracking_url, "trackingUrl")
        except ValueError as error:
            result["spark_ui"] = "unavailable: {}".format(error)

    if spark_tracking is not None:
        result["jobs"] = fetch_spark_jobs(
            spark_tracking, normalize_app_id(app_id), timeout
        )
        result["stages"] = fetch_spark_stages(
            spark_tracking, normalize_app_id(app_id), stage_status, timeout
        )
    else:
        # Finished apps, or RUNNING without a usable http(s) Spark tracking URL.
        result["logs"] = _fetch_am_logs(app, log_names, log_start, timeout)
    return result


def _summary_lines(
    app: Mapping[str, Any], max_value_chars: int
) -> List[str]:
    fields = (
        "id",
        "name",
        "user",
        "queue",
        "state",
        "finalStatus",
        "progress",
        "elapsedTime",
        "trackingUrl",
        "amContainerLogs",
        "diagnostics",
        "allocatedMB",
        "runningContainers",
    )
    return [
        "{}: {}".format(field, bounded_output(app.get(field), max_value_chars))
        for field in fields
    ]


def render_investigation(
    result: Mapping[str, Any], max_log_chars: int = 12000
) -> str:
    """Render a bounded, redacted human-readable diagnostic report."""
    lines = ["===== APP SUMMARY ====="]
    lines.extend(_summary_lines(result.get("app", {}), max_log_chars))

    spark_ui = result.get("spark_ui")
    if spark_ui:
        lines.append("\n===== SPARK UI =====")
        lines.append(bounded_output(spark_ui, 500))

    jobs = result.get("jobs")
    if isinstance(jobs, list):
        lines.append("\n===== SPARK JOBS ({}) =====".format(len(jobs)))
        for job in jobs[:20]:
            lines.append(
                bounded_output(
                    "jobId={} status={} tasks={}/{} failed={} name={}".format(
                        job.get("jobId"),
                        job.get("status"),
                        job.get("numCompletedTasks"),
                        job.get("numTasks"),
                        job.get("numFailedTasks"),
                        job.get("name"),
                    ),
                    500,
                )
            )

    stages = result.get("stages")
    if isinstance(stages, list):
        lines.append("\n===== SPARK STAGES ({}) =====".format(len(stages)))
        for stage in stages[:20]:
            lines.append(
                bounded_output(
                    "stageId={} status={} tasks={}/{} failed={} name={}".format(
                        stage.get("stageId"),
                        stage.get("status"),
                        stage.get("numCompleteTasks"),
                        stage.get("numTasks"),
                        stage.get("numFailedTasks"),
                        stage.get("name"),
                    ),
                    500,
                )
            )

    logs = result.get("logs")
    if isinstance(logs, dict):
        for name, content in logs.items():
            lines.append("\n===== AM {} =====".format(name))
            lines.append(bounded_output(content, max_log_chars))
    return redact_sensitive("\n".join(lines))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only YARN/Spark application diagnostics"
    )
    parser.add_argument(
        "--app", required=True, help="application ID or a URL containing one"
    )
    parser.add_argument(
        "--rm",
        action="append",
        help=(
            "ResourceManager host:port or URL; repeat or comma-separate. "
            "Otherwise uses YARN_RESOURCE_MANAGERS."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="timeout in seconds for every HTTP request (default: 10)",
    )
    parser.add_argument(
        "--stage-status", default="active", help="Spark stage status filter"
    )
    parser.add_argument(
        "--log",
        action="append",
        help="AM log name; repeat or comma-separate (default: stdout,stderr)",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=-120000,
        help="AM log start offset (default: -120000)",
    )
    parser.add_argument(
        "--max-log-chars",
        type=int,
        default=12000,
        help="maximum rendered characters per log (default: 12000)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if arguments.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    if arguments.max_log_chars < 1:
        parser.error("--max-log-chars must be greater than zero")
    try:
        app_id = normalize_app_id(arguments.app)
        candidates = rm_candidates(arguments.rm)
        rm = resolve_rm(candidates, arguments.timeout)
        log_names = _split_candidates(arguments.log or ["stdout,stderr"])
        result = investigate_application(
            rm,
            app_id,
            arguments.timeout,
            stage_status=arguments.stage_status,
            log_names=log_names,
            log_start=arguments.start,
        )
        print("# ResourceManager: {}".format(redact_sensitive(rm)))
        print(render_investigation(result, arguments.max_log_chars))
        return 0
    except (RuntimeError, ValueError) as error:
        print("error: {}".format(bounded_output(error, 4000)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
