#!/usr/bin/env python3
"""Publica no Instagram o post do dia, a partir de public/ig/AAAA-MM-DD/.

A pasta do dia tem 01.jpg, 02.jpg... (JPEG, até 10) e legenda.txt.
Uma imagem vira post simples; duas ou mais viram carrossel.
Se houver reel.mp4 no lugar das imagens, publica um Reel (também no feed), com
capa.jpg (opcional, JPEG) como capa e legenda.txt.
Para repetir um Reel sem copiar o vídeo, a pasta do dia tem reel.txt com o nome
da pasta original (ex.: 2027-01-02) e uma legenda.txt própria; a primeira linha
da legenda precisa ser diferente das outras, pois é ela que evita repetir post.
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
  INTERVALO_MIN minutos mínimos entre dois posts de feed (padrão 60); se o último
                saiu há menos tempo, a execução espera antes de publicar
  MAX_POSTS_DIA máximo de posts de feed (posts e Reels) por dia em Brasília
                (padrão 3); acima disso a execução para sem publicar
  STORY         número do horário de story (1 a 5): publica só stories/0N.jpg do dia,
                no Instagram e, se possível, na Página do Facebook. Sem STORY e sem
                PASTA, a execução diária publica só o post (os stories têm horário).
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
# Subcódigos que a Meta usa quando trava a conta por excesso de publicações
# (vistos em 19, 21 e 22/12/2026).
BLOQUEIOS = ("2207051", "5258005")
AGENTE = "Mozilla/5.0 (compatible; InstitutoOrtegaPublicador/1.0; +https://institutoortega.com)"


def falha(msg):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(1)


def graph(metodo, caminho, params=None):
    versao = os.environ.get("GRAPH_VERSION", "v24.0")
    url = f"https://graph.facebook.com/{versao}/{caminho}"
    params = dict(params or {})
    params.setdefault("access_token", os.environ["IG_TOKEN"])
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
        if any(c in corpo for c in BLOQUEIOS):
            print("AVISO: o Instagram bloqueou temporariamente a conta por excesso de "
                  "atividade. Não adianta tentar de novo agora; espere algumas horas "
                  "(às vezes um dia) e publique um post de cada vez.", file=sys.stderr)
        falha(f"Graph API {metodo} {caminho}: HTTP {e.code}: {corpo}")


def conferir_url(url, formato="jpeg"):
    bloqueios = 0
    for tentativa in range(10):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=30) as r:
                tipo = r.headers.get("Content-Type", "")
                if r.status == 200 and formato in tipo:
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
    falha(f"arquivo não está no ar como {formato.upper()}: {url}")


def aguardar_container(cid):
    for _ in range(60):  # até 10 min: vídeo demora mais que imagem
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


def respeitar_ritmo(ig_user):
    """Evita rajadas de posts, que levaram o Instagram a bloquear a conta.
    Para se o dia já tem MAX_POSTS_DIA posts de feed; espera se o último saiu
    há menos de INTERVALO_MIN minutos."""
    intervalo = dt.timedelta(minutes=int(os.environ.get("INTERVALO_MIN", "60")))
    maximo = int(os.environ.get("MAX_POSTS_DIA", "3"))
    agora = dt.datetime.now(dt.timezone.utc)
    hoje = agora.astimezone(BRASILIA).date()
    horarios = [dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") for m in recentes(ig_user)]
    do_dia = [t for t in horarios if t.astimezone(BRASILIA).date() == hoje]
    if len(do_dia) >= maximo:
        falha(f"já saíram {len(do_dia)} posts hoje (limite {maximo}); este fica para outro dia, "
              "para não arriscar novo bloqueio do Instagram")
    if horarios:
        espera = max(horarios) + intervalo - agora
        if espera.total_seconds() > 0:
            print(f"Último post saiu há menos de {intervalo}; esperando {int(espera.total_seconds() // 60) + 1} min.")
            time.sleep(espera.total_seconds())


def publicar_container(ig_user, cid, legenda):
    """media_publish; se a Meta responder com erro mas o post sair mesmo assim
    (aconteceu com o bloqueio 2207051), confere o feed e segue como sucesso."""
    try:
        return graph("POST", f"{ig_user}/media_publish", {"creation_id": cid})
    except SystemExit:
        time.sleep(30)
        primeira = legenda.splitlines()[0].strip()
        for m in recentes(ig_user):
            if (m.get("caption") or "").splitlines()[:1] == [primeira]:
                print(f"Aviso: a Meta respondeu com erro, mas o post está no ar (mídia {m['id']}).")
                return {"id": m["id"]}
        raise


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
    ig_user = os.environ.get("IG_USER_ID") or config["ig_user_id"]
    slot = os.environ.get("STORY")
    if slot and os.environ.get("AGENDADO") == "sim" and config.get("stories_ativos") is False:
        print("Stories pausados (scripts/ig/config.json: stories_ativos = false). Para religar, ponha true.")
        return
    if slot and os.environ.get("CRON") and not os.environ.get("PASTA"):
        slot = story_devido(ig_user, data)
        if not slot:
            return
    if slot and not (pasta / "stories" / f"{int(slot):02d}.jpg").is_file() and not os.environ.get("PASTA"):
        publicar_story_reserva(data, site, simular, ig_user, int(slot))
        return
    if not slot and not os.environ.get("PASTA") and not (
            (pasta / "01.jpg").is_file() or video_do_reel(pasta)):
        reserva = post_da_reserva(ig_user, simular)
        if reserva:
            nome = "reserva/posts/" + reserva.name
            print(f"Sem post programado para {data}: uso o post de reserva {reserva.name}.")
            publicar_post(reserva, nome, data, site, simular, ig_user, sorted(reserva.glob("[0-9][0-9].jpg")))
        else:
            falha(f"Sem post para {data} e a reserva acabou (public/ig/reserva/posts).")
        return
    if not pasta.is_dir():
        print(f"Sem post para {data} ({pasta}). Nada a publicar.")
        return

    imagens = sorted(pasta.glob("[0-9][0-9].jpg"))
    stories = sorted((pasta / "stories").glob("[0-9][0-9].jpg"))
    reel = video_do_reel(pasta)
    if os.environ.get("STORY"):
        imagens, reel = [], None
    if not imagens and not stories and not reel:
        falha(f"{pasta} não tem 01.jpg, reel.mp4 nem stories/01.jpg")
    if imagens and reel:
        falha(f"{pasta} tem Reel e imagens: use só um dos dois por dia")
    for img in stories:
        if img.read_bytes()[:3] != b"\xff\xd8\xff":
            falha(f"stories/{img.name} não é JPEG")
    if slot:
        publicar_story_do_horario(nome, data, site, simular, ig_user, pasta, int(slot))
        return
    if imagens:
        publicar_post(pasta, nome, data, site, simular, ig_user, imagens)
    elif reel:
        publicar_reel(pasta, nome, data, site, simular, ig_user, reel)
    if stories and os.environ.get("PASTA"):
        publicar_stories(nome, data, site, simular, ig_user, stories)
    elif stories:
        print(f"{len(stories)} story(s) do dia saem nos horários do workflow de stories.")


def ler_legenda(pasta):
    legenda_arq = pasta / "legenda.txt"
    if not legenda_arq.is_file():
        falha(f"{pasta} não tem legenda.txt")
    legenda = legenda_arq.read_text(encoding="utf-8").strip()
    if len(legenda) > 2200:
        falha(f"legenda com {len(legenda)} caracteres (máximo 2.200)")
    if legenda.count("#") > 30:
        falha("legenda com mais de 30 hashtags")
    return legenda


def video_do_reel(pasta):
    """Vídeo do dia: reel.mp4 da pasta ou, numa repetição, o da pasta citada em reel.txt."""
    if (pasta / "reel.mp4").is_file():
        return pasta / "reel.mp4"
    repete = pasta / "reel.txt"
    if not repete.is_file():
        return None
    video = RAIZ / "public" / "ig" / repete.read_text(encoding="utf-8").strip() / "reel.mp4"
    if not video.is_file():
        falha(f"{repete} aponta para um vídeo que não existe: {video}")
    return video


def publicar_reel(pasta, nome, data, site, simular, ig_user, reel):
    if reel.read_bytes()[4:8] != b"ftyp":
        falha("reel.mp4 não é MP4")
    legenda = ler_legenda(pasta)
    params = {
        "media_type": "REELS",
        "video_url": f"{site}/ig/{reel.parent.name}/{reel.name}",
        "caption": legenda,
        "share_to_feed": "true",
    }
    capa = reel.parent / "capa.jpg"
    if capa.is_file():
        if capa.read_bytes()[:3] != b"\xff\xd8\xff":
            falha("capa.jpg não é JPEG")
        params["cover_url"] = f"{site}/ig/{reel.parent.name}/{capa.name}"
    print(f"Reel {nome}: legenda com {len(legenda)} caracteres.")
    for chave, formato in (("video_url", "mp4"), ("cover_url", "jpeg")):
        if chave in params and conferir_url(params[chave], formato):
            print(f"  ok {params[chave]}")
    if simular:
        print("Simulação: arquivos e URLs conferidos, nada publicado.")
        return
    anterior = ja_publicado(ig_user, data, legenda, checar_dia=not os.environ.get("PASTA"))
    if anterior:
        print(f"Reel {nome} já publicado ou já há post hoje (mídia {anterior}). Não publico de novo.")
        return
    respeitar_ritmo(ig_user)
    cid = graph("POST", f"{ig_user}/media", params)["id"]
    aguardar_container(cid)
    pub = publicar_container(ig_user, cid, legenda)
    info = graph("GET", pub["id"], {"fields": "permalink"})
    print(f"Reel publicado: {info.get('permalink', pub['id'])}")


def publicar_post(pasta, nome, data, site, simular, ig_user, imagens):
    if len(imagens) > 10:
        falha("carrossel aceita no máximo 10 imagens")
    for img in imagens:
        if img.read_bytes()[:3] != b"\xff\xd8\xff":
            falha(f"{img.name} não é JPEG")
    legenda = ler_legenda(pasta)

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

    respeitar_ritmo(ig_user)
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
    pub = publicar_container(ig_user, cid, legenda)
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


RESERVA = RAIZ / "public" / "ig" / "reserva"


def post_da_reserva(ig_user, simular):
    """Primeiro post atemporal da reserva que ainda não saiu no feed."""
    pastas = sorted(p for p in (RESERVA / "posts").glob("*") if (p / "01.jpg").is_file())
    if simular or not pastas:
        return pastas[0] if pastas else None
    r = graph("GET", f"{ig_user}/media", {"fields": "caption", "limit": "100"}).get("data", [])
    feitas = {(m.get("caption") or "").splitlines()[0].strip() for m in r if m.get("caption")}
    for p in pastas:
        if ler_legenda(p).splitlines()[0].strip() not in feitas:
            return p
    return None


def publicar_story_reserva(data, site, simular, ig_user, n):
    """Story atemporal quando o dia não tem o story do horário (rodízio pela data)."""
    lista = sorted((RESERVA / "stories").glob("[0-9][0-9].jpg"))
    if not lista:
        falha(f"Sem story {n:02d} para {data} e sem reserva em public/ig/reserva/stories.")
    i = (dt.date.fromisoformat(data).toordinal() * 5 + n - 1) % len(lista)
    print(f"Sem story {n:02d} programado para {data}: uso a reserva {lista[i].name}.")
    publicar_story_do_horario("reserva", data, site, simular, ig_user, RESERVA, n, lista[i])


HORA_STORY = {1: 9, 2: 11, 3: 14, 4: 17, 5: 20}


def stories_de_hoje(ig_user, data):
    ativos = graph("GET", f"{ig_user}/stories", {"fields": "id,timestamp"}).get("data", [])
    return [m for m in ativos if dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            .astimezone(BRASILIA).date().isoformat() == data]


def story_devido(ig_user, data):
    """Execução agendada: o GitHub atrasa horas, então publica o próximo story que já
    venceu (pela hora de Brasília), e nunca um story de horário que ainda não chegou."""
    n = len(stories_de_hoje(ig_user, data)) + 1
    agora = dt.datetime.now(BRASILIA)
    if n > 5:
        print("Os 5 stories de hoje já saíram.")
        return None
    if agora.date().isoformat() != data or agora.hour < HORA_STORY[n]:
        print(f"O story {n:02d} só sai a partir das {HORA_STORY[n]}h. Nada a publicar agora.")
        return None
    return str(n)


def publicar_story_do_horario(nome, data, site, simular, ig_user, pasta, n, img=None):
    img = img or pasta / "stories" / f"{n:02d}.jpg"
    if not img.is_file():
        print(f"Sem story {n:02d} para {data}. Nada a publicar.")
        return
    if img.read_bytes()[:3] != b"\xff\xd8\xff":
        falha(f"stories/{img.name} não é JPEG")
    url = f"{site}/ig/{nome}/stories/{img.name}"
    if conferir_url(url):
        print(f"  ok {url}")
    if simular:
        print("Simulação: story conferido, nada publicado.")
        return
    hoje = stories_de_hoje(ig_user, data)
    if len(hoje) >= n:
        print(f"Já há {len(hoje)} story(s) hoje; o {n:02d} já saiu. Não publico de novo.")
        return
    cid = graph("POST", f"{ig_user}/media", {"image_url": url, "media_type": "STORIES"})["id"]
    aguardar_container(cid)
    for tentativa in range(4):
        try:
            pub = graph("POST", f"{ig_user}/media_publish", {"creation_id": cid})
            break
        except SystemExit:
            if tentativa == 3:
                raise
            time.sleep(20)
    print(f"Story {n:02d} publicado no Instagram: {pub['id']}")
    story_na_pagina(url)


def story_na_pagina(url):
    """Mesmo story na Página do Facebook. Falha aqui não derruba o Instagram."""
    arq = RAIZ / "scripts" / "fb" / "config.json"
    if not arq.is_file():
        return
    fb = json.loads(arq.read_text(encoding="utf-8"))
    if not fb.get("ativo") or not fb.get("stories", True):
        return
    try:
        page = fb["page_id"]
        token = graph("GET", page, {"fields": "access_token"})["access_token"]
        foto = graph("POST", f"{page}/photos", {"url": url, "published": "false", "access_token": token})["id"]
        r = graph("POST", f"{page}/photo_stories", {"photo_id": foto, "access_token": token})
        print(f"Story publicado na Página: {r.get('post_id') or r.get('id') or r}")
    except SystemExit:
        print("Aviso: o story não saiu na Página do Facebook (o do Instagram saiu).")


if __name__ == "__main__":
    main()
