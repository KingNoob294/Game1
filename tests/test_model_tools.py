import unittest

from nick.agents import get_agent_profile
from nick.agent_runtime import AgentExecutionContext, AgentRuntimeStore, CapabilityDenied
from nick.model_tools import execute_model_tool, tool_declarations_for_profile
from nick.providers.gemini import GeminiProvider, ProviderError


class GeminiToolCallingTests(unittest.TestCase):
    def test_declarations_are_filtered_by_agent_capability(self):
        qa = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("QA"))}
        research = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("RESEARCH"))}
        self.assertEqual(qa, {"workspace_read", "workspace_list", "run_python_tests", "workspace_diff", "run_godot_core_tests", "validate_workspace_changes", "search_web", "search_github", "search_docs"})
        developer = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("DEVELOPER"))}
        art = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("GAME_ART"))}
        self.assertIn("workspace_write", developer)
        self.assertIn("workspace_write", art)
        self.assertNotIn("workspace_write", research)
        self.assertNotIn("workspace_write", qa)
        self.assertEqual(research, {"workspace_read", "workspace_list", "workspace_diff", "validate_workspace_changes", "search_web", "search_github", "search_docs"})

    def test_argument_validation_and_capability_check(self):
        store = AgentRuntimeStore(":memory:")
        calls = []
        class Broker:
            def invoke(self, profile, capability, **arguments):
                calls.append((profile.agent_id, capability, arguments))
                return {"ok": True}
        context = AgentExecutionContext(get_agent_profile("QA"), store, Broker())
        self.assertEqual(execute_model_tool(context, "workspace_read", {"path": "README.md"}), {"ok": True})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "workspace_read", {"path": "README.md", "extra": True})
        denied = AgentExecutionContext(get_agent_profile("RESEARCH"), store, Broker())
        with self.assertRaises(CapabilityDenied):
            execute_model_tool(denied, "run_python_tests", {})
        self.assertEqual(len(calls), 1)


    def test_workspace_write_arguments_are_validated_before_broker(self):
        store = AgentRuntimeStore(":memory:")
        calls = []
        class Broker:
            def invoke(self, profile, capability, **arguments):
                calls.append((capability, arguments))
                return {"created": arguments["create"]}
        context = AgentExecutionContext(get_agent_profile("DEVELOPER"), store, Broker())
        result = execute_model_tool(context, "workspace_write", {
            "path": "src/new.py", "content": "VALUE = 1", "create": True,
        })
        self.assertEqual(result, {"created": True})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "workspace_write", {
                "path": "src/new.py", "content": "x", "create": False,
            })
        with self.assertRaises(ValueError):
            execute_model_tool(context, "workspace_write", {
                "path": "src/new.py", "content": "x", "create": True,
                "expected_sha256": "0" * 64,
            })
        self.assertEqual(len(calls), 1)

    def test_workspace_diff_arguments_and_capability_are_validated(self):
        store = AgentRuntimeStore(":memory:")
        calls = []

        class Broker:
            def invoke(self, profile, capability, **arguments):
                calls.append((profile.agent_id, capability, arguments))
                return {"available": True}

        context = AgentExecutionContext(get_agent_profile("QA"), store, Broker())
        self.assertEqual(
            execute_model_tool(context, "workspace_diff", {"timeout_seconds": 5}),
            {"available": True},
        )
        with self.assertRaises(ValueError):
            execute_model_tool(context, "workspace_diff", {"unexpected": True})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "workspace_diff", {"timeout_seconds": "5"})
        denied = AgentExecutionContext(get_agent_profile("RESEARCH"), store, Broker())
        # RESEARCH may inspect diffs but cannot write workspace files.
        with self.assertRaises(CapabilityDenied):
            execute_model_tool(denied, "workspace_write", {
                "path": "src/x.py", "content": "x", "create": True,
            })
        self.assertEqual(len(calls), 1)


    def test_godot_tool_is_qa_and_game_android_only_and_arguments_are_strict(self):
        qa = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("QA"))}
        android = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("GAME_ANDROID"))}
        research = {item["name"] for item in tool_declarations_for_profile(get_agent_profile("RESEARCH"))}
        self.assertIn("run_godot_core_tests", qa)
        self.assertIn("run_godot_core_tests", android)
        self.assertNotIn("run_godot_core_tests", research)

        store = AgentRuntimeStore(":memory:")
        calls = []
        class Broker:
            def invoke(self, profile, capability, **arguments):
                calls.append((capability, arguments))
                return {"passed": True}
        context = AgentExecutionContext(get_agent_profile("QA"), store, Broker())
        self.assertEqual(execute_model_tool(context, "run_godot_core_tests", {
            "timeout_seconds": 30,
        }), {"passed": True})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "run_godot_core_tests", {"script": "res://other.gd"})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "run_godot_core_tests", {"timeout_seconds": "30"})
        denied = AgentExecutionContext(get_agent_profile("RESEARCH"), store, Broker())
        with self.assertRaises(CapabilityDenied):
            execute_model_tool(denied, "run_godot_core_tests", {})
        self.assertEqual(len(calls), 1)


    def test_workspace_validation_tool_is_role_scoped_and_strict(self):
        for role in ("CORE", "RESEARCH", "ARCHITECT", "DEVELOPER",
                     "GAME_ANDROID", "GAME_ART", "QA", "SECURITY"):
            names = {item["name"] for item in tool_declarations_for_profile(get_agent_profile(role))}
            self.assertIn("validate_workspace_changes", names)

        store = AgentRuntimeStore(":memory:")
        calls = []

        class Broker:
            def invoke(self, profile, capability, **arguments):
                calls.append((capability, arguments))
                return {"passed": True, "scope_status": "not_configured"}

        context = AgentExecutionContext(get_agent_profile("QA"), store, Broker())
        result = execute_model_tool(context, "validate_workspace_changes", {"timeout_seconds": 5})
        self.assertTrue(result["passed"])
        with self.assertRaises(ValueError):
            execute_model_tool(context, "validate_workspace_changes", {"allowed_paths": ["src/"]})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "validate_workspace_changes", {"timeout_seconds": "5"})
        self.assertEqual(len(calls), 1)

    def test_gemini_function_call_round_trip(self):
        requests = []
        def transport(payload, **kwargs):
            requests.append(payload)
            if len(requests) == 1:
                return {"candidates": [{"content": {"role": "model", "parts": [
                    {"functionCall": {"name": "workspace_list", "args": {"path": "."}}}
                ]}}]}
            return {"candidates": [{"content": {"parts": [{"text": "Workspace inspected."}]}}]}
        provider = GeminiProvider("test-key", "gemini-test")
        provider._request = transport
        executed = []
        answer = provider.generate_with_tools(
            "inspect", [{"name": "workspace_list", "parameters": {"type": "OBJECT"}}],
            lambda name, args: executed.append((name, args)) or [{"name": "README.md"}],
        )
        self.assertEqual(answer, "Workspace inspected.")
        self.assertEqual(executed, [("workspace_list", {"path": "."})])
        self.assertEqual(requests[1]["contents"][-1]["parts"][0]["functionResponse"]["name"], "workspace_list")
        self.assertIn("functionDeclarations", requests[0]["tools"][0])

    def test_undeclared_function_call_is_rejected(self):
        provider = GeminiProvider("test-key", "gemini-test")
        provider._request = lambda payload, **kwargs: {"candidates": [{"content": {"parts": [
            {"functionCall": {"name": "delete_everything", "args": {}}}
        ]}}]}
        with self.assertRaises(ProviderError):
            provider.generate_with_tools("task", [{"name": "workspace_read"}], lambda *_: None)

    def test_tool_call_batch_limit_is_checked_before_execution(self):
        provider = GeminiProvider("test-key", "gemini-test")
        provider._request = lambda payload, **kwargs: {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "workspace_list", "args": {}}},
            {"functionCall": {"name": "workspace_list", "args": {}}},
        ]}}]}
        executed = []
        with self.assertRaises(ProviderError):
            provider.generate_with_tools(
                "task", [{"name": "workspace_list"}],
                lambda *_: executed.append(True), max_tool_calls=1,
            )
        self.assertEqual(executed, [])

    def test_malformed_tool_batch_is_rejected_before_dispatch(self):
        provider = GeminiProvider("test-key", "gemini-test")
        provider._request = lambda payload, **kwargs: {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "workspace_list", "args": {}}},
            {"functionCall": {"name": "unregistered", "args": {}}},
        ]}}]}
        executed = []
        with self.assertRaises(ProviderError):
            provider.generate_with_tools(
                "task", [{"name": "workspace_list"}],
                lambda *_: executed.append(True),
            )
        self.assertEqual(executed, [])

    def test_round_limit_is_enforced(self):
        provider = GeminiProvider("test-key", "gemini-test")
        provider._request = lambda payload, **kwargs: {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": "workspace_list", "args": {}}}
        ]}}]}
        with self.assertRaises(ProviderError):
            provider.generate_with_tools(
                "task", [{"name": "workspace_list"}], lambda *_: {},
                max_rounds=1,
            )


if __name__ == "__main__":
    unittest.main()
