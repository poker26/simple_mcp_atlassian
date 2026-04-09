# Atlassian Data Center MCP Server

Локальный MCP-сервер для интеграции Cursor с корпоративными Jira & Confluence (Data Center/Server) через REST API v2.

## 🛠 Доступные инструменты (9)

### 🔹 Jira
| Инструмент | Описание | Основные параметры |
|------------|----------|-------------------|
| `jira_search` | Поиск задач по JQL | `jql`, `max_results` (по умолч. 15) |
| `jira_add_comment` | Добавить комментарий к задаче | `issue_key`, `comment` |
| `jira_create_issue` | Создать новую задачу | `project`, `summary`, `description`, `issue_type` |
| `jira_get_issue_details` | Полные данные: статус, приоритет, метки, вложения, комментарии | `issue_key` |
| `jira_transition_issue` | Сменить статус задачи (по ID или названию) | `issue_key`, `transition`, `comment` (опц.) |

### 🔹 Confluence
| Инструмент | Описание | Основные параметры |
|------------|----------|-------------------|
| `confluence_get_page` | Получить контент страницы по ID | `page_id` |
| `confluence_search_by_title` | Найти страницы по заголовку в пространстве | `space_key`, `title` |
| `confluence_create_page` | Создать страницу (поддерживает plain text → авто-обёртка в `<p>`) | `space_key`, `title`, `content`, `parent_id` (опц.) |
| `confluence_update_page` | Обновить страницу с авто-инкрементом версии | `page_id`, `new_content`, `title` (опц.) |

## ⚙️ Настройка
1. Создайте `.env` с `JIRA_USER`, `JIRA_PAT`, `CONFLUENCE_PAT`, `SSL_VERIFY`
2. Добавьте конфиг в `<проект>/.cursor/mcp.json`
3. Cursor автоматически запускает `server.py` через `stdio`

## 🔒 Безопасность
- `Basic Auth` для Jira DC, `Bearer Token` для Confluence DC
- `.env` и `.cursor/mcp.json` исключены из Git через `.gitignore`
- Поддержка корпоративных SSL (`SSL_VERIFY=true` или путь к CA-бандлу)
- Все ответы API защищены от `KeyError` через безопасный `.get()`
