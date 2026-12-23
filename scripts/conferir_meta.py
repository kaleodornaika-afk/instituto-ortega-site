#!/usr/bin/env python3
"""Confere, sem publicar nada, se o IG_TOKEN acessa o Instagram e a Página do Facebook."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publicar_ig import RAIZ, graph  # noqa: E402

ig = json.loads((RAIZ / "scripts" / "ig" / "config.json").read_text(encoding="utf-8"))["ig_user_id"]
page = json.loads((RAIZ / "scripts" / "fb" / "config.json").read_text(encoding="utf-8"))["page_id"]

perms = graph("GET", "me/permissions").get("data", [])
print("Permissões do token:", ", ".join(p["permission"] for p in perms if p.get("status") == "granted"))
conta = graph("GET", ig, {"fields": "username,media_count"})
print(f"Instagram ok: @{conta['username']}, {conta['media_count']} posts")
dados = graph("GET", page, {"fields": "name,access_token"})
print(f"Página ok: {dados['name']} (token da Página obtido)")
posts = graph("GET", f"{page}/posts", {"fields": "id", "limit": "1", "access_token": dados["access_token"]})
print(f"Leitura de posts da Página ok ({len(posts.get('data', []))} recente)")
