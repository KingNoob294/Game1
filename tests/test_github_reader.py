import unittest
from nick.connectors.github import GitHubReader


class GitHubReaderTests(unittest.TestCase):
    def test_document_filter(self):
        self.assertTrue(GitHubReader._documentation_candidate("README.md"))
        self.assertTrue(GitHubReader._documentation_candidate("docs/design/overview.md"))
        self.assertTrue(GitHubReader._documentation_candidate(".github/agents/core.md"))
        self.assertFalse(GitHubReader._documentation_candidate("src/game.gd"))
        self.assertFalse(GitHubReader._documentation_candidate("assets/map.png"))


if __name__ == "__main__":
    unittest.main()
