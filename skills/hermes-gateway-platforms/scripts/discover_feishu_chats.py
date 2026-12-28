#!/usr/bin/env python3
"""Discover Feishu/Lark chat IDs for Hermes Home Channel setup.

Usage:
    python3 scripts/discover_feishu_chats.py

Requires: FEISHU_APP_ID and FEISHU_APP_SECRET env vars (or pass as args).
"""

import argparse
import json
import os
import sys

try:
    import requests
except ImportError:
    print("pip install requests")
    sys.exit(1)


def get_token(app_id: str, app_secret: str, domain: str = "feishu") -> str:
    host = "open.feishu.cn" if domain == "feishu" else "open.larksuite.com"
    resp = requests.post(
        f"https://{host}/open-apis/auth/v3/tenant_access_token/internal",
        json={"app_id": app_id, "app_secret": app_secret},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Token error: {data}")
    return data["tenant_access_token"]


def list_chats(token: str, domain: str = "feishu") -> list[dict]:
    host = "open.feishu.cn" if domain == "feishu" else "open.larksuite.com"
    chats = []
    page_token = None
    while True:
        params = {"page_size": 100}
        if page_token:
            params["page_token"] = page_token
        resp = requests.get(
            f"https://{host}/open-apis/im/v1/chats",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"API error: {data}")
        items = data.get("data", {}).get("items", [])
        chats.extend(items)
        page_token = data.get("data", {}).get("page_token")
        if not page_token or not items:
            break
    return chats


def main() -> int:
    parser = argparse.ArgumentParser(description="List Feishu chats where the bot is a member")
    parser.add_argument("--app-id", default=os.environ.get("FEISHU_APP_ID"))
    parser.add_argument("--app-secret", default=os.environ.get("FEISHU_APP_SECRET"))
    parser.add_argument("--domain", default=os.environ.get("FEISHU_DOMAIN", "feishu"))
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    if not args.app_id or not args.app_secret:
        print("Error: set FEISHU_APP_ID and FEISHU_APP_SECRET env vars, or pass --app-id and --app-secret")
        return 1

    token = get_token(args.app_id, args.app_secret, args.domain)
    chats = list_chats(token, args.domain)

    if args.json:
        print(json.dumps(chats, indent=2, ensure_ascii=False))
        return 0

    print(f"Found {len(chats)} chat(s):\n")
    for chat in chats:
        cid = chat.get("chat_id", "N/A")
        name = chat.get("name", "(unnamed)")
        ctype = chat.get("chat_mode", "?")
        print(f"  {name}")
        print(f"    chat_id : {cid}")
        print(f"    mode    : {ctype}")
        print()

    if chats:
        print("Set Home Channel in ~/.hermes/.env:")
        print(f"  FEISHU_HOME_CHANNEL={chats[0]['chat_id']}")
        print(f"  FEISHU_HOME_CHANNEL_NAME={chats[0]['name']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
