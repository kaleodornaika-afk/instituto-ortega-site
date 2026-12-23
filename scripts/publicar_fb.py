#!/usr/bin/env python3
"""Publica na Página do Facebook o post do dia, a partir de public/fb/AAAA-MM-DD/.

Se não houver public/fb/AAAA-MM-DD/, mas o Instagram tiver um Reel no dia
(public/ig/AAAA-MM-DD/reel.mp4), o mesmo vídeo vai para a Página. Posts de
imagem e stories do Instagram não vão para o Facebook.

A pasta do dia tem legenda.txt e:
  video.mp4  vídeo (vertical ou horizontal), publicado como vídeo da Página; ou
  01.jpg     foto (JPEG), publicada como post com foto.
Os arquivos precisam estar no ar em SITE_URL/fb/AAAA-MM-DD/.

Usa o mesmo IG_TOKEN (usuário do sistema), que precisa ter também
pages_show_list, pages_read_engagement e pages_manage_posts. O token da Página
é obtido a partir dele a cada execução.

Variáveis: IG_TOKEN, AGENDADO, DATA, PASTA, SIMULAR, SITE_URL (como em publicar_ig.py).
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publicar_ig import BRASILIA, RAIZ, conferir_url, falha, graph, ler_legenda  # noqa: E402


def main():
    config = json.loads((RAIZ / "scripts" / "fb" / "config.json").read_text(encoding="utf-8"))
    if os.environ.get("AGENDADO") == "sim" and not config.get("ativo"):
        print("Publicação no Facebook desligada (scripts/fb/config.json: ativo = false).")
        return
    data = os.environ.get("DATA") or dt.datetime.now(BRASILIA).date().isoformat()
    simular = os.environ.get("SIMULAR", "").lower() == "sim"
    site = os.environ.get("SITE_URL", "https://institutoortega.com").rstrip("/")
    nome = os.environ.get("PASTA") or data
    pasta = RAIZ / "public" / "fb" / nome
    base = "fb"
    if not pasta.is_dir() and (RAIZ / "public" / "ig" / nome / "reel.mp4").is_file():
        pasta, base = RAIZ / "public" / "ig" / nome, "ig"
    if not pasta.is_dir():
        print(f"Sem post do Facebook para {data}. Nada a publicar.")
        return

    legenda = ler_legenda(pasta)
    video = pasta / ("reel.mp4" if base == "ig" else "video.mp4")
    foto = pasta / "01.jpg"
    if video.is_file():
        if video.read_bytes()[4:8] != b"ftyp":
            falha(f"{video.name} não é MP4")
        url, formato = f"{site}/{base}/{nome}/{video.name}", "mp4"
    elif foto.is_file():
        if foto.read_bytes()[:3] != b"\xff\xd8\xff":
            falha("01.jpg não é JPEG")
        url, formato = f"{site}/fb/{nome}/01.jpg", "jpeg"
    else:
        falha(f"{pasta} não tem video.mp4 nem 01.jpg")
    print(f"Facebook {nome}: {formato}, legenda com {len(legenda)} caracteres.")
    if conferir_url(url, formato):
        print(f"  ok {url}")
    if simular:
        print("Simulação: arquivos e URLs conferidos, nada publicado.")
        return

    page_id = config["page_id"]
    token = graph("GET", page_id, {"fields": "access_token"})["access_token"]
    primeira = legenda.splitlines()[0].strip()
    recentes = graph("GET", f"{page_id}/posts", {"fields": "message,created_time", "limit": "10",
                                                  "access_token": token}).get("data", [])
    for p in recentes:
        if (p.get("message") or "").splitlines()[:1] == [primeira]:
            print(f"Já publicado na Página (post {p['id']}). Não publico de novo.")
            return

    if formato == "mp4":
        r = graph("POST", f"{page_id}/videos", {"file_url": url, "description": legenda,
                                                "access_token": token})
    else:
        r = graph("POST", f"{page_id}/photos", {"url": url, "message": legenda,
                                                "access_token": token})
    print(f"Publicado na Página: {r.get('post_id') or r.get('id')}")


if __name__ == "__main__":
    main()
