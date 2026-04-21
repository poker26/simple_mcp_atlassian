
import os, sys, requests, logging, base64, json
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

logging.basicConfig(stream=sys.stderr, level=logging.INFO, format='%(levelname)s: %(message)s')
load_dotenv()
mcp = FastMCP("atlassian-dc", host=os.environ.get("MCP_HOST", "0.0.0.0"), port=int(os.environ.get("MCP_PORT", "8001")))

JIRA_URL = os.environ["JIRA_BASE_URL"].rstrip("/")
CONFLUENCE_URL = os.environ["CONFLUENCE_BASE_URL"].rstrip("/")
JIRA_USER = os.environ.get("JIRA_USER", "")
JIRA_PAT = os.environ.get("JIRA_PAT", "")
CONFLUENCE_PAT = os.environ.get("CONFLUENCE_PAT", "")
SSL_VERIFY = os.environ.get("SSL_VERIFY", "true").lower() in ("true", "1", "yes")

jira_sess = requests.Session()
jira_sess.headers.update({"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "MCP-Cursor/1.0"})
if JIRA_USER and JIRA_PAT:
    jira_sess.headers["Authorization"] = f"Basic {base64.b64encode(f'{JIRA_USER}:{JIRA_PAT}'.encode()).decode()}"
elif JIRA_PAT:
    jira_sess.headers["Authorization"] = f"Bearer {JIRA_PAT}"

confl_sess = requests.Session()
confl_sess.headers.update({"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "MCP-Cursor/1.0"})
if CONFLUENCE_PAT: confl_sess.headers["Authorization"] = f"Bearer {CONFLUENCE_PAT}"

# === JIRA ===
@mcp.tool()
def jira_search(jql: str, max_results: int = 15) -> list:
    try:
        r = jira_sess.get(f"{JIRA_URL}/rest/api/2/search",
            params={"jql": jql, "maxResults": max_results, "fields": "summary,status,assignee"},
            verify=SSL_VERIFY, allow_redirects=False)
        if r.status_code == 302: return [{"error": f"Jira 302 -> {r.headers.get('Location','?')}. Check context path."}]
        r.raise_for_status()
        return [{"key": i["key"], "summary": i["fields"].get("summary", ""),
                 "status": i["fields"].get("status", {}).get("name", "Unknown"),
                 "assignee": i["fields"].get("assignee", {}).get("displayName", "Unassigned")}
                for i in r.json().get("issues", [])]
    except Exception as e: return [{"error": str(e)}]

@mcp.tool()
def jira_add_comment(issue_key: str, comment: str) -> dict:
    try:
        r = jira_sess.post(f"{JIRA_URL}/rest/api/2/issue/{issue_key}/comment",
                           json={"body": comment}, verify=SSL_VERIFY)
        r.raise_for_status()
        return {"status": "success", "comment_id": r.json().get("id")}
    except Exception as e: return {"error": str(e)}

@mcp.tool()
def jira_create_issue(project: str, summary: str, description: str, issue_type: str = "Task") -> dict:
    try:
        payload = {"fields": {"project": {"key": project.upper()}, "summary": summary,
                              "description": description, "issuetype": {"name": issue_type}}}
        r = jira_sess.post(f"{JIRA_URL}/rest/api/2/issue", json=payload, verify=SSL_VERIFY)
        r.raise_for_status()
        key = r.json().get("key")
        return {"status": "success", "key": key, "url": f"{JIRA_URL}/browse/{key}"}
    except Exception as e: return {"error": str(e)}

@mcp.tool()
def jira_get_issue_details(issue_key: str) -> dict:
    try:
        r = jira_sess.get(f"{JIRA_URL}/rest/api/2/issue/{issue_key}",
                          params={"expand": "names,renderedFields,comments"}, verify=SSL_VERIFY)
        r.raise_for_status()
        f = r.json().get("fields", {})
        atts = [{"name": a.get("filename"), "size_kb": round(a.get("size",0)/1024,1)} for a in f.get("attachment", [])]
        coms = [{"author": c.get("author",{}).get("displayName","Unknown"), "body": c.get("body",""), "created": c.get("created","")} 
                for c in f.get("comment", {}).get("comments", [])]
        return {
            "key": issue_key, "summary": f.get("summary", ""), "description": f.get("description", ""),
            "status": f.get("status",{}).get("name","Unknown"), "priority": f.get("priority",{}).get("name","N/A"),
            "assignee": f.get("assignee",{}).get("displayName","Unassigned"),
            "reporter": f.get("reporter",{}).get("displayName","Unknown"),
            "labels": f.get("labels", []), "components": [c.get("name") for c in f.get("components", [])],
            "created": f.get("created","")[:10], "updated": f.get("updated","")[:10],
            "attachments": atts, "comments": coms
        }
    except Exception as e: return [{"error": str(e)}]

@mcp.tool()
def jira_transition_issue(issue_key: str, transition: str, comment: str = None) -> dict:
    try:
        r = jira_sess.get(f"{JIRA_URL}/rest/api/2/issue/{issue_key}/transitions", verify=SSL_VERIFY)
        r.raise_for_status()
        transitions = r.json().get("transitions", [])
        target_id = next((t["id"] for t in transitions if str(t["id"]) == str(transition) or t.get("name","").lower() == str(transition).lower()), None)
        if not target_id:
            avail = [f"{t.get('name', '?')} ({t['id']})" for t in transitions]
            return {"error": f"Transition '{transition}' not found. Available: {', '.join(avail)}"}
        payload = {"transition": {"id": target_id}}
        if comment: payload["update"] = {"comment": [{"add": {"body": comment}}]}
        r = jira_sess.post(f"{JIRA_URL}/rest/api/2/issue/{issue_key}/transitions", json=payload, verify=SSL_VERIFY)
        r.raise_for_status()
        return {"status": "success", "issue": issue_key, "new_status": transition}
    except Exception as e: return [{"error": str(e)}]

# === CONFLUENCE ===
@mcp.tool()
def confluence_get_page(page_id: str) -> dict:
    try:
        r = confl_sess.get(f"{CONFLUENCE_URL}/rest/api/content/{page_id}",
            params={"expand": "body.storage,space"}, verify=SSL_VERIFY)
        r.raise_for_status()
        d = r.json()
        return {"title": d.get("title"), "space": d.get("space",{}).get("key","Unknown"), "content": d.get("body",{}).get("storage",{}).get("value","")}
    except Exception as e: return {"error": str(e)}

@mcp.tool()
def confluence_search_by_title(space_key: str, title: str) -> list:
    try:
        r = confl_sess.get(f"{CONFLUENCE_URL}/rest/api/content",
            params={"spaceKey": space_key, "title": title, "expand": "space,history"},
            verify=SSL_VERIFY)
        r.raise_for_status()
        results = []
        for p in r.json().get("results", []):
            history = p.get("history", {})
            last_updated = history.get("lastUpdated", {})
            updated_time = last_updated.get("when", "N/A")
            results.append({
                "id": p.get("id"), "title": p.get("title"),
                "space": p.get("space", {}).get("key", "Unknown"),
                "updated": updated_time
            })
        return results
    except Exception as e: return [{"error": str(e)}]

@mcp.tool()
def confluence_create_page(space_key: str, title: str, content: str, parent_id: str = None) -> dict:
    try:
        body_val = content if "<" in content else f"<p>{content}</p>"
        payload = {"type": "page", "title": title, "space": {"key": space_key},
                   "body": {"storage": {"value": body_val, "representation": "storage"}}}
        if parent_id: payload["ancestors"] = [{"id": parent_id}]
        r = confl_sess.post(f"{CONFLUENCE_URL}/rest/api/content", json=payload, verify=SSL_VERIFY)
        r.raise_for_status()
        page_id = r.json()["id"]
        return {"status": "success", "id": page_id, "url": f"{CONFLUENCE_URL}/pages/viewpage.action?pageId={page_id}"}
    except Exception as e: return {"error": str(e)}

@mcp.tool()
def confluence_update_page(page_id: str, new_content: str, title: str = None) -> dict:
    try:
        r = confl_sess.get(f"{CONFLUENCE_URL}/rest/api/content/{page_id}?expand=version,space,body.storage", verify=SSL_VERIFY)
        r.raise_for_status()
        page = r.json()
        body_val = new_content if "<" in new_content else f"<p>{new_content}</p>"
        payload = {
            "type": page.get("type", "page"), "title": title or page.get("title"),
            "space": {"key": page.get("space", {}).get("key")},
            "body": {"storage": {"value": body_val, "representation": "storage"}},
            "version": {"number": page.get("version", {}).get("number", 1) + 1}
        }
        r = confl_sess.put(f"{CONFLUENCE_URL}/rest/api/content/{page_id}", json=payload, verify=SSL_VERIFY)
        r.raise_for_status()
        return {"status": "success", "id": page_id, "version": payload["version"]["number"]}
    except Exception as e: return {"error": str(e)}

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
