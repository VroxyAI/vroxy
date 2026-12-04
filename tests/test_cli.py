import json
import os
import shutil
import stat
import tempfile
import unittest
import urllib.error
from io import BytesIO, StringIO
from pathlib import Path
from unittest import mock

from vroxy_cli import config, discovery
from vroxy_cli.cli import _apply_workspace, main
from vroxy_cli.client import Client, VroxyError


def _response(payload):
    body = BytesIO(json.dumps(payload).encode())
    body.__enter__ = lambda self=body: self
    body.__exit__ = lambda *a, **k: False
    return body


def _http_error(status, payload):
    return urllib.error.HTTPError(
        "http://x", status, "err", {}, BytesIO(json.dumps(payload).encode())
    )


class CredentialsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        patcher = mock.patch.object(config, "CONFIG_DIR", __import__("pathlib").Path(self.dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        creds = __import__("pathlib").Path(self.dir) / "credentials.json"
        patcher2 = mock.patch.object(config, "CREDENTIALS", creds)
        patcher2.start()
        self.addCleanup(patcher2.stop)

    def test_saved_token_is_not_world_readable(self):
        path = config.save("https://vroxy.ai", "secret-token", email="a@b.co")

        mode = stat.S_IMODE(os.stat(path).st_mode)
        self.assertEqual(mode, 0o600, f"credentials were {oct(mode)}")

    def test_token_is_not_returned_for_a_different_host(self):
        config.save("https://vroxy.ai", "secret-token")

        self.assertEqual(config.token_for("https://vroxy.ai"), "secret-token")
        self.assertIsNone(
            config.token_for("https://staging.example.test"),
            "a token minted for one host must not be sent to another",
        )

    def test_trailing_slash_is_not_a_different_host(self):
        config.save("https://vroxy.ai", "secret-token")

        self.assertEqual(config.token_for("https://vroxy.ai/"), "secret-token")


class ClientTest(unittest.TestCase):
    def test_unauthenticated_call_says_what_to_do(self):
        with self.assertRaises(VroxyError) as ctx:
            Client(host="https://x.test", token=None).me()

        self.assertIn("vroxy login", str(ctx.exception))

    def test_a_401_is_reported_as_a_stale_token_not_a_raw_code(self):
        client = Client(host="https://x.test", token="old")
        with mock.patch("urllib.request.urlopen", side_effect=_http_error(401, {})):
            with self.assertRaises(VroxyError) as ctx:
                client.me()

        self.assertIn("vroxy login", str(ctx.exception))
        self.assertEqual(ctx.exception.status, 401)

    def test_an_api_error_message_survives(self):
        client = Client(host="https://x.test", token="t")
        payload = {"error": "forbidden", "code": "email_unverified"}
        with mock.patch("urllib.request.urlopen", side_effect=_http_error(403, payload)):
            with self.assertRaises(VroxyError) as ctx:
                client.me()

        self.assertEqual(str(ctx.exception), "forbidden")
        self.assertEqual(ctx.exception.code, "email_unverified")

    def test_a_non_json_body_does_not_crash_the_parser(self):
        client = Client(host="https://x.test", token="t")
        err = urllib.error.HTTPError("http://x", 502, "bad", {}, BytesIO(b"<html>nope"))
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(VroxyError) as ctx:
                client.me()

        self.assertIn("502", str(ctx.exception))

    def test_bearer_header_is_sent(self):
        from vroxy_cli.client import USER_AGENT

        client = Client(host="https://x.test", token="tok123")
        seen = {}

        def capture(req, timeout=None):
            seen["auth"] = req.get_header("Authorization")
            seen["ua"] = req.get_header("User-agent") or req.get_header("User-Agent")
            return _response({"user": {}})

        with mock.patch("urllib.request.urlopen", side_effect=capture):
            client.me()

        self.assertEqual(seen["auth"], "Bearer tok123")
        self.assertEqual(seen["ua"], USER_AGENT)


class WorkspaceResolutionTest(unittest.TestCase):
    def resolve(self, rows, workspace):
        client = Client(host="https://x.test", token="t")
        client.workspaces = mock.MagicMock(return_value=rows)
        return client._resolve_workspace(workspace)

    def test_a_hashid_passes_through_unchanged(self):
        rows = [{"hashid": "fudmnx3e", "name": "Brevitas"}]
        self.assertEqual(self.resolve(rows, "fudmnx3e"), "fudmnx3e")

    def test_an_exact_name_resolves_to_its_hashid(self):
        rows = [{"hashid": "fudmnx3e", "name": "Brevitas"}]
        self.assertEqual(self.resolve(rows, "Brevitas"), "fudmnx3e")

    def test_the_name_match_is_case_insensitive(self):
        rows = [{"hashid": "fudmnx3e", "name": "Brevitas"}]
        self.assertEqual(self.resolve(rows, "brevitas"), "fudmnx3e")
        self.assertEqual(self.resolve(rows, "BREVITAS"), "fudmnx3e")

    def test_a_hashid_beats_a_name_spelled_the_same(self):
        rows = [{"hashid": "abc12345", "name": "abc12345"}]
        self.assertEqual(self.resolve(rows, "abc12345"), "abc12345")

    def test_an_ambiguous_name_lists_the_candidates(self):
        rows = [
            {"hashid": "a", "name": "Movie Calendar"},
            {"hashid": "b", "name": "movie calendar"},
        ]
        with self.assertRaises(VroxyError) as ctx:
            self.resolve(rows, "MOVIE CALENDAR")
        self.assertIn("2 workspaces", str(ctx.exception))

    def test_an_unknown_name_passes_through_for_the_server_to_refuse(self):
        rows = [{"hashid": "a", "name": "Vroxy"}]
        self.assertEqual(self.resolve(rows, "nope"), "nope")


class CliTest(unittest.TestCase):
    def test_an_error_exits_nonzero_rather_than_raising(self):
        with mock.patch("vroxy_cli.cli._client") as fake:
            fake.return_value.workspaces.side_effect = VroxyError("nope")
            code = main(["workspaces"])

        self.assertEqual(code, 1)

    def test_json_output_is_machine_readable(self):
        rows = [{"hashid": "ws1", "name": "Acme", "role": "owner"}]
        with mock.patch("vroxy_cli.cli._client") as fake:
            fake.return_value.workspaces.return_value = rows
            with mock.patch("builtins.print") as printed:
                code = main(["--json", "workspaces"])

        self.assertEqual(code, 0)
        self.assertEqual(json.loads(printed.call_args[0][0]), rows)


class ManagementCommandsTest(unittest.TestCase):
    def run_cli(self, argv):
        with mock.patch("vroxy_cli.cli._client") as fake:
            with mock.patch("builtins.print"):
                code = main(argv)
        return code, fake.return_value

    def test_docs_create_reads_stdin_when_the_body_is_a_dash(self):
        with mock.patch("sys.stdin", StringIO("# Refunds\n14 days.")):
            code, client = self.run_cli(["docs", "ws1", "create", "Refunds", "--body", "-"])

        self.assertEqual(code, 0)
        client.create_doc.assert_called_once_with("ws1", title="Refunds", body_md="# Refunds\n14 days.")

    def test_docs_create_without_a_body_refuses_rather_than_posting_an_empty_one(self):
        code, client = self.run_cli(["docs", "ws1", "create", "Refunds"])

        self.assertEqual(code, 1)
        client.create_doc.assert_not_called()

    def test_docs_edit_with_nothing_to_change_refuses(self):
        code, client = self.run_cli(["docs", "ws1", "edit", "d1"])

        self.assertEqual(code, 1)
        client.update_doc.assert_not_called()

    def test_unpublish_is_the_publish_call_with_published_false(self):
        _, client = self.run_cli(["docs", "ws1", "unpublish", "d1"])

        client.publish_doc.assert_called_once_with("ws1", "d1", published=False)

    def test_member_management_commands_call_the_client(self):
        _, client = self.run_cli(["members", "ws1", "invite", "a@b.test", "--role", "operator"])
        client.invite_member.assert_called_once_with("ws1", "a@b.test", "operator")

        _, client = self.run_cli(["members", "ws1", "role", "7", "--role", "admin"])
        client.update_member.assert_called_once_with("ws1", "7", "admin")

        _, client = self.run_cli(["members", "ws1", "remove", "7"])
        client.remove_member.assert_called_once_with("ws1", "7")

        _, client = self.run_cli(["members", "ws1", "revoke", "inv1"])
        client.revoke_invite.assert_called_once_with("ws1", "inv1")

    def test_workspace_and_room_creation_call_the_client(self):
        _, client = self.run_cli(["workspaces", "create", "Acme"])
        client.create_workspace.assert_called_once_with("Acme")

        _, client = self.run_cli(["workspaces", "rename", "ws1", "--name", "New", "--slug", "new"])
        client.rename_workspace.assert_called_once_with("ws1", name="New", slug="new")

        _, client = self.run_cli(["rooms", "ws1", "create", "general", "--topic", "Stuff"])
        client.create_room.assert_called_once_with("ws1", "general", topic="Stuff")

    def test_members_list_still_works(self):
        _, client = self.run_cli(["members", "ws1", "list"])

        client.members.assert_called_once_with("ws1")

    def test_enable_and_disable_are_explicit_not_a_flip(self):
        _, client = self.run_cli(["tools", "ws1", "disable", "t1"])

        client.toggle_tool.assert_called_once_with("ws1", "t1", enabled=False)

    def test_tool_params_parse_into_name_and_description(self):
        _, client = self.run_cli([
            "tools", "ws1", "create", "search_listings",
            "--label", "Search", "--description", "Find listings.",
            "--url", "https://x.test/s?q={query}",
            "--param", "query=what to search for",
        ])

        self.assertEqual(
            client.create_tool.call_args.kwargs["params"],
            [{"name": "query", "description": "what to search for"}],
        )

    def test_a_param_with_no_name_is_refused(self):
        code, client = self.run_cli([
            "tools", "ws1", "create", "search_listings",
            "--label", "Search", "--description", "Find listings.",
            "--url", "https://x.test/s", "--param", "=orphaned",
        ])

        self.assertEqual(code, 1)
        client.create_tool.assert_not_called()


class ReadCommandsTest(unittest.TestCase):
    def run_cli(self, argv, **returns):
        with mock.patch("vroxy_cli.cli._client") as fake:
            for name, value in returns.items():
                getattr(fake.return_value, name).return_value = value
            with mock.patch("builtins.print") as printed:
                code = main(argv)
        return code, fake.return_value, printed

    def test_errors_list_passes_source_and_page(self):
        code, client, _ = self.run_cli(
            ["errors", "ws1", "list", "--source", "js", "--page", "2"], errors={"errors": []}
        )

        self.assertEqual(code, 0)
        client.errors.assert_called_once_with("ws1", source="js", page=2)

    def test_errors_show_asks_for_the_fingerprint(self):
        code, client, printed = self.run_cli(
            ["errors", "ws1", "show", "abc123"],
            error={"error": {"error_class": "TypeError", "backtrace": ["a.js:1"]}, "occurrences": []},
        )

        self.assertEqual(code, 0)
        client.error.assert_called_once_with("ws1", "abc123", page=None)
        self.assertIn("TypeError", printed.call_args_list[0][0][0])

    def test_usage_prints_unlimited_for_a_missing_limit(self):
        payload = {
            "plan": {"name": "Free", "price_label": "$0"},
            "enforced": True,
            "metrics": [{"metric": "docs", "label": "Documents", "used": 3, "limit": None}],
            "features": [],
        }
        code, client, printed = self.run_cli(["usage", "ws1"], usage=payload)

        self.assertEqual(code, 0)
        client.usage.assert_called_once_with("ws1")
        lines = [c[0][0] for c in printed.call_args_list]
        self.assertIn("  Documents: 3 / unlimited", lines)

    def test_visitors_list_maps_flags_to_the_api(self):
        code, client, _ = self.run_cli(
            ["visitors", "ws1", "list", "--identity", "identified", "--active"],
            visitors={"visitors": []},
        )

        self.assertEqual(code, 0)
        client.visitors.assert_called_once_with("ws1", identity="identified", active=True, page=None)

    def test_visitors_identity_outside_the_choices_never_reaches_the_server(self):
        with self.assertRaises(SystemExit):
            main(["visitors", "ws1", "list", "--identity", "everyone"])

    def test_visitors_show(self):
        _, client, _ = self.run_cli(["visitors", "ws1", "show", "vst1"], visitor={"visitor": {}})

        client.visitor.assert_called_once_with("ws1", "vst1")

    def test_targets_prints_repo_policy_and_agent(self):
        payload = {"targets": [{
            "name": "vroxy_web", "online": True,
            "repo": {"full_name": "acme/web"}, "agent": {"name": "Claude Code"},
            "effective": {"policy": "always_pr", "base_ref": "master"},
        }]}
        code, client, printed = self.run_cli(["targets", "ws1"], targets=payload)

        self.assertEqual(code, 0)
        client.targets.assert_called_once_with("ws1", page=None)
        line = printed.call_args_list[0][0][0]
        for part in ("vroxy_web", "acme/web", "master", "always_pr", "Claude Code", "online"):
            self.assertIn(part, line)

    def test_agents_prints_status_and_surfaces_a_harness_problem(self):
        payload = {"agents": [{
            "name": "Brevitas", "kind": "vroxy_dispatch", "online": True, "default": True,
            "version": "2.1.0", "harness": "Claude Code 2.1.0", "code_root": "/home/ubuntu/code/brevitas",
            "harnesses": [{"id": "claude", "active": True, "healthy": False,
                           "problem": "project directory is missing"}],
        }]}
        code, client, printed = self.run_cli(["agents", "ws1"], agents=payload)

        self.assertEqual(code, 0)
        client.agents.assert_called_once_with("ws1")
        lines = [c[0][0] for c in printed.call_args_list]
        self.assertIn("Brevitas (vroxy_dispatch)  [online]  v2.1.0  Claude Code 2.1.0  (default)", lines)
        self.assertIn("  code_root: /home/ubuntu/code/brevitas", lines)
        self.assertIn("  problem: project directory is missing", lines)

    def test_agents_with_none_prints_an_empty_note(self):
        code, client, printed = self.run_cli(["agents", "ws1"], agents={"agents": []})
        self.assertEqual(code, 0)
        self.assertIn("No dispatch agents.", [c[0][0] for c in printed.call_args_list])

    def test_json_flag_returns_the_raw_payload(self):
        payload = {"targets": [], "meta": {"total_pages": 1}}
        _, _, printed = self.run_cli(["--json", "targets", "ws1"], targets=payload)

        self.assertEqual(json.loads(printed.call_args[0][0]), payload)


class SessionCommandsTest(unittest.TestCase):
    def setUp(self):
        self.dir = __import__("pathlib").Path(tempfile.mkdtemp())
        for name, value in (("CONFIG_DIR", self.dir), ("CREDENTIALS", self.dir / "credentials.json")):
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def route(self, responses):
        calls = []

        def fake(req, timeout=None):
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            calls.append((path, req.headers.get("Authorization")))
            outcome = responses[path]
            if isinstance(outcome, Exception):
                raise outcome
            return _response(outcome)

        return calls, mock.patch("urllib.request.urlopen", side_effect=fake)

    def test_logout_revokes_the_token_before_forgetting_it(self):
        config.save("https://x.test", "old-token")
        calls, patched = self.route({"/logout": {"ok": True}})
        with patched, mock.patch("builtins.print"):
            code = main(["logout"])

        self.assertEqual(code, 0)
        self.assertEqual(calls, [("/logout", "Bearer old-token")])
        self.assertFalse(config.CREDENTIALS.exists())

    def test_logout_still_forgets_the_token_when_the_server_is_unreachable_and_says_so(self):
        config.save("https://x.test", "old-token")
        _, patched = self.route({"/logout": urllib.error.URLError("down")})
        err = StringIO()
        with patched, mock.patch("sys.stdout", StringIO()), mock.patch("sys.stderr", err):
            code = main(["logout"])

        self.assertEqual(code, 0)
        self.assertFalse(config.CREDENTIALS.exists())
        self.assertIn("could not be revoked", err.getvalue())

    def test_logout_treats_an_already_revoked_token_as_revoked(self):
        config.save("https://x.test", "old-token")
        _, patched = self.route({"/logout": _http_error(401, {})})
        out, err = StringIO(), StringIO()
        with patched, mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            main(["logout"])

        self.assertIn("token(s) are revoked", out.getvalue())
        self.assertEqual("", err.getvalue())

    def test_logout_with_nothing_saved_calls_nothing(self):
        calls, patched = self.route({})
        with patched, mock.patch("builtins.print"):
            self.assertEqual(main(["logout"]), 0)
        self.assertEqual(calls, [])

    def test_login_revokes_the_previously_saved_token(self):
        config.save("https://x.test", "old-token")
        calls, patched = self.route({
            "/device/authorize": {"device_code": "dc", "verification_uri": "https://x.test/device?code=ABCD-1234"},
            "/device/token": {"token": "new-token", "user": {"email": "a@b.co"}},
            "/logout": {"ok": True},
        })
        with patched, mock.patch("builtins.input", return_value="ABCD-1234"), mock.patch("builtins.print"):
            code = main(["--host", "https://x.test", "login"])

        self.assertEqual(code, 0)
        self.assertEqual(
            calls,
            [("/device/authorize", None), ("/device/token", None), ("/logout", "Bearer old-token")],
        )
        self.assertEqual(config.token_for("https://x.test"), "new-token")

    def test_a_failed_login_leaves_the_previous_token_alone(self):
        config.save("https://x.test", "old-token")
        calls, patched = self.route({
            "/device/authorize": {"device_code": "dc", "verification_uri": "https://x.test/device"},
            "/device/token": _http_error(400, {"error": "Sign-in not approved yet.", "code": "authorization_pending"}),
        })
        with patched, mock.patch("builtins.input", return_value="ABCD-1234"), mock.patch("sys.stderr", StringIO()):
            code = main(["--host", "https://x.test", "login"])

        self.assertEqual(code, 1)
        self.assertEqual([path for path, _ in calls], ["/device/authorize", "/device/token"])
        self.assertEqual(config.token_for("https://x.test"), "old-token")

    def test_login_still_succeeds_when_the_old_token_cannot_be_revoked(self):
        config.save("https://x.test", "old-token")
        _, patched = self.route({
            "/device/authorize": {"device_code": "dc", "verification_uri": "https://x.test/device"},
            "/device/token": {"token": "new-token", "user": {"email": "a@b.co"}},
            "/logout": urllib.error.URLError("down"),
        })
        err = StringIO()
        with patched, mock.patch("builtins.input", return_value="ABCD-1234"), \
                mock.patch("sys.stdout", StringIO()), mock.patch("sys.stderr", err):
            code = main(["--host", "https://x.test", "login"])

        self.assertEqual(code, 0)
        self.assertEqual(config.token_for("https://x.test"), "new-token")
        self.assertIn("Couldn't revoke the previous token", err.getvalue())


class ReadClientTest(unittest.TestCase):
    def capture(self, call):
        seen = {}

        def fake(req, timeout=None):
            seen["url"] = req.full_url
            seen["body"] = json.loads(req.data) if req.data else None
            return _response({})

        with mock.patch("urllib.request.urlopen", side_effect=fake):
            call(Client(host="https://x.test", token="t"))
        return seen

    def test_device_authorize_asks_for_an_agent_token_not_a_phone_one(self):
        seen = self.capture(lambda c: c.device_authorize(device="laptop"))

        self.assertEqual(seen["url"], "https://x.test/api/mobile/v1/device/authorize")
        self.assertEqual(seen["body"]["client"], "cli")
        self.assertEqual(seen["body"]["device_model"], "laptop")

    def test_mobile_device_authorize_asks_for_a_mobile_token(self):
        seen = self.capture(lambda c: c.device_authorize(mobile=True))

        self.assertEqual(seen["url"], "https://x.test/api/mobile/v1/device/authorize")
        self.assertEqual(seen["body"]["client"], "mobile")
        self.assertNotIn("device_model", seen["body"])

    def test_write_endpoints_use_the_mobile_token(self):
        seen = {}

        def fake(req, timeout=None):
            seen["auth"] = req.get_header("Authorization")
            seen["url"] = req.full_url
            seen["body"] = json.loads(req.data) if req.data else None
            return _response({})

        client = Client(host="https://x.test", token="agent", mobile_token="mobile")
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            client.create_workspace("Acme")

        self.assertEqual(seen["auth"], "Bearer mobile")
        self.assertEqual(seen["url"], "https://x.test/api/mobile/v1/workspaces")
        self.assertEqual(seen["body"], {"name": "Acme"})

    def test_a_mobile_write_without_a_mobile_token_says_to_login_mobile(self):
        client = Client(host="https://x.test", token="agent")
        with self.assertRaises(VroxyError) as ctx:
            client.create_workspace("Acme")

        self.assertIn("vroxy login --mobile", str(ctx.exception))

    def test_create_agent_hits_the_create_route_with_the_mobile_token(self):
        seen = {}

        def fake(req, timeout=None):
            seen["method"] = req.get_method()
            seen["url"] = req.full_url
            seen["auth"] = req.get_header("Authorization")
            seen["body"] = json.loads(req.data) if req.data else None
            return _response({})

        client = Client(host="https://x.test", token="agent", mobile_token="mobile")
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            client.create_agent("ws1", "web")

        self.assertEqual("POST", seen["method"])
        self.assertEqual("https://x.test/api/mobile/v1/workspaces/ws1/dispatch", seen["url"])
        self.assertEqual("Bearer mobile", seen["auth"])
        self.assertEqual(
            {"dispatch_agent": {"name": "web", "kind": "vroxy_dispatch", "min_role": "admin"}},
            seen["body"],
        )

    def test_remove_agent_hits_the_destroy_route_with_the_mobile_token(self):
        seen = {}

        def fake(req, timeout=None):
            seen["method"] = req.get_method()
            seen["url"] = req.full_url
            seen["auth"] = req.get_header("Authorization")
            return _response({})

        client = Client(host="https://x.test", token="agent", mobile_token="mobile")
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            client.remove_agent("ws1", "a1")

        self.assertEqual("DELETE", seen["method"])
        self.assertEqual("https://x.test/api/mobile/v1/workspaces/ws1/dispatch/a1", seen["url"])
        self.assertEqual("Bearer mobile", seen["auth"])

    def test_read_endpoints_hit_the_workspace_paths(self):
        cases = [
            (lambda c: c.errors("ws1", source="js", page=2), "/workspaces/ws1/errors?source=js&page=2"),
            (lambda c: c.error("ws1", "a/b"), "/workspaces/ws1/errors/a%2Fb"),
            (lambda c: c.usage("ws1"), "/workspaces/ws1/usage"),
            (lambda c: c.visitors("ws1", active=True), "/workspaces/ws1/visitors?active=yes"),
            (lambda c: c.visitor("ws1", "vst1"), "/workspaces/ws1/visitors/vst1"),
            (lambda c: c.targets("ws1"), "/workspaces/ws1/dispatch_targets"),
            (lambda c: c.agents("ws1"), "/workspaces/ws1/dispatch"),
        ]
        for call, path in cases:
            self.assertEqual(self.capture(call)["url"], f"https://x.test/api/mobile/v1{path}")


class _HeaderResponse(BytesIO):
    def __init__(self, payload, headers):
        super().__init__(json.dumps(payload).encode())
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class VersionHeaderTest(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        self.dir = Path(tempfile.mkdtemp())
        for name, value in (("CONFIG_DIR", self.dir),
                            ("CREDENTIALS", self.dir / "credentials.json")):
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.seen = []

    def serve(self, latest):
        def fake(req, timeout=None):
            self.seen.append(req)
            headers = {"X-Vroxy-Client-Latest": latest} if latest else {}
            return _HeaderResponse({"workspaces": []}, headers)
        return mock.patch("urllib.request.urlopen", side_effect=fake)

    def run_cli(self, latest, now=None):
        out, err = StringIO(), StringIO()
        config.save("https://x.test", "tok")
        clock = mock.patch("vroxy_cli.client.time.time", return_value=now or 1_000_000.0)
        with self.serve(latest), clock, mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            main(["--json", "workspaces"])
        return out.getvalue(), err.getvalue()

    def test_every_request_names_the_client_and_its_version(self):
        with self.serve(None):
            Client(host="https://x.test", token="t").workspaces()
        from vroxy_cli.version import VERSION
        self.assertEqual(self.seen[0].get_header("X-vroxy-client"), f"vroxy-cli/{VERSION}")

    def test_the_header_rides_unauthenticated_calls_too(self):
        with self.serve(None):
            Client(host="https://x.test").device_authorize()
        self.assertTrue(self.seen[0].get_header("X-vroxy-client").startswith("vroxy-cli/"))

    def test_a_newer_release_is_announced_once_on_stderr_never_stdout(self):
        out, err = self.run_cli("99.0.0")

        self.assertIn("vroxy 99.0.0 is available (you have", err)
        self.assertIn("update the vroxy_dispatch checkout", err)
        self.assertEqual(1, len(err.strip().splitlines()))
        self.assertNotIn("available", out)
        json.loads(out)

        _, again = self.run_cli("99.0.0", now=1_000_000.0 + 3600)
        self.assertEqual("", again, "once per 24h, not once per command")

        _, next_day = self.run_cli("99.0.0", now=1_000_000.0 + 24 * 3600 + 1)
        self.assertIn("99.0.0 is available", next_day)

    def test_the_remembered_notice_is_not_world_readable(self):
        self.run_cli("99.0.0")
        mode = stat.S_IMODE(os.stat(config.notice_path()).st_mode)
        self.assertEqual(mode, 0o600, f"notice file was {oct(mode)}")

    def test_same_or_older_or_garbage_says_nothing(self):
        from vroxy_cli.version import VERSION
        for latest in (VERSION, "0.0.1", "not-a-version", "1.2", ""):
            _, err = self.run_cli(latest)
            self.assertEqual("", err, latest)
        self.assertFalse(config.notice_path().exists())

    def test_a_malformed_header_is_ignored_not_a_crash(self):
        for latest in ("1.2.\u00b2", "\u0661.\u0662.\u0663", "9" * 5000 + ".0.0x", "1..2", " "):
            out, err = self.run_cli(latest)
            self.assertEqual("", err, repr(latest[:20]))
            json.loads(out)

    def test_a_failure_writing_the_notice_never_breaks_the_command(self):
        with mock.patch.object(config, "save_notice", side_effect=RuntimeError("disk")):
            out, err = self.run_cli("99.0.0")
        json.loads(out)
        self.assertNotIn("Traceback", err)

    def test_an_error_response_can_still_carry_the_notice(self):
        headers = {"X-Vroxy-Client-Latest": "99.0.0"}
        error = urllib.error.HTTPError("http://x", 403, "err", headers,
                                       BytesIO(json.dumps({"error": "nope"}).encode()))
        err = StringIO()
        with mock.patch("urllib.request.urlopen", side_effect=error), mock.patch("sys.stderr", err):
            with self.assertRaises(VroxyError):
                Client(host="https://x.test", token="t").me()
        self.assertIn("99.0.0 is available", err.getvalue())



class _IsolatedConfig(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        self.dir = Path(tempfile.mkdtemp())
        for name, value in (("CONFIG_DIR", self.dir),
                            ("CREDENTIALS", self.dir / "credentials.json")):
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        for key in ("VROXY_HOST", "VROXY_TOKEN", "VROXY_PASSWORD"):
            os.environ.pop(key, None)
        self.requests = []

    def serve(self, payload=None, error=None):
        def fake(req, timeout=None):
            self.requests.append(req)
            if error is not None:
                raise error
            return _response(payload if payload is not None else {})
        return mock.patch("urllib.request.urlopen", side_effect=fake)

    def run_main(self, argv, payload=None, error=None, stdin=None):
        out, err = StringIO(), StringIO()
        patches = [self.serve(payload, error), mock.patch("sys.stdout", out),
                   mock.patch("sys.stderr", err)]
        if stdin is not None:
            patches.append(mock.patch("sys.stdin", StringIO(stdin)))
        for p in patches:
            p.start()
        try:
            code = main(argv)
        finally:
            for p in reversed(patches):
                p.stop()
        return code, out.getvalue(), err.getvalue()


class AgentTokenRefusedTest(_IsolatedConfig):
    REFUSED = {"error": "Agent tokens can't use this endpoint", "code": "agent_token_refused"}

    def test_a_refused_agent_token_says_so_on_stderr_and_exits_nonzero(self):
        config.save("https://x.test", "agent-tok")
        code, out, err = self.run_main(["members", "ws1", "list"],
                                       error=_http_error(403, self.REFUSED))
        self.assertEqual(1, code)
        self.assertEqual("", out)
        self.assertEqual("vroxy: Agent tokens can't use this endpoint\n", err)

    def test_json_mode_keeps_stdout_empty_on_a_refusal(self):
        config.save("https://x.test", "agent-tok")
        code, out, err = self.run_main(["--json", "members", "ws1", "list"],
                                       error=_http_error(403, self.REFUSED))
        self.assertEqual(1, code)
        self.assertEqual("", out, "a script parsing stdout must never read an error as data")
        self.assertIn("Agent tokens can't use this endpoint", err)

    def test_the_refusal_code_survives_for_callers_of_the_client(self):
        with self.serve(error=_http_error(403, self.REFUSED)):
            with self.assertRaises(VroxyError) as cm:
                Client(host="https://x.test", token="t").members("ws1")
        self.assertEqual(403, cm.exception.status)
        self.assertEqual("agent_token_refused", cm.exception.code)

    def test_a_refused_logout_is_not_mistaken_for_a_revoked_token(self):
        config.save("https://x.test", "agent-tok")
        code, out, err = self.run_main(["logout"], error=_http_error(403, self.REFUSED))
        self.assertEqual(0, code)
        self.assertFalse(config.CREDENTIALS.exists())
        self.assertIn("could not be revoked", err)
        self.assertNotIn("the token is revoked", out)


class RequestShapeTest(unittest.TestCase):
    def capture(self, call):
        seen = {}

        def fake(req, timeout=None):
            seen["method"] = req.get_method()
            seen["path"] = req.full_url.split("/api/mobile/v1", 1)[1]
            seen["body"] = json.loads(req.data) if req.data else None
            seen["auth"] = req.get_header("Authorization")
            seen["timeout"] = timeout
            return _response({})

        with mock.patch("urllib.request.urlopen", side_effect=fake):
            call(Client(host="https://x.test/", token="t"))
        return seen

    def test_every_client_call_hits_the_documented_route(self):
        cases = [
            (lambda c: c.logout(), "POST", "/logout", None),
            (lambda c: c.me(), "GET", "/me", None),
            (lambda c: c.workspaces(), "GET", "/workspaces", None),
            (lambda c: c.rooms("ws1"), "GET", "/workspaces/ws1/rooms", None),
            (lambda c: c.messages("ws1", "rm1", limit="5"), "GET",
             "/workspaces/ws1/rooms/rm1/messages?limit=5", None),
            (lambda c: c.post_message("ws1", "rm1", "hi"), "POST",
             "/workspaces/ws1/rooms/rm1/messages", {"body": "hi"}),
            (lambda c: c.dispatch_status("ws1"), "GET", "/workspaces/ws1/dispatch_status", None),
            (lambda c: c.docs("ws1"), "GET", "/workspaces/ws1/docs", None),
            (lambda c: c.docs("ws1", status="draft", q="refund policy"), "GET",
             "/workspaces/ws1/docs?status=draft&q=refund+policy", None),
            (lambda c: c.doc("ws1", "d1"), "GET", "/workspaces/ws1/docs/d1", None),
            (lambda c: c.create_doc("ws1", title="T", body_md="B"), "POST",
             "/workspaces/ws1/docs", {"doc": {"title": "T", "body_md": "B"}}),
            (lambda c: c.update_doc("ws1", "d1", title=None, body_md="B"), "PATCH",
             "/workspaces/ws1/docs/d1", {"doc": {"body_md": "B"}}),
            (lambda c: c.publish_doc("ws1", "d1"), "POST", "/workspaces/ws1/docs/d1/publish", None),
            (lambda c: c.publish_doc("ws1", "d1", published=False), "POST",
             "/workspaces/ws1/docs/d1/unpublish", None),
            (lambda c: c.delete_doc("ws1", "d1"), "DELETE", "/workspaces/ws1/docs/d1", None),
            (lambda c: c.members("ws1"), "GET", "/workspaces/ws1/members", None),
            (lambda c: c.tools("ws1"), "GET", "/workspaces/ws1/tools", None),
            (lambda c: c.tool("ws1", "t1"), "GET", "/workspaces/ws1/tools/t1", None),
            (lambda c: c.create_tool("ws1", name="n", kind="link", follow_origin=None), "POST",
             "/workspaces/ws1/tools", {"tool": {"name": "n", "kind": "link"}}),
            (lambda c: c.update_tool("ws1", "t1", label="L"), "PATCH",
             "/workspaces/ws1/tools/t1", {"tool": {"label": "L"}}),
            (lambda c: c.toggle_tool("ws1", "t1"), "POST", "/workspaces/ws1/tools/t1/toggle", None),
            (lambda c: c.toggle_tool("ws1", "t1", enabled=True), "POST",
             "/workspaces/ws1/tools/t1/toggle", {"enabled": True}),
            (lambda c: c.toggle_tool("ws1", "t1", enabled=False), "POST",
             "/workspaces/ws1/tools/t1/toggle", {"enabled": False}),
            (lambda c: c.delete_tool("ws1", "t1"), "DELETE", "/workspaces/ws1/tools/t1", None),
            (lambda c: c.search_rooms("ws1", "a&b=c #d"), "GET",
             "/workspaces/ws1/rooms/search?q=a%26b%3Dc+%23d&limit=20", None),
            (lambda c: c.chats("ws1"), "GET", "/workspaces/ws1/chats?filter=open", None),
            (lambda c: c.chats("ws1", filter="all", q="x", page=2), "GET",
             "/workspaces/ws1/chats?filter=all&q=x&page=2", None),
            (lambda c: c.chat("ws1", "c1"), "GET", "/workspaces/ws1/chats/c1", None),
            (lambda c: c.error("ws1", "fp 1", page=3), "GET",
             "/workspaces/ws1/errors/fp%201?page=3", None),
            (lambda c: c.visitors("ws1", identity="anonymous"), "GET",
             "/workspaces/ws1/visitors?identity=anonymous", None),
            (lambda c: c.targets("ws1", page=2), "GET",
             "/workspaces/ws1/dispatch_targets?page=2", None),
            (lambda c: c.agents("ws1"), "GET", "/workspaces/ws1/dispatch", None),
        ]
        for call, method, path, body in cases:
            with self.subTest(path=path, method=method):
                seen = self.capture(call)
                self.assertEqual(method, seen["method"])
                self.assertEqual(path, seen["path"])
                self.assertEqual(body, seen["body"])
                self.assertEqual("Bearer t", seen["auth"])

    def test_no_call_waits_longer_than_the_ninety_second_ceiling(self):
        self.assertLessEqual(self.capture(lambda c: c.me())["timeout"], 90)

    def test_a_non_numeric_limit_is_refused_before_any_request(self):
        with mock.patch("urllib.request.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                Client(host="https://x.test", token="t").messages("ws1", "rm1", limit="5; drop")
        urlopen.assert_not_called()

    def test_device_authorize_is_the_one_call_that_carries_no_bearer(self):
        seen = self.capture(lambda c: c.device_authorize())
        self.assertIsNone(seen["auth"])
        self.assertEqual({"client": "cli"}, seen["body"])

    def test_an_unreachable_host_is_named_in_the_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("refused")):
            with self.assertRaises(VroxyError) as cm:
                Client(host="https://down.test", token="t").me()
        self.assertIn("Could not reach https://down.test", str(cm.exception))
        self.assertIn("refused", str(cm.exception))

    def test_a_json_array_body_is_wrapped_not_crashed_on(self):
        from vroxy_cli.client import _safe_json
        self.assertEqual({"data": [1, 2]}, _safe_json("[1, 2]"))
        self.assertEqual({}, _safe_json(""))
        self.assertEqual({}, _safe_json("<html>"))


class HostAndTokenResolutionTest(_IsolatedConfig):
    def test_the_saved_host_and_token_are_used_by_default(self):
        config.save("https://saved.test", "saved-tok")
        self.run_main(["workspaces"], payload={"workspaces": []})
        self.assertTrue(self.requests[0].full_url.startswith("https://saved.test/api/mobile/v1/"))
        self.assertEqual("Bearer saved-tok", self.requests[0].get_header("Authorization"))

    def test_a_token_is_never_sent_to_a_host_it_was_not_minted_for(self):
        config.save("https://saved.test", "saved-tok")
        code, out, err = self.run_main(["--host", "https://other.test", "workspaces"])
        self.assertEqual(1, code)
        self.assertEqual([], self.requests, "no request at all, let alone one with the token")
        self.assertIn("vroxy login", err)

    def test_vroxy_host_env_is_honoured_the_same_way(self):
        config.save("https://saved.test", "saved-tok")
        os.environ["VROXY_HOST"] = "https://other.test"
        code, _, _ = self.run_main(["workspaces"])
        self.assertEqual(1, code)
        self.assertEqual([], self.requests)

    def test_an_explicit_vroxy_token_wins_over_the_saved_one(self):
        config.save("https://saved.test", "saved-tok")
        os.environ["VROXY_TOKEN"] = "env-tok"
        self.run_main(["workspaces"], payload={"workspaces": []})
        self.assertEqual("Bearer env-tok", self.requests[0].get_header("Authorization"))

    def test_nothing_saved_and_nothing_in_the_env_asks_you_to_log_in(self):
        code, out, err = self.run_main(["whoami"])
        self.assertEqual(1, code)
        self.assertEqual("", out)
        self.assertEqual("vroxy: Not signed in. Run: vroxy login\n", err)


class ConfigFileModeTest(_IsolatedConfig):
    def test_an_existing_world_readable_credentials_file_is_tightened(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        config.CREDENTIALS.write_text("{}")
        os.chmod(config.CREDENTIALS, 0o644)
        config.save("https://x.test", "tok")
        self.assertEqual(0o600, stat.S_IMODE(os.stat(config.CREDENTIALS).st_mode))

    def test_an_existing_world_readable_notice_file_is_tightened(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        config.notice_path().write_text("{}")
        os.chmod(config.notice_path(), 0o644)
        config.save_notice({"shown_at": 1})
        self.assertEqual(0o600, stat.S_IMODE(os.stat(config.notice_path()).st_mode))

    def test_a_corrupt_credentials_file_reads_as_signed_out(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        config.CREDENTIALS.write_text("{not json")
        self.assertEqual({}, config.load())
        self.assertIsNone(config.token_for("https://x.test"))

    def test_a_notice_file_that_is_not_an_object_is_ignored(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        config.notice_path().write_text("[1, 2]")
        self.assertEqual({}, config.load_notice())

    def test_clear_with_nothing_saved_is_not_an_error(self):
        self.assertFalse(config.clear())


class LoginSafetyTest(_IsolatedConfig):
    def run_login(self, argv, authorize=None, token=None, token_error=None, code="ABCD-1234"):
        authorize = authorize or {"device_code": "dc123", "verification_uri": "https://x.test/device?code=ABCD-1234"}
        routes = {
            "/device/authorize": authorize,
            "/device/token": token if token is not None else _http_error(400, token_error or {"error": "nope"}),
        }

        def fake(req, timeout=None):
            self.requests.append(req)
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            outcome = routes.get(path)
            if outcome is None:
                return _response({"ok": True})
            if isinstance(outcome, Exception):
                raise outcome
            return _response(outcome)

        out, err = StringIO(), StringIO()
        with mock.patch("urllib.request.urlopen", side_effect=fake), \
                mock.patch("builtins.input", return_value=code), \
                mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code_ = main(argv)
        return code_, out.getvalue(), err.getvalue()

    def test_an_email_flag_does_not_exist(self):
        with mock.patch("sys.stderr", StringIO()):
            with self.assertRaises(SystemExit):
                main(["login", "--email", "a@b.co"])

    def test_a_password_flag_does_not_exist(self):
        with mock.patch("sys.stderr", StringIO()):
            with self.assertRaises(SystemExit):
                main(["login", "--password", "hunter2"])

    def test_the_code_is_read_from_the_prompt_not_argv(self):
        code_, _, _ = self.run_login(
            ["--host", "https://x.test", "login"],
            token={"token": "t", "user": {"email": "a@b.co"}}, code="PASTED-CODE",
        )
        self.assertEqual(0, code_)
        token_req = self.requests[-1]
        self.assertEqual("PASTED-CODE", json.loads(token_req.data)["code"])

    def test_a_login_that_returns_no_token_keeps_the_old_one_and_revokes_nothing(self):
        config.save("https://x.test", "old-tok")
        code_, _, err = self.run_login(
            ["--host", "https://x.test", "login"],
            token={"user": {"email": "a@b.co"}},
        )
        self.assertEqual(1, code_)
        self.assertIn("no token", err)
        self.assertEqual("old-tok", config.token_for("https://x.test"))

    def test_logging_in_again_with_the_same_token_does_not_revoke_it(self):
        config.save("https://x.test", "same-tok")
        code_, _, _ = self.run_login(
            ["--host", "https://x.test", "login"],
            token={"token": "same-tok", "user": {"email": "a@b.co"}},
        )
        self.assertEqual(0, code_)
        self.assertEqual(
            ["/device/authorize", "/device/token"],
            [r.full_url.split("/api/mobile/v1")[1] for r in self.requests],
        )

    def test_the_old_token_is_revoked_on_the_host_that_minted_it(self):
        config.save("https://old.test", "old-tok")
        self.run_login(
            ["--host", "https://new.test", "login"],
            token={"token": "new-tok", "user": {"email": "a@b.co"}},
        )
        revoke = self.requests[-1]
        self.assertTrue(revoke.full_url.startswith("https://old.test/"))
        self.assertEqual("Bearer old-tok", revoke.get_header("Authorization"))
        self.assertEqual("new-tok", config.token_for("https://new.test"))

    def test_the_saved_file_never_holds_the_device_or_user_code(self):
        self.run_login(
            ["--host", "https://x.test", "login"],
            token={"token": "t", "user": {"email": "a@b.co"}}, code="PASTED-CODE",
        )
        saved = config.CREDENTIALS.read_text()
        self.assertNotIn("dc123", saved)
        self.assertNotIn("PASTED-CODE", saved)

    def test_logout_revokes_on_the_saved_host_even_when_another_is_given(self):
        config.save("https://saved.test", "tok")
        self.run_main(["--host", "https://elsewhere.test", "logout"], payload={"ok": True})
        self.assertTrue(self.requests[0].full_url.startswith("https://saved.test/"))


class PostCommandTest(_IsolatedConfig):
    def setUp(self):
        super().setUp()
        config.save("https://x.test", "tok")

    def test_a_dash_reads_the_body_from_stdin(self):
        code, out, _ = self.run_main(["post", "ws1", "rm1", "-"], payload={"message": {}},
                                     stdin="  multi\nline  \n")
        self.assertEqual(0, code)
        self.assertEqual({"body": "multi\nline"}, json.loads(self.requests[-1].data))
        self.assertEqual("Posted.\n", out)

    def test_empty_stdin_posts_nothing(self):
        code, _, err = self.run_main(["post", "ws1", "rm1", "-"], stdin="   \n")
        self.assertEqual(1, code)
        self.assertEqual([], self.requests)
        self.assertIn("Nothing to post", err)

    def test_an_empty_argument_posts_nothing(self):
        code, _, _ = self.run_main(["post", "ws1", "rm1", ""])
        self.assertEqual(1, code)
        self.assertEqual([], self.requests)


class JsonPurityTest(_IsolatedConfig):
    COMMANDS = [
        (["whoami"], {"user": {"email": "a@b.co"}, "workspaces": []}),
        (["workspaces"], {"workspaces": [{"hashid": "ws1", "name": "Acme"}]}),
        (["rooms", "ws1"], {"rooms": [{"id": "rm1", "name": "general"}]}),
        (["read", "ws1", "rm1"], {"messages": [{"body": "hi", "created_at": "2026-01-01T00:00"}]}),
        (["dispatch", "ws1"], {"online": True, "summary": "ok"}),
        (["docs", "ws1", "list"], {"docs": [{"hashid": "d1", "title": "T"}]}),
        (["docs", "ws1", "show", "d1"], {"doc": {"title": "T", "body_md": "B"}}),
        (["members", "ws1", "list"], {"members": [], "invitations": []}),
        (["tools", "ws1", "list"], {"tools": [{"hashid": "t1", "name": "n"}]}),
        (["search", "ws1", "refund"], {"results": [{"body": "refund"}]}),
        (["chats", "ws1", "list"], {"chats": [{"id": "c1"}]}),
        (["errors", "ws1", "list"], {"errors": [], "meta": {"total_pages": 3}}),
        (["usage", "ws1"], {"plan": {"name": "Free"}, "metrics": []}),
        (["visitors", "ws1", "list"], {"visitors": [], "meta": {"total_pages": 2}}),
        (["targets", "ws1"], {"targets": []}),
    ]

    def test_json_mode_prints_one_parseable_document_and_nothing_else(self):
        config.save("https://x.test", "tok")
        for argv, payload in self.COMMANDS:
            with self.subTest(argv=argv):
                code, out, err = self.run_main(["--json", *argv], payload=payload)
                self.assertEqual(0, code, err)
                json.loads(out)
                self.assertEqual("", err)

    def test_plain_mode_renders_every_command_without_crashing(self):
        config.save("https://x.test", "tok")
        for argv, payload in self.COMMANDS:
            with self.subTest(argv=argv):
                code, out, err = self.run_main(argv, payload=payload)
                self.assertEqual(0, code, err)
                self.assertNotIn("Traceback", err)

    def test_a_multi_page_list_says_how_to_get_the_next_page(self):
        config.save("https://x.test", "tok")
        _, out, _ = self.run_main(["errors", "ws1", "list"], payload={
            "errors": [{"fingerprint": "fp1", "occurrences": 2, "message": "boom"}],
            "meta": {"current_page": 1, "total_pages": 3, "total_count": 70}})
        self.assertIn("page 1 of 3 (70 total)", out)


class InterruptTest(unittest.TestCase):
    def test_ctrl_c_exits_130_without_a_traceback(self):
        with mock.patch("vroxy_cli.cli._client") as fake:
            fake.return_value.workspaces.side_effect = KeyboardInterrupt
            self.assertEqual(130, main(["workspaces"]))


class WorkspaceNameResolutionCliTest(_IsolatedConfig):
    def serve_routes(self, routes):
        def fake(req, timeout=None):
            self.requests.append(req)
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            outcome = routes.get(path)
            if isinstance(outcome, Exception):
                raise outcome
            return _response(outcome if outcome is not None else {})

        return mock.patch("urllib.request.urlopen", side_effect=fake)

    def test_agents_resolves_the_workspace_name_case_insensitively(self):
        config.save("https://x.test", "tok")
        routes = {
            "/workspaces": {"workspaces": [{"hashid": "fudmnx3e", "name": "Brevitas", "role": "admin"}]},
            "/workspaces/fudmnx3e/dispatch": {"agents": []},
        }
        out, err = StringIO(), StringIO()
        with self.serve_routes(routes), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = main(["agents", "brevitas"])

        self.assertEqual(0, code, err.getvalue())
        self.assertEqual(
            [r.full_url.split("/api/mobile/v1")[1] for r in self.requests],
            ["/workspaces", "/workspaces/fudmnx3e/dispatch"],
        )

    def test_a_hashid_argument_skips_no_requests_and_works(self):
        config.save("https://x.test", "tok")
        routes = {
            "/workspaces": {"workspaces": [{"hashid": "fudmnx3e", "name": "Brevitas", "role": "admin"}]},
            "/workspaces/fudmnx3e/dispatch": {"agents": []},
        }
        with self.serve_routes(routes), mock.patch("sys.stdout", StringIO()), mock.patch("sys.stderr", StringIO()):
            code = main(["agents", "fudmnx3e"])

        self.assertEqual(0, code)
        self.assertEqual(
            [r.full_url.split("/api/mobile/v1")[1] for r in self.requests],
            ["/workspaces", "/workspaces/fudmnx3e/dispatch"],
        )


class CompletionTest(unittest.TestCase):
    def test_completion_emits_a_bash_script(self):
        with mock.patch("builtins.print") as printed:
            code = main(["completion", "bash"])

        self.assertEqual(code, 0)
        script = printed.call_args[0][0]
        self.assertIn("complete -F _vroxy_complete vroxy", script)
        self.assertIn("agents", script)

    def test_completion_workspace_commands_cover_every_workspace_parser(self):
        import argparse

        from vroxy_cli.cli import _WORKSPACE_COMMANDS, build_parser

        parser = build_parser()
        sub_action = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
        expected = {
            name
            for name, sub in sub_action.choices.items()
            if any(a.dest == "workspace" and not a.option_strings for a in sub._actions)
        }
        self.assertEqual(set(_WORKSPACE_COMMANDS), expected)


class DoctorCommandTest(_IsolatedConfig):
    def serve_routes(self, routes):
        def fake(req, timeout=None):
            self.requests.append(req)
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            outcome = routes.get(path)
            if isinstance(outcome, Exception):
                raise outcome
            return _response(outcome if outcome is not None else {})

        return mock.patch("urllib.request.urlopen", side_effect=fake)

    def run_doctor(self, agents, argv=None, stdin=None):
        config.save("https://x.test", "tok")
        config.save("https://x.test", token="tok", mobile_token="mobile")
        routes = {
            "/workspaces": {"workspaces": [{"hashid": "ws1", "name": "Acme", "role": "owner"}]},
            "/workspaces/ws1/dispatch": {"agents": agents, "latest_version": "0.57.3"},
        }
        out, err = StringIO(), StringIO()
        patches = [self.serve_routes(routes), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err)]
        if stdin is not None:
            patches.append(mock.patch("sys.stdin", StringIO(stdin)))
        for p in patches:
            p.start()
        try:
            code = main(argv or ["doctor", "ws1"])
        finally:
            for p in reversed(patches):
                p.stop()
        return code, out.getvalue(), err.getvalue()

    def problem_agent(self):
        return {
            "name": "Brevitas", "id": "a1", "kind": "vroxy_dispatch", "online": True,
            "version": "0.55.0", "release_severity": "minor",
            "harnesses": [{"id": "claude", "active": True, "healthy": False,
                           "problem": "it stopped responding"}],
        }

    def test_doctor_removes_a_problem_agent_when_answered_yes(self):
        code, out, err = self.run_doctor([self.problem_agent()], stdin="y\n")

        self.assertEqual(0, code, err)
        self.assertIn("Brevitas", out)
        self.assertIn("behind release", out)
        self.assertIn("it stopped responding", out)
        self.assertIn("Removed Brevitas", out)
        deleted = [r.full_url.split("/api/mobile/v1")[1]
                   for r in self.requests if r.get_method() == "DELETE"]
        self.assertEqual(["/workspaces/ws1/dispatch/a1"], deleted)

    def test_doctor_leaves_the_agent_when_answered_no(self):
        code, out, _ = self.run_doctor([self.problem_agent()], stdin="n\n")

        self.assertEqual(0, code)
        self.assertIn("Brevitas", out)
        self.assertNotIn("Removed", out)
        self.assertFalse([r for r in self.requests if r.get_method() == "DELETE"])

    def test_doctor_json_reports_without_prompting(self):
        code, out, err = self.run_doctor([self.problem_agent()], argv=["--json", "doctor", "ws1"])

        self.assertEqual(0, code, err)
        body = json.loads(out)
        self.assertEqual("0.57.3", body["latest_version"])
        self.assertIn("behind release → 0.57.3", body["agents"][0]["issues"])
        self.assertFalse([r for r in self.requests if r.get_method() == "DELETE"])

    def test_doctor_with_no_agents_says_so(self):
        code, out, _ = self.run_doctor([])
        self.assertEqual(0, code)
        self.assertIn("No dispatch agents", out)

    def test_doctor_with_healthy_agents_reports_no_problems(self):
        healthy = {
            "name": "GitHub", "id": "a2", "kind": "github", "online": True,
            "version": "0.57.3", "release_severity": "none", "harnesses": [],
        }
        code, out, _ = self.run_doctor([healthy])
        self.assertEqual(0, code)
        self.assertIn("no problems", out)


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        (self.dir / ".vroxy").write_text(
            "# the tree's workspace\nworkspace = myws\nignore = node_modules, vendor, .git\n"
        )
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("VROXY_WORKSPACE", None)

    def _args(self, command, workspace=None, **extra):
        from argparse import Namespace
        values = dict(command=command, workspace=workspace, workspace_opt=None,
                      directory=str(self.dir))
        values.update(extra)
        return Namespace(**values)

    def test_discover_walks_up_from_a_subfolder(self):
        sub = self.dir / "a" / "b"
        sub.mkdir(parents=True)
        found = discovery.discover(sub)
        self.assertEqual("myws", found["workspace"])
        self.assertEqual(["node_modules", "vendor", ".git"], found["ignore"])

    def test_discover_prefers_the_nearest_vroxy(self):
        inner = self.dir / "inner"
        inner.mkdir()
        (inner / ".vroxy").write_text("workspace = innerws\n")
        self.assertEqual("innerws", discovery.discover(inner)["workspace"])

    def test_discover_returns_none_without_a_file(self):
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty, ignore_errors=True)
        self.assertIsNone(discovery.discover(empty))

    def test_write_round_trips_through_discover(self):
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty, ignore_errors=True)
        discovery.write(empty / ".vroxy", "acme", ["node_modules", "vendor"])

        found = discovery.discover(empty)
        self.assertEqual("acme", found["workspace"])
        self.assertEqual(["node_modules", "vendor"], found["ignore"])

    def test_apply_resolves_workspace_from_the_tree(self):
        args = self._args("agents")
        _apply_workspace(args)
        self.assertEqual("myws", args.workspace)

    def test_read_treats_the_single_positional_as_the_room(self):
        args = self._args("read", workspace="general", room=None)
        _apply_workspace(args)
        self.assertEqual("general", args.room)
        self.assertEqual("myws", args.workspace)

    def test_read_keeps_the_positional_as_workspace_without_context(self):
        args = self._args("read", workspace="brevitas", room=None, directory="/nonexistent")
        _apply_workspace(args)
        self.assertEqual("brevitas", args.workspace)
        self.assertIsNone(args.room)

    def test_post_shifts_room_and_body_when_known(self):
        args = self._args("post", workspace="general", room="ship it", body=None)
        _apply_workspace(args)
        self.assertEqual("general", args.room)
        self.assertEqual("ship it", args.body)
        self.assertEqual("myws", args.workspace)

    def test_explicit_flag_wins_over_discovery(self):
        args = self._args("agents", workspace_opt="otherws")
        _apply_workspace(args)
        self.assertEqual("otherws", args.workspace)

    def test_missing_workspace_raises(self):
        args = self._args("agents", directory="/nonexistent")
        with self.assertRaises(VroxyError):
            _apply_workspace(args)


class InitTest(_IsolatedConfig):
    def setUp(self):
        super().setUp()
        config.save("https://x.test", token="agent", mobile_token="mobile")
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        (self.dir / ".vroxy").write_text("workspace = myws\nignore = node_modules\n")
        for name in ("web", "flutter", "cli", "node_modules"):
            (self.dir / name).mkdir()
        (self.dir / ".hidden").mkdir()

    def route(self, existing_agents=None):
        calls = []

        def fake(req, timeout=None):
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            calls.append((req.get_method(), path))
            if req.get_method() == "POST" and path.endswith("/dispatch"):
                return _response({"agent": {"name": "x", "id": "h1"}})
            if req.get_method() == "GET" and path.endswith("/dispatch"):
                return _response({"agents": existing_agents or []})
            return _response({})

        return mock.patch("urllib.request.urlopen", side_effect=fake), calls

    def invoke(self, argv, existing=None, stdin=None):
        out = StringIO()
        patch, calls = self.route(existing)
        patch.start()
        patches = [mock.patch("sys.stdout", out)]
        if stdin is not None:
            patches.append(mock.patch("sys.stdin", StringIO(stdin)))
        try:
            for p in patches:
                p.start()
            code = main(["-C", str(self.dir)] + argv)
        finally:
            for p in reversed(patches):
                p.stop()
            patch.stop()
        return code, out.getvalue(), calls

    def test_dry_run_plans_root_plus_projects_and_skips_ignored_and_hidden(self):
        code, out, _ = self.invoke(["init", "--dry-run"])
        self.assertEqual(0, code)
        for name in ("dispatch", "web", "flutter", "cli"):
            self.assertIn(name, out)
        self.assertNotIn("node_modules", out)
        self.assertNotIn(".hidden", out)

    def test_init_creates_an_agent_for_the_root_and_each_project(self):
        code, out, calls = self.invoke(["init", "--yes"])
        self.assertEqual(0, code)
        posts = [p for m, p in calls if m == "POST"]
        self.assertEqual(4, len(posts))
        self.assertIn("Done: 4 created", out)

    def test_init_asks_which_subfolders_get_a_room(self):
        code, out, calls = self.invoke(["init"], stdin="n\nn\ny\n")
        self.assertEqual(0, code)
        posts = [p for m, p in calls if m == "POST"]
        self.assertEqual(2, len(posts))  # dispatch + web only
        self.assertIn("Done: 2 created", out)

    def test_init_ignore_answer_persists_to_vroxy(self):
        code, out, calls = self.invoke(["init"], stdin="i\ny\ny\n")
        self.assertEqual(0, code)
        posts = [p for m, p in calls if m == "POST"]
        self.assertEqual(3, len(posts))  # dispatch + flutter + web (cli ignored)
        data = discovery.parse_file(self.dir / ".vroxy")
        self.assertIn("cli", (data.get("ignore") or "").replace(",", " ").split())

    def test_init_skips_agents_that_already_exist(self):
        code, out, calls = self.invoke(["init", "--yes"], existing=[{"name": "web"}])
        self.assertEqual(0, code)
        posts = [p for m, p in calls if m == "POST"]
        self.assertEqual(3, len(posts))
        self.assertIn("Done: 3 created", out)

    def test_init_writes_vroxy_when_missing(self):
        fresh = self.dir / "fresh"
        fresh.mkdir()
        (fresh / "web").mkdir()

        out = StringIO()
        calls = []

        def fake(req, timeout=None):
            path = req.full_url.split("/api/mobile/v1", 1)[1]
            calls.append((req.get_method(), path))
            if req.get_method() == "POST" and path.endswith("/dispatch"):
                return _response({"agent": {"name": "x", "id": "h1"}})
            if req.get_method() == "GET" and path.endswith("/dispatch"):
                return _response({"agents": []})
            return _response({})

        with mock.patch("urllib.request.urlopen", side_effect=fake), \
             mock.patch("sys.stdout", out):
            code = main(["-C", str(fresh), "init", "--yes", "myws"])

        self.assertEqual(0, code)
        vfile = fresh / ".vroxy"
        self.assertTrue(vfile.exists(), "init must write a .vroxy for the folder")
        self.assertEqual("myws", discovery.discover(fresh)["workspace"])
        posts = [p for m, p in calls if m == "POST"]
        self.assertEqual(2, len(posts))  # dispatch + web


if __name__ == "__main__":
    unittest.main()
