"""Tests for the portable, read-only YARN/Spark diagnostic CLI."""

import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/debug-spark-yarn/scripts/query_yarn_app.py"
FIXTURES = ROOT / "tests/fixtures/yarn"

SPEC = importlib.util.spec_from_file_location("query_yarn_app", SCRIPT)
query_yarn_app = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(query_yarn_app)


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def json_fixture(name):
    return json.loads(fixture(name))


class FakeResponse:
    def __init__(self, body, content_type="application/json"):
        self._body = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = {"Content-Type": content_type}

    def read(self):
        return self._body


class QueryYarnAppTest(unittest.TestCase):
    def test_normalize_app_id_accepts_id_and_url(self):
        expected = "application_1700000000000_0042"
        self.assertEqual(query_yarn_app.normalize_app_id(expected), expected)
        self.assertEqual(
            query_yarn_app.normalize_app_id(
                "https://rm.example.test/cluster/app/" + expected
            ),
            expected,
        )

    def test_normalize_app_id_rejects_invalid_value(self):
        with self.assertRaisesRegex(ValueError, "invalid application"):
            query_yarn_app.normalize_app_id("job_123")

    def test_rm_candidates_uses_repeated_cli_values_and_commas(self):
        values = ["rm-a.example.test:8088", "https://rm-b.example.test:8090,rm-c:8088"]
        self.assertEqual(
            query_yarn_app.rm_candidates(values, environ={}),
            [
                "rm-a.example.test:8088",
                "https://rm-b.example.test:8090",
                "rm-c:8088",
            ],
        )

    def test_rm_candidates_uses_environment_and_deduplicates(self):
        environ = {
            "YARN_RESOURCE_MANAGERS": (
                "rm-a.example.test:8088, https://rm-b.example.test:8090,"
                "rm-a.example.test:8088"
            )
        }
        self.assertEqual(
            query_yarn_app.rm_candidates(None, environ=environ),
            ["rm-a.example.test:8088", "https://rm-b.example.test:8090"],
        )

    def test_rm_candidates_require_explicit_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(query_yarn_app.rm_candidates(None), [])

    def test_resolve_rm_requires_at_least_one_candidate(self):
        with self.assertRaisesRegex(ValueError, "ResourceManager"):
            query_yarn_app.resolve_rm([], timeout=1.5)

    def test_resolve_rm_probes_ha_candidates_until_one_works(self):
        with patch.object(
            query_yarn_app,
            "_get_json",
            side_effect=[RuntimeError("standby unavailable"), {"clusterInfo": {}}],
        ) as get_json:
            selected = query_yarn_app.resolve_rm(
                ["rm-a.example.test:8088", "https://rm-b.example.test:8090"],
                timeout=2.5,
            )

        self.assertEqual(selected, "https://rm-b.example.test:8090")
        self.assertEqual(
            get_json.call_args_list,
            [
                call(
                    "http://rm-a.example.test:8088/ws/v1/cluster/info",
                    timeout=2.5,
                ),
                call(
                    "https://rm-b.example.test:8090/ws/v1/cluster/info",
                    timeout=2.5,
                ),
            ],
        )

    def test_fetch_app_reports_malformed_json(self):
        with patch.object(
            query_yarn_app,
            "urlopen",
            return_value=FakeResponse("{not-json"),
        ):
            with self.assertRaisesRegex(RuntimeError, "JSON"):
                query_yarn_app.fetch_app(
                    "rm.example.test:8088",
                    "application_1700000000000_0042",
                    timeout=3.0,
                )

    def test_fetch_app_reports_http_error_without_response_body(self):
        error = HTTPError(
            "http://rm.example.test/app", 503, "unavailable", {}, None
        )
        with patch.object(query_yarn_app, "urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                query_yarn_app.fetch_app(
                    "rm.example.test:8088",
                    "application_1700000000000_0042",
                    timeout=3.0,
                )

    def test_all_requests_forward_configured_timeout(self):
        response = FakeResponse(json.dumps(json_fixture("app_running.json")))
        with patch.object(
            query_yarn_app, "urlopen", return_value=response
        ) as urlopen:
            query_yarn_app.fetch_app(
                "rm.example.test:8088",
                "application_1700000000000_0042",
                timeout=7.25,
            )
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 7.25)

    def test_strip_html_removes_markup_script_and_style(self):
        result = query_yarn_app.strip_html(fixture("am_log.html"))
        self.assertIn("Application log", result)
        self.assertIn("ValueError: invalid partition", result)
        self.assertNotIn("<pre>", result)
        self.assertNotIn("window.secret", result)
        self.assertNotIn("display: none", result)

    def test_extract_error_context_prefers_last_traceback(self):
        result = query_yarn_app.extract_error_context(
            query_yarn_app.strip_html(fixture("am_log.html"))
        )
        self.assertIn("ValueError: invalid partition", result)
        self.assertIn("orders_job.py", result)
        self.assertNotIn("RuntimeError: earlier failure", result)

    def test_fetch_spark_jobs_and_active_stages(self):
        with patch.object(
            query_yarn_app,
            "_get_json",
            side_effect=[json_fixture("jobs.json"), json_fixture("stages.json")],
        ) as get_json:
            jobs = query_yarn_app.fetch_spark_jobs(
                "https://rm.example.test/proxy/application_1700000000000_0042",
                "application_1700000000000_0042",
                timeout=4.0,
            )
            stages = query_yarn_app.fetch_spark_stages(
                "https://rm.example.test/proxy/application_1700000000000_0042",
                "application_1700000000000_0042",
                "active",
                timeout=4.0,
            )

        self.assertEqual(jobs[0]["status"], "RUNNING")
        self.assertEqual(stages[0]["status"], "ACTIVE")
        self.assertIn("?status=active", get_json.call_args_list[1].args[0])

    def test_fetch_am_log_cleans_html(self):
        app = json_fixture("app_running.json")["app"]
        with patch.object(
            query_yarn_app,
            "_http_get",
            return_value=(fixture("am_log.html").encode(), "text/html"),
        ) as http_get:
            result = query_yarn_app.fetch_am_log(
                app, "stdout", start=-40000, timeout=6.0
            )
        self.assertIn("ValueError: invalid partition", result)
        self.assertNotIn("<html>", result)
        self.assertEqual(http_get.call_args.kwargs["timeout"], 6.0)
        self.assertTrue(http_get.call_args.args[0].endswith("/stdout/?start=-40000"))

    def test_require_http_url_rejects_non_http_schemes(self):
        with self.assertRaisesRegex(ValueError, "http or https"):
            query_yarn_app.require_http_url("file:///tmp/yarn", "trackingUrl")
        with self.assertRaisesRegex(ValueError, "http or https"):
            query_yarn_app.require_http_url("ftp://rm.example.test/logs", "amContainerLogs")

    def test_base_url_rejects_explicit_non_http_schemes(self):
        with self.assertRaisesRegex(ValueError, "ResourceManager"):
            query_yarn_app._base_url("file:///etc/passwd")

    def test_fetch_spark_jobs_rejects_non_http_tracking_url(self):
        with self.assertRaisesRegex(ValueError, "trackingUrl"):
            query_yarn_app.fetch_spark_jobs(
                "file:///tmp/proxy/application_1700000000000_0042",
                "application_1700000000000_0042",
                timeout=4.0,
            )

    def test_fetch_am_log_rejects_non_http_am_container_logs(self):
        app = json_fixture("app_running.json")["app"].copy()
        app["amContainerLogs"] = "file:///tmp/logs/container"
        with self.assertRaisesRegex(ValueError, "amContainerLogs"):
            query_yarn_app.fetch_am_log(app, "stdout", start=-40000, timeout=6.0)

    def test_running_application_investigation_fetches_jobs_and_stages(self):
        app = json_fixture("app_running.json")["app"]
        with patch.object(query_yarn_app, "fetch_app", return_value=app), patch.object(
            query_yarn_app, "fetch_spark_jobs", return_value=[]
        ) as jobs, patch.object(
            query_yarn_app, "fetch_spark_stages", return_value=[]
        ) as stages, patch.object(
            query_yarn_app, "fetch_am_log"
        ) as logs:
            result = query_yarn_app.investigate_application(
                "rm.example.test:8088", app["id"], timeout=5.0
            )

        jobs.assert_called_once()
        stages.assert_called_once()
        logs.assert_not_called()
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["stages"], [])

    def test_running_without_tracking_url_fetches_am_logs(self):
        app = json_fixture("app_running.json")["app"].copy()
        app["trackingUrl"] = ""
        with patch.object(query_yarn_app, "fetch_app", return_value=app), patch.object(
            query_yarn_app,
            "fetch_am_log",
            side_effect=["stdout excerpt", "stderr excerpt"],
        ) as logs, patch.object(query_yarn_app, "fetch_spark_jobs") as jobs:
            result = query_yarn_app.investigate_application(
                "rm.example.test:8088", app["id"], timeout=5.0
            )

        self.assertEqual(logs.call_count, 2)
        jobs.assert_not_called()
        self.assertEqual(result["logs"]["stdout"], "stdout excerpt")

    def test_running_with_non_http_tracking_url_falls_back_to_am_logs(self):
        app = json_fixture("app_running.json")["app"].copy()
        app["trackingUrl"] = "file:///tmp/proxy/application_1700000000000_0042"
        with patch.object(query_yarn_app, "fetch_app", return_value=app), patch.object(
            query_yarn_app,
            "fetch_am_log",
            side_effect=["stdout excerpt", "stderr excerpt"],
        ) as logs, patch.object(query_yarn_app, "fetch_spark_jobs") as jobs:
            result = query_yarn_app.investigate_application(
                "rm.example.test:8088", app["id"], timeout=5.0
            )

        self.assertEqual(logs.call_count, 2)
        jobs.assert_not_called()
        self.assertIn("spark_ui", result)
        self.assertIn("http or https", result["spark_ui"])
        self.assertEqual(result["logs"]["stdout"], "stdout excerpt")

    def test_finished_application_investigation_fetches_am_logs(self):
        app = json_fixture("app_running.json")["app"].copy()
        app.update(
            {
                "state": "FINISHED",
                "finalStatus": "FAILED",
                "diagnostics": "Application failed",
            }
        )
        with patch.object(query_yarn_app, "fetch_app", return_value=app), patch.object(
            query_yarn_app,
            "fetch_am_log",
            side_effect=["stdout traceback", "stderr traceback"],
        ) as logs, patch.object(query_yarn_app, "fetch_spark_jobs") as jobs:
            result = query_yarn_app.investigate_application(
                "rm.example.test:8088", app["id"], timeout=5.0
            )

        self.assertEqual(logs.call_count, 2)
        jobs.assert_not_called()
        self.assertEqual(result["logs"]["stdout"], "stdout traceback")

    def test_bounded_output_redacts_secrets_and_truncates(self):
        text = (
            "jdbc:postgresql://alice:supersecret@db.example.test:5432/orders "
            "token=abcDEF123456 " + ("x" * 200)
        )
        result = query_yarn_app.bounded_output(text, max_chars=90)
        self.assertLessEqual(len(result), 90)
        self.assertNotIn("supersecret", result)
        self.assertNotIn("abcDEF123456", result)
        self.assertIn("[REDACTED]", result)
        self.assertIn("truncated", result)

    def test_render_investigation_bounds_each_log(self):
        result = {
            "app": {
                "id": "application_1700000000000_0042",
                "state": "FINISHED",
                "finalStatus": "FAILED",
                "diagnostics": "token=secret-value " + ("d" * 2000),
            },
            "logs": {"stdout": "z" * 500},
        }
        rendered = query_yarn_app.render_investigation(result, max_log_chars=80)
        self.assertNotIn("secret-value", rendered)
        self.assertLess(len(rendered), 500)
        self.assertIn("truncated", rendered)


if __name__ == "__main__":
    unittest.main()
