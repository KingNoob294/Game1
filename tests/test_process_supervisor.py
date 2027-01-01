import time
import unittest

from nick.process_supervisor import (
    ProcessProtocolError,
    ProcessSupervisor,
    ProcessWorkerFailed,
    ProcessWorkerTimeout,
)


def echo_worker(payload):
    return {"received": payload.get("value"), "pid": __import__("os").getpid()}


def failing_worker(payload):
    raise RuntimeError("sensitive exception text must not cross IPC")


def slow_worker(payload):
    time.sleep(2)
    return {"done": True}


def oversized_worker(payload):
    return {"data": "x" * 500}


class ProcessSupervisorTests(unittest.TestCase):
    def test_runs_host_registered_target_in_separate_process(self):
        import os

        result = ProcessSupervisor(echo_worker).run({"value": "hello"})
        self.assertEqual(result["received"], "hello")
        self.assertNotEqual(result["pid"], os.getpid())

    def test_rejects_non_object_payload(self):
        with self.assertRaises(TypeError):
            ProcessSupervisor(echo_worker).run(["not", "an", "object"])

    def test_bounds_request_size(self):
        supervisor = ProcessSupervisor(echo_worker, max_payload_bytes=32)
        with self.assertRaises(ProcessProtocolError):
            supervisor.run({"value": "x" * 100})

    def test_worker_failure_does_not_disclose_exception_text(self):
        with self.assertRaises(ProcessWorkerFailed) as raised:
            ProcessSupervisor(failing_worker).run({})
        self.assertNotIn("sensitive", str(raised.exception))

    def test_timeout_terminates_worker(self):
        with self.assertRaises(ProcessWorkerTimeout):
            ProcessSupervisor(
                slow_worker, default_timeout_seconds=0.2,
                max_timeout_seconds=1, terminate_grace_seconds=0.1,
            ).run({})

    def test_oversized_response_fails_closed(self):
        with self.assertRaises(ProcessWorkerFailed):
            ProcessSupervisor(
                oversized_worker, max_result_bytes=128
            ).run({})


if __name__ == "__main__":
    unittest.main()
