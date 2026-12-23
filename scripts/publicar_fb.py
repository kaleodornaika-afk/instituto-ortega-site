#!/usr/bin/env python3
"""Publica na Página do Facebook o post do dia, a partir de public/fb/AAAA-MM-DD/.

Ordem de escolha do dia:
  1. public/fb/AAAA-MM-DD/ (post próprio da Página);
  2. o post do Instagram do mesmo dia (Reel ou imagens de public/ig/AAAA-MM-DD/);
  3. o próximo post da fila (scripts/fb/fila.json), com as mesmas imagens do
     Instagram; a fila pula o que já saiu na Página e os dias de "sem_post".
Stories não vão para o Facebook. "link na bio" vira o endereço do site.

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
from publicar_ig import BRASILIA, RAIZ, conferir_url, falha, graph, ler_legenda, video_do_reel  # noqa: E402


def main():
    config = json.loads((RAIZ / "scripts" / "fb" / "config.json").read_text(encoding="utf-8"))
    if os.environ.get("AGENDADO") == "sim" and not config.get("ativo"):
        print("Publicação no Facebook desligada (scripts/fb/config.json: ativo = false).")
        return
    data = os.environ.get("DATA") or dt.datetime.now(BRASILIA).date().isoformat()
    simular = os.environ.get("SIMULAR", "").lower() == "sim"
    site = os.environ.get("SITE_URL", "https://institutoortega.com").rstrip("/")
    nome = os.environ.get("PASTA") or data
    page_id = config["page_id"]
    sessao = {}

    def pagina():
        if not sessao:
            sessao["token"] = graph("GET", page_id, {"fields": "access_token"})["access_token"]
            posts = graph("GET", f"{page_id}/posts", {"fields": "message,created_time", "limit": "100",
                                                      "access_token": sessao["token"]}).get("data", [])
            sessao["primeiras"] = {((p.get("message") or "").splitlines() or [""])[0].strip() for p in posts}
        return sessao

    pasta = RAIZ / "public" / "fb" / nome
    base = "fb"
    ig_dia = RAIZ / "public" / "ig" / nome
    if not pasta.is_dir() and (video_do_reel(ig_dia) or (ig_dia / "01.jpg").is_file()):
        pasta, base = ig_dia, "ig"
    if not pasta.is_dir() and not os.environ.get("PASTA"):
        fila = json.loads((RAIZ / "scripts" / "fb" / "fila.json").read_text(encoding="utf-8"))
        if data in fila.get("sem_post", []):
            print(f"{data} está em sem_post. Nada a publicar.")
            return
        for item in fila["pastas"]:
            cand = RAIZ / "public" / "ig" / item
            primeira = ler_legenda(cand).splitlines()[0].strip()
            if simular or primeira not in pagina()["primeiras"]:
                pasta, base, nome = cand, "ig", item
                print(f"Da fila: {item}")
                break
    if not pasta.is_dir():
        print(f"Sem post do Facebook para {data}. Nada a publicar.")
        return

    legenda = ler_legenda(pasta)
    if base == "ig":
        legenda = legenda.replace("no link da bio", "em https://institutoortega.com")
        legenda = legenda.replace("link na bio", "https://institutoortega.com")
    video = video_do_reel(pasta) if base == "ig" else pasta / "video.mp4"
    fotos = sorted(pasta.glob("[0-9][0-9].jpg"))
    if video and video.is_file():
        if video.read_bytes()[4:8] != b"ftyp":
            falha(f"{video.name} não é MP4")
        urls, formato = [f"{site}/{base}/{video.parent.name}/{video.name}"], "mp4"
    elif fotos:
        for f in fotos:
            if f.read_bytes()[:3] != b"\xff\xd8\xff":
                falha(f"{f.name} não é JPEG")
        urls, formato = [f"{site}/{base}/{nome}/{f.name}" for f in fotos], "jpeg"
    else:
        falha(f"{pasta} não tem vídeo nem imagens")
    print(f"Facebook {nome}: {len(urls)} {formato}, legenda com {len(legenda)} caracteres.")
    for u in urls:
        if conferir_url(u, formato):
            print(f"  ok {u}")
    if simular:
        print("Simulação: arquivos e URLs conferidos, nada publicado.")
        return

    sess = pagina()
    token = sess["token"]
    if legenda.splitlines()[0].strip() in sess["primeiras"]:
        print("Já publicado na Página. Não publico de novo.")
        return

    if formato == "mp4":
        r = graph("POST", f"{page_id}/videos", {"file_url": urls[0], "description": legenda,
                                                "access_token": token})
    elif len(urls) == 1:
        r = graph("POST", f"{page_id}/photos", {"url": urls[0], "message": legenda,
                                                "access_token": token})
    else:
        ids = [graph("POST", f"{page_id}/photos", {"url": u, "published": "false",
                                                   "access_token": token})["id"] for u in urls]
        params = {"message": legenda, "access_token": token}
        for i, fid in enumerate(ids):
            params[f"attached_media[{i}]"] = json.dumps({"media_fbid": fid})
        r = graph("POST", f"{page_id}/feed", params)
    print(f"Publicado na Página: {r.get('post_id') or r.get('id')}")


if __name__ == "__main__":
    main()
