#!/usr/bin/env python3
"""Publica no Instagram o post do dia, a partir de public/ig/AAAA-MM-DD/.

A pasta do dia tem 01.jpg, 02.jpg... (JPEG, até 10) e legenda.txt.
Uma imagem vira post simples; duas ou mais viram carrossel.
Se houver stories/01.jpg, 02.jpg... (1080x1920), cada imagem vira um story,
publicado depois do post. O dia pode ter só stories.
As imagens precisam estar no ar em SITE_URL/ig/AAAA-MM-DD/ (o Cloudflare
publica public/ a cada alteração no main).

Variáveis de ambiente:
  IG_TOKEN      token do usuário do sistema (segredo do repositório)
  IG_USER_ID    id da conta do Instagram (padrão: scripts/ig/config.json)
  AGENDADO      "sim" na execução agendada: só publica se config.json tiver "ativo": true
  SITE_URL      padrão https://institutoortega.com
  GRAPH_VERSION padrão v24.0
  DATA          AAAA-MM-DD (padrão: hoje em Brasília)
  PASTA         nome de outra pasta em public/ig/ (publicação avulsa ou em lote);
                dispensa a regra de um post por dia
  SIMULAR       "sim" para só conferir arquivos e URLs, sem publicar
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BRASILIA = dt.timezone(dt.timedelta(hours=-3))
# O Cloudflare recusa (403) o agente padrão do Python; usamos um nome próprio.
AGENTE = "Mozilla/5.0 (compatible; InstitutoOrtegaPublicador/1.0; +https://institutoortega.com)"


def falha(msg):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(1)


def graph(metodo, caminho, params=None):
    versao = os.environ.get("GRAPH_VERSION", "v24.0")
    url = f"https://graph.facebook.com/{versao}/{caminho}"
    params = dict(params or {})
    params["access_token"] = os.environ["IG_TOKEN"]
    dados = urllib.parse.urlencode(params).encode()
    if metodo == "GET":
        req = urllib.request.Request(f"{url}?{dados.decode()}")
    else:
        req = urllib.request.Request(url, data=dados, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        corpo = e.read().decode(errors="replace")
        falha(f"Graph API {metodo} {caminho}: HTTP {e.code}: {corpo}")


def conferir_url(url):
    bloqueios = 0
    for tentativa in range(10):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=30) as r:
                tipo = r.headers.get("Content-Type", "")
                if r.status == 200 and "jpeg" in tipo:
                    return True
                print(f"  {url}: status {r.status}, tipo {tipo!r}")
        except urllib.error.HTTPError as e:
            print(f"  {url}: {e}")
            if e.code in (403, 429, 503):
                bloqueios += 1
                if bloqueios >= 3:
                    # Proteção anti-robô do Cloudflare barrando o GitHub, não a Meta.
                    # Seguimos: se a Meta não conseguir baixar, o container dá erro.
                    print("  aviso: conferência barrada pelo site; a Meta tentará baixar mesmo assim")
                    return False
        except urllib.error.URLError as e:
            print(f"  {url}: {e}")
        time.sleep(30)
    falha(f"imagem não está no ar como JPEG: {url}")


def aguardar_container(cid):
    for _ in range(30):
        st = graph("GET", cid, {"fields": "status_code,status"})
        codigo = st.get("status_code")
        if codigo == "FINISHED":
            return
        if codigo in ("ERROR", "EXPIRED"):
            falha(f"container {cid}: {st}")
        time.sleep(10)
    falha(f"container {cid} não ficou pronto a tempo")


def recentes(ig_user):
    r = graph("GET", f"{ig_user}/media", {"fields": "id,timestamp,caption", "limit": "25"})
    return r.get("data", [])


def ja_publicado(ig_user, data, legenda, checar_dia):
    primeira = legenda.splitlines()[0].strip()
    for m in recentes(ig_user):
        if (m.get("caption") or "").splitlines()[:1] == [primeira]:
            return m["id"]
        ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        if checar_dia and ts.astimezone(BRASILIA).date().isoformat() == data:
            return m["id"]
    return None


def main():
    config = json.loads((RAIZ / "scripts" / "ig" / "config.json").read_text(encoding="utf-8"))
    if os.environ.get("AGENDADO") == "sim" and not config.get("ativo"):
        print("Publicação automática desligada (scripts/ig/config.json: ativo = false).")
        return
    data = os.environ.get("DATA") or dt.datetime.now(BRASILIA).date().isoformat()
    simular = os.environ.get("SIMULAR", "").lower() == "sim"
    site = os.environ.get("SITE_URL", "https://institutoortega.com").rstrip("/")
    nome = os.environ.get("PASTA") or data
    pasta = RAIZ / "public" / "ig" / nome
    if not pasta.is_dir():
        print(f"Sem post para {data} ({pasta}). Nada a publicar.")
        return

    imagens = sorted(pasta.glob("[0-9][0-9].jpg"))
    stories = sorted((pasta / "stories").glob("[0-9][0-9].jpg"))
    if not imagens and not stories:
        falha(f"{pasta} não tem 01.jpg nem stories/01.jpg")
    for img in stories:
        if img.read_bytes()[:3] != b"\xff\xd8\xff":
            falha(f"stories/{img.name} não é JPEG")
    ig_user = os.environ.get("IG_USER_ID") or config["ig_user_id"]
    if imagens:
        publicar_post(pasta, nome, data, site, simular, ig_user, imagens)
    if stories:
        publicar_stories(nome, data, site, simular, ig_user, stories)


def publicar_post(pasta, nome, data, site, simular, ig_user, imagens):
    if len(imagens) > 10:
        falha("carrossel aceita no máximo 10 imagens")
    for img in imagens:
        if img.read_bytes()[:3] != b"\xff\xd8\xff":
            falha(f"{img.name} não é JPEG")
    legenda_arq = pasta / "legenda.txt"
    if not legenda_arq.is_file():
        falha(f"{pasta} não tem legenda.txt")
    legenda = legenda_arq.read_text(encoding="utf-8").strip()
    if len(legenda) > 2200:
        falha(f"legenda com {len(legenda)} caracteres (máximo 2.200)")
    if legenda.count("#") > 30:
        falha("legenda com mais de 30 hashtags")

    urls = [f"{site}/ig/{nome}/{img.name}" for img in imagens]
    print(f"Post {nome}: {len(urls)} imagem(ns), legenda com {len(legenda)} caracteres.")
    for u in urls:
        if conferir_url(u):
            print(f"  ok {u}")
    if simular:
        print("Simulação: arquivos e URLs conferidos, nada publicado.")
        return

    anterior = ja_publicado(ig_user, data, legenda, checar_dia=not os.environ.get("PASTA"))
    if anterior:
        print(f"Post {nome} já publicado ou já há post hoje (mídia {anterior}). Não publico de novo.")
        return

    if len(urls) == 1:
        cid = graph("POST", f"{ig_user}/media", {"image_url": urls[0], "caption": legenda})["id"]
    else:
        filhos = []
        for u in urls:
            f = graph("POST", f"{ig_user}/media", {"image_url": u, "is_carousel_item": "true"})["id"]
            aguardar_container(f)
            filhos.append(f)
        cid = graph("POST", f"{ig_user}/media", {
            "media_type": "CAROUSEL", "children": ",".join(filhos), "caption": legenda,
        })["id"]
    aguardar_container(cid)
    pub = graph("POST", f"{ig_user}/media_publish", {"creation_id": cid})
    info = graph("GET", pub["id"], {"fields": "permalink"})
    print(f"Publicado: {info.get('permalink', pub['id'])}")


def publicar_stories(nome, data, site, simular, ig_user, stories):
    urls = [f"{site}/ig/{nome}/stories/{img.name}" for img in stories]
    print(f"Stories {nome}: {len(urls)} imagem(ns).")
    for u in urls:
        if conferir_url(u):
            print(f"  ok {u}")
    if simular:
        print("Simulação: stories conferidos, nada publicado.")
        return
    if not os.environ.get("PASTA"):
        ativos = graph("GET", f"{ig_user}/stories", {"fields": "id,timestamp"}).get("data", [])
        for m in ativos:
            ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if ts.astimezone(BRASILIA).date().isoformat() == data:
                print(f"Já há story de hoje (mídia {m['id']}). Não publico os stories de novo.")
                return
    for u in urls:
        cid = graph("POST", f"{ig_user}/media", {"image_url": u, "media_type": "STORIES"})["id"]
        aguardar_container(cid)
        pub = graph("POST", f"{ig_user}/media_publish", {"creation_id": cid})
        print(f"Story publicado: {pub['id']}")
        time.sleep(20)


if __name__ == "__main__":
    main()
