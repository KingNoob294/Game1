import os
import unittest
from unittest.mock import patch
from nick.config import Config


class ConfigTests(unittest.TestCase):
    def test_defaults_are_bounded(self):
        with patch.dict(os.environ, {}, clear=True):
            cfg = Config.from_env()
        self.assertEqual(cfg.repositories, ())
        self.assertEqual(cfg.max_repositories, 20)
        self.assertLessEqual(cfg.max_file_chars, 30000)
        self.assertEqual(cfg.max_total_chars, 120000)\n        self.assertEqual(cfg.model_request_timeout_seconds, 90)\n        self.assertEqual(cfg.model_generation_timeout_seconds, 240)

    def test_repository_allowlist_parses_and_caps(self):
        with patch.dict(os.environ, {"NICK_REPOSITORIES": "a/b, c/d,invalid"}, clear=True):
            self.assertEqual(Config.from_env().repositories, ("a/b", "c/d"))

    def test_limits_cannot_exceed_hard_caps(self):
        with patch.dict(os.environ, {
            "NICK_MAX_REPOSITORIES": "999",
            "NICK_MAX_FILES_PER_REPOSITORY": "999",
            "NICK_MAX_FILE_CHARS": "999999",
            "NICK_MAX_TOTAL_CHARS": "9999999",
        }, clear=True):
            cfg = Config.from_env()
        self.assertEqual(cfg.max_repositories, 50)
        self.assertEqual(cfg.max_files_per_repository, 30)
        self.assertEqual(cfg.max_file_chars, 30000)
        self.assertEqual(cfg.max_total_chars, 300000)


    def test_model_timeouts_are_bounded(self):\n        with patch.dict(os.environ, {\n            "NICK_MODEL_REQUEST_TIMEOUT_SECONDS": "999",\n            "NICK_MODEL_GENERATION_TIMEOUT_SECONDS": "-2",\n        }, clear=True):\n            cfg = Config.from_env()\n        self.assertEqual(cfg.model_request_timeout_seconds, 180)\n        self.assertEqual(cfg.model_generation_timeout_seconds, 240)\n\n\nif __name__ == "__main__":
    unittest.main()
