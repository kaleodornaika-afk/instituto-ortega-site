"""Confere, à noite, se o dia teve post no Instagram, post na Página e os 5 stories.

Se faltar o post do Instagram ou da Página, tenta publicar de novo (o Instagram
usa a reserva se o dia não tiver post). Se ainda faltar algo, termina com erro,
e o GitHub avisa por e-mail que a execução falhou.
"""
import datetime as dt
import json
import os

from publicar_ig import BRASILIA, RAIZ, graph
import publicar_ig
import publicar_fb


def do_dia(itens, data, campo):
    return [m for m in itens if dt.datetime.strptime(m[campo], "%Y-%m-%dT%H:%M:%S%z")
            .astimezone(BRASILIA).date().isoformat() == data]


def contar(ig_user, page, data):
    feed = do_dia(graph("GET", f"{ig_user}/media", {"fields": "id,timestamp", "limit": "10"}).get("data", []), data, "timestamp")
    stories = do_dia(graph("GET", f"{ig_user}/stories", {"fields": "id,timestamp"}).get("data", []), data, "timestamp")
    fb = []
    if page:
        token = graph("GET", page, {"fields": "access_token"})["access_token"]
        posts = graph("GET", f"{page}/posts", {"fields": "id,created_time", "limit": "10", "access_token": token}).get("data", [])
        fb = do_dia(posts, data, "created_time")
    return len(feed), len(stories), len(fb)


def main():
    agora = dt.datetime.now(BRASILIA)
    # O agendamento do GitHub atrasa horas: antes das 21h, confere o dia anterior.
    padrao = agora.date() if agora.hour >= 21 else agora.date() - dt.timedelta(days=1)
    data = os.environ.get("DATA") or padrao.isoformat()
    os.environ["DATA"] = data
    ig_user = os.environ.get("IG_USER_ID") or json.loads((RAIZ / "scripts/ig/config.json").read_text())["ig_user_id"]
    fbc = json.loads((RAIZ / "scripts/fb/config.json").read_text())
    page = fbc["page_id"] if fbc.get("ativo") else None
    feed, stories, fb = contar(ig_user, page, data)
    print(f"{data}: Instagram {feed} post(s), {stories} story(s); Página {fb} post(s).")
    if not feed:
        print("Falta o post do Instagram: tento publicar agora.")
        try:
            publicar_ig.main()
        except SystemExit as e:
            print(f"Não saiu: {e}")
    if page and not fb:
        print("Falta o post da Página: tento publicar agora.")
        try:
            publicar_fb.main()
        except SystemExit as e:
            print(f"Não saiu: {e}")
    feed, stories, fb = contar(ig_user, page, data)
    faltas = []
    if not feed:
        faltas.append("post do Instagram")
    stories_ativos = json.loads((RAIZ / "scripts/ig/config.json").read_text()).get("stories_ativos", True)
    if stories_ativos and stories < 5:
        faltas.append(f"stories ({stories} de 5)")
    if page and not fb:
        faltas.append("post da Página")
    if faltas:
        raise SystemExit(f"FALTOU em {data}: " + ", ".join(faltas))
    print("Dia completo.")


if __name__ == "__main__":
    main()
