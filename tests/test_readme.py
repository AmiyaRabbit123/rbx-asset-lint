import re
import unittest
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"


class ReadmeTest(unittest.TestCase):
    def test_links_are_absolute(self):
        # PyPI shows this README too, and a relative link is broken there.
        text = README.read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)\s]+)", text) + re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, re.MULTILINE)
        self.assertTrue(links)
        self.assertEqual([link for link in links if not link.startswith(("https://", "#"))], [])


if __name__ == "__main__":
    unittest.main()
