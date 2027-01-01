import os
import threading
import time
import unittest

from nick.process_tool_bridge import (
    ParentToolProcessRunner,
    ProcessToolCallRejected,
    ProcessToolProtocolError,
)
from nick.tool_broker import ToolBroker


class ParentOnlyBroker:
    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def invoke(self, profile, capability, **arguments):
        self.calls.append((profile.agent_id, capability, arguments))
        return {
            "agent_id": profile.agent_id,
            "capability": capability,
            "parent_pid": os.getpid(),
            "arguments": arguments,
        }


def authorized_worker(payload, tools):
    result = tools.invoke("tests.run", timeout_seconds=5)
    return {"tool_result": result}


def denied_worker(payload, tools):
    try:
        tools.invoke("tests.run")
    except ProcessToolCallRejected:
        return {"denied": True}
    return {"denied": False}


def repeated_worker(payload, tools):
    tools.invoke("tests.run")
    tools.invoke("tests.run")
    return {"unexpected": True}


def model_worker(payload, tools):
    return {"answer": tools.generate(payload["prompt"])}


def slow_worker(payload, tools):
    time.sleep(2)
    return {"done": True}


def failing_worker(payload, tools):
    raise RuntimeError("private worker exception must not cross IPC")


class ParentToolProcessRunnerTests(unittest.TestCase):
    def test_tool_is_dispatched_in_parent_with_registered_role_identity(self):
        broker = ParentOnlyBroker()
        result = ParentToolProcessRunner().run(
            "QA", {}, authorized_worker, broker
        )
        self.assertEqual(result["tool_result"]["agent_id"], "QA")
        self.assertEqual(result["tool_result"]["parent_pid"], os.getpid())
        self.assertEqual(broker.calls[0][0], "QA")
        self.assertEqual(broker.calls[0][1], "tests.run")

    def test_denied_capability_is_enforced_and_audited_by_broker(self):
        broker = ToolBroker({"tests.run": lambda: {"unexpected": True}})
        result = ParentToolProcessRunner().run(
            "RESEARCH", {}, denied_worker, broker
        )
        self.assertTrue(result["denied"])
        self.assertEqual(broker.audit_events[-1].status, "denied")

    def test_host_limits_number_of_tool_calls(self):
        broker = ParentOnlyBroker()
        runner = ParentToolProcessRunner(max_tool_calls=1)
        with self.assertRaises(ProcessToolProtocolError):
            runner.run("QA", {}, repeated_worker, broker)
        self.assertEqual(len(broker.calls), 1)

    def test_model_rpc_executes_handler_in_parent_without_broker_transfer(self):
        broker = ParentOnlyBroker()
        observed = []

        def model_handler(prompt):
            observed.append((prompt, os.getpid()))
            return "parent-response:" + prompt

        result = ParentToolProcessRunner().run(
            "QA", {"prompt": "inspect"}, model_worker, broker,
            model_handler=model_handler,
        )
        self.assertEqual(result["answer"], "parent-response:inspect")
        self.assertEqual(observed, [("inspect", os.getpid())])
        self.assertEqual(broker.calls, [])

    def test_model_call_limit_is_enforced(self):
        def repeated_model_worker(payload, tools):
            tools.generate("one")
            tools.generate("two")
            return {"unexpected": True}

        runner = ParentToolProcessRunner(max_model_calls=1)
        with self.assertRaises(ProcessToolProtocolError):
            runner.run(
                "QA", {}, repeated_model_worker, None,
                model_handler=lambda prompt: "answer",
            )

    def test_unknown_agent_identity_is_rejected_before_worker_start(self):
        with self.assertRaises(KeyError):
            ParentToolProcessRunner().run(
                "MODEL_SELECTED_ROLE", {}, authorized_worker, ParentOnlyBroker()
            )

    def test_payload_size_is_bounded(self):
        with self.assertRaises(ProcessToolProtocolError):
            ParentToolProcessRunner(max_message_bytes=64).run(
                "QA", {"large": "x" * 100}, authorized_worker, ParentOnlyBroker()
            )

    def test_wall_clock_timeout_stops_worker(self):
        with self.assertRaisesRegex(Exception, "wall-clock timeout"):
            ParentToolProcessRunner(
                max_timeout_seconds=1, terminate_grace_seconds=0.1
            ).run("QA", {}, slow_worker, ParentOnlyBroker(), timeout_seconds=0.3)

    def test_worker_exception_details_are_not_returned(self):
        with self.assertRaisesRegex(Exception, "^worker execution failed$"):
            ParentToolProcessRunner().run(
                "QA", {}, failing_worker, ParentOnlyBroker()
            )


if __name__ == "__main__":
    unittest.main()
