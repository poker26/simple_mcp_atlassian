#!/usr/bin/env python3
import os, sys, requests, logging, json
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

logging.basicConfig(stream=sys.stderr, level=logging.INFO, format='%(levelname)s: %(message)s')
load_dotenv()
mcp = FastMCP("atlassian-dc")

JIRA_URL = os.environ["JIRA_BASE_URL"].rstrip("/")
CONFLUENCE_URL = os.environ["CONFLUENCE_BASE_URL"].rstrip("/")
JIRA_PAT = os.environ.get("JIRA_PAT", "")
CONFLUENCE_PAT = os.environ.get("CONFLUENCE_PAT", "")

SSL_VERIFY = os.environ.get("SSL_VERIFY", "true").lower() in ("true", "1", "yes")

def _make_session(token: str) -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "MCP-Cursor/1.0"
    })
    if token: s.headers["Authorization"] = f"Bearer {token}"
    return s

jira_sess = _make_session(JIRA_PAT)
confl_sess = _make_session(CONFLUENCE_PAT)

@mcp.tool()
def jira_search(jql: str, max_results: int = 15) -> list:
    try:
        # DC-стандарт: /rest/api/2/search
        r = jira_sess.get(
            f"{JIRA_URL}/rest/api/2/search",
            params={"jql": jql, "maxResults": max_results, "fields": "summary,status,assignee"},
            verify=SSL_VERIFY
        )
        logging.info(f"Request: {r.url} | Status: {r.status_code} | Redirected: {r.history != []}")
        if r.history: logging.info(f"Redirect chain: {[str(resp.status_code) for resp in r.history]}")
        
        r.raise_for_status()
        ct = r.headers.get("Content-Type", "")
        if "application/json" not in ct:
            loc = r.headers.get("Location", "Unknown")
            logging.error(f"Jira returned HTML. Redirect target: {loc}\nPreview: {r.text[:300]}")
            return [{"error": f"Jira returned HTML (likely login page). Check base URL context path."}]
            
        data = r.json()
        return [{"key": i["key"], "summary": i["fields"]["summary"],
                 "status": i["fields"]["status"]["name"],
                 "assignee": i["fields"].get("assignee", {}).get("displayName", "Unassigned")}
                for i in data.get("issues", [])]
    except Exception as e:
        logging.error(f"Jira error: {e}")
        return [{"error": str(e)}]

@mcp.tool()
def confluence_get_page(page_id: str) -> dict:
    try:
        r = confl_sess.get(
            f"{CONFLUENCE_URL}/rest/api/content/{page_id}",
            params={"expand": "body.storage,space"},
            verify=SSL_VERIFY
        )
        r.raise_for_status()
        if "application/json" not in r.headers.get("Content-Type", ""):
            return {"error": "Confluence returned non-JSON. Check URL/PAT."}
        d = r.json()
        return {"title": d["title"], "space": d["space"]["key"], "content": d["body"]["storage"]["value"]}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__": mcp.run()
