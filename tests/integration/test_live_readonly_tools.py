import importlib.util
import os
import unittest
from pathlib import Path


class LiveReadonlyToolsIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server_path = Path(__file__).resolve().parents[2] / "server.py"
        module_spec = importlib.util.spec_from_file_location("atlassian_server_live", server_path)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        cls.server = module

    def test_jira_search_returns_expected_issue(self):
        issue_key = os.environ.get("TEST_JIRA_ISSUE_KEY", "FF-565")
        search_result = self.server.jira_search(f"key = {issue_key}", max_results=1)

        self.assertIsInstance(search_result, list)
        self.assertGreater(len(search_result), 0)
        first_item = search_result[0]
        self.assertNotIn("error", first_item, msg=f"jira_search returned error: {first_item}")
        self.assertEqual(first_item.get("key"), issue_key)
        self.assertIn("summary", first_item)
        self.assertIn("status", first_item)

    def test_jira_get_issue_details_returns_core_fields(self):
        issue_key = os.environ.get("TEST_JIRA_ISSUE_KEY", "FF-565")
        details = self.server.jira_get_issue_details(issue_key)

        self.assertIsInstance(details, dict, msg=f"Unexpected details payload type: {type(details)}")
        self.assertNotIn("error", details, msg=f"jira_get_issue_details returned error: {details}")
        self.assertEqual(details.get("key"), issue_key)
        self.assertIn("summary", details)
        self.assertIn("status", details)
        self.assertIn("assignee", details)
        self.assertIn("comments", details)

    def test_confluence_get_page_returns_title_and_space(self):
        page_id = os.environ.get("TEST_CONFLUENCE_PAGE_ID", "265806965")
        page_data = self.server.confluence_get_page(page_id)

        self.assertIsInstance(page_data, dict)
        self.assertNotIn("error", page_data, msg=f"confluence_get_page returned error: {page_data}")
        self.assertTrue(page_data.get("title"))
        self.assertTrue(page_data.get("space"))
        self.assertIn("content", page_data)

    def test_confluence_search_by_title_returns_readable_rows(self):
        space_key = os.environ.get("TEST_CONFLUENCE_SPACE_KEY", "PP")
        title = os.environ.get("TEST_CONFLUENCE_TITLE", "Модуль Провайдеры")
        rows = self.server.confluence_search_by_title(space_key, title)

        self.assertIsInstance(rows, list)
        self.assertGreater(len(rows), 0)
        first_row = rows[0]
        self.assertNotIn("error", first_row, msg=f"confluence_search_by_title returned error: {first_row}")
        self.assertIn("id", first_row)
        self.assertIn("title", first_row)
        self.assertIn("space", first_row)
        self.assertIn("updated", first_row)


if __name__ == "__main__":
    unittest.main()
