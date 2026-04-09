import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.headers = headers if headers is not None else {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")


class ServerToolsTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["JIRA_BASE_URL"] = "https://jira.example.local"
        os.environ["CONFLUENCE_BASE_URL"] = "https://confluence.example.local"
        os.environ["JIRA_USER"] = "demo_user"
        os.environ["JIRA_PAT"] = "demo_pat"
        os.environ["CONFLUENCE_PAT"] = "demo_pat"
        os.environ["SSL_VERIFY"] = "false"

        server_path = Path(__file__).resolve().parent.parent / "server.py"
        module_spec = importlib.util.spec_from_file_location("atlassian_server", server_path)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        cls.server = module

    def test_jira_search_success_with_fallbacks(self):
        self.server.jira_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={
                    "issues": [
                        {
                            "key": "FF-565",
                            "fields": {
                                "summary": "MVP платежной платформы",
                                "status": {"name": "In Progress"},
                                "assignee": {"displayName": "Oleg"},
                            },
                        },
                        {
                            "key": "FF-566",
                            "fields": {},
                        },
                    ]
                },
            )
        )

        result = self.server.jira_search("project=FF", max_results=2)
        self.assertEqual(result[0]["key"], "FF-565")
        self.assertEqual(result[0]["status"], "In Progress")
        self.assertEqual(result[1]["summary"], "")
        self.assertEqual(result[1]["status"], "Unknown")
        self.assertEqual(result[1]["assignee"], "Unassigned")

    def test_jira_search_returns_redirect_error_on_302(self):
        self.server.jira_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=302,
                payload={},
                headers={"Location": "https://jira.example.local/login.jsp"},
            )
        )

        result = self.server.jira_search("key=FF-565")
        self.assertIn("error", result[0])
        self.assertIn("Jira 302", result[0]["error"])

    def test_jira_add_comment_success(self):
        self.server.jira_sess.post = MagicMock(
            return_value=FakeResponse(status_code=201, payload={"id": "12345"})
        )

        result = self.server.jira_add_comment("FF-565", "Тестовый комментарий")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["comment_id"], "12345")

    def test_jira_create_issue_success_and_uppercase_project(self):
        self.server.jira_sess.post = MagicMock(
            return_value=FakeResponse(status_code=201, payload={"key": "TST-100"})
        )

        result = self.server.jira_create_issue("tst", "Summary", "Description", "Task")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["key"], "TST-100")
        called_payload = self.server.jira_sess.post.call_args.kwargs["json"]
        self.assertEqual(called_payload["fields"]["project"]["key"], "TST")

    def test_jira_get_issue_details_maps_fields_and_collections(self):
        self.server.jira_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={
                    "fields": {
                        "summary": "MVP платежной платформы",
                        "description": "Описание",
                        "status": {"name": "In Progress"},
                        "priority": {"name": "Normal"},
                        "assignee": {"displayName": "Oleg"},
                        "reporter": {"displayName": "Sergey"},
                        "labels": ["api"],
                        "components": [{"name": "Backend"}],
                        "created": "2026-03-25T13:20:43.000+0300",
                        "updated": "2026-03-30T17:15:11.000+0300",
                        "attachment": [{"filename": "spec.docx", "size": 2048}],
                        "comment": {
                            "comments": [
                                {
                                    "author": {"displayName": "User1"},
                                    "body": "ok",
                                    "created": "2026-03-31",
                                }
                            ]
                        },
                    }
                },
            )
        )

        result = self.server.jira_get_issue_details("FF-565")
        self.assertEqual(result["key"], "FF-565")
        self.assertEqual(result["components"], ["Backend"])
        self.assertEqual(result["attachments"][0]["size_kb"], 2.0)
        self.assertEqual(result["comments"][0]["author"], "User1")

    def test_jira_transition_issue_by_name_not_found(self):
        self.server.jira_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={"transitions": [{"id": "11", "name": "To Do"}]},
            )
        )

        result = self.server.jira_transition_issue("FF-565", "Done")
        self.assertIn("error", result)
        self.assertIn("Available", result["error"])

    def test_jira_transition_issue_success_with_comment(self):
        self.server.jira_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={"transitions": [{"id": "21", "name": "Done"}]},
            )
        )
        self.server.jira_sess.post = MagicMock(
            return_value=FakeResponse(status_code=204, payload={})
        )

        result = self.server.jira_transition_issue("FF-565", "Done", "Закрываем")
        self.assertEqual(result["status"], "success")
        called_payload = self.server.jira_sess.post.call_args.kwargs["json"]
        self.assertEqual(called_payload["transition"]["id"], "21")
        self.assertIn("update", called_payload)

    def test_confluence_get_page_success(self):
        self.server.confl_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={
                    "title": "Модуль Провайдеры",
                    "space": {"key": "PP"},
                    "body": {"storage": {"value": "<p>Контент</p>"}},
                },
            )
        )

        result = self.server.confluence_get_page("267979175")
        self.assertEqual(result["title"], "Модуль Провайдеры")
        self.assertEqual(result["space"], "PP")
        self.assertEqual(result["content"], "<p>Контент</p>")

    def test_confluence_search_by_title_handles_missing_last_updated(self):
        self.server.confl_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={
                    "results": [
                        {
                            "id": "267979175",
                            "title": "Модуль Провайдеры",
                            "space": {"key": "PP"},
                            "history": {},
                        }
                    ]
                },
            )
        )

        result = self.server.confluence_search_by_title("PP", "Модуль Провайдеры")
        self.assertEqual(result[0]["updated"], "N/A")
        self.assertEqual(result[0]["space"], "PP")

    def test_confluence_create_page_wraps_plain_text_content(self):
        self.server.confl_sess.post = MagicMock(
            return_value=FakeResponse(status_code=200, payload={"id": "300001"})
        )

        result = self.server.confluence_create_page("PP", "Test page", "Plain text")
        self.assertEqual(result["status"], "success")
        called_payload = self.server.confl_sess.post.call_args.kwargs["json"]
        self.assertEqual(
            called_payload["body"]["storage"]["value"],
            "<p>Plain text</p>",
        )

    def test_confluence_update_page_increments_version(self):
        self.server.confl_sess.get = MagicMock(
            return_value=FakeResponse(
                status_code=200,
                payload={
                    "type": "page",
                    "title": "Модуль Провайдеры",
                    "space": {"key": "PP"},
                    "version": {"number": 4},
                },
            )
        )
        self.server.confl_sess.put = MagicMock(
            return_value=FakeResponse(status_code=200, payload={})
        )

        result = self.server.confluence_update_page("267979175", "<p>Обновлено</p>")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["version"], 5)

    def test_tools_return_error_on_http_exception(self):
        self.server.jira_sess.get = MagicMock(side_effect=Exception("network down"))
        self.server.confl_sess.get = MagicMock(side_effect=Exception("network down"))

        jira_result = self.server.jira_search("project=FF")
        confluence_result = self.server.confluence_get_page("123")

        self.assertIn("error", jira_result[0])
        self.assertIn("error", confluence_result)


if __name__ == "__main__":
    unittest.main()
