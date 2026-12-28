# instituto-ortega-site

Site institucional do Instituto Ortega (capacitação de servidores municipais).

- `public/` é o site publicado: `index.html`, `logo.svg`, `no.svg` (o nó), `favicon.png` e `apple-touch-icon.png`.
- A publicação é automática: o Worker `instituto-ortega` do Cloudflare (Workers Builds, configurado em `wrangler.jsonc`) publica o conteúdo de `public/` a cada alteração no ramo `main`. Não há etapa de build de site; o Cloudflare só roda `npx wrangler deploy`.
- Para alterar um texto, edite `public/index.html`. As seções (Início, Missão, Valores, Cursos 2027 [um cartão por curso com a ementa; fonte: /mnt/project-files/portfolio/ementas-2027.md], Pré-inscrição, Contratação, Contato) estão todas nesse arquivo. O curso de cassação tem página própria (`#cassacao`), com o programa por etapa; preço não é publicado.

## Pré-inscrição
- O formulário da página Pré-inscrição envia para `/api/pre-inscricao`, tratado por `src/index.js`.
- Cada pré-inscrição chega por e-mail ao Gmail do Kaleo, enviada de `inscricoes@site.institutoortega.com` pelo Email Sending do Cloudflare (subdomínio `site`, separado do e-mail da raiz) (binding `send_email` em `wrangler.jsonc`). Responder ao e-mail responde ao interessado (Reply-To).
- O destino precisa ser um endereço verificado na conta Cloudflare. Para mudar, altere `DESTINO` em `src/index.js` e `destination_address` em `wrangler.jsonc`.

## Página da turma de março (/marco)
- `public/marco.html` é uma página avulsa, em `https://institutoortega.com/marco`, para o link da bio do Instagram: datas, programa, botão de WhatsApp e formulário curto. Preço e nomes de instrutores não são publicados.
- O formulário envia para `/api/interesse` (mesmo `src/index.js` e mesmo destino da pré-inscrição). E-mail é opcional; "Origem" vem do `utm_source` do link.

## Identidade visual
- Carmim `#B5122B` sobre fundo branco; texto em tinta `#231F1C` (não usar preto puro com vermelho).
- Fonte Archivo (Google Fonts).
- Marca só "Instituto Ortega"; a homenagem a Ortega y Gasset fica no texto institucional.

## Prévia antes de publicar
Alterações enviadas ao ramo `previa` geram uma versão de prévia no Cloudflare (se as prévias de ramos estiverem ativas no Worker), sem mudar o site principal. Depois de aprovadas, vão para o `main`.

## Domínio e e-mail
- Domínio `institutoortega.com` (e `www`), registrado no Cloudflare Registrar e ligado ao Worker como domínio personalizado.
- `contato@institutoortega.com` é repassado pelo Email Routing do Cloudflare para o Gmail do Kaleo.

## Provisórios
- Sede e telefone (celular do Kaleo, provisório): atualizar quando a empresa for registrada. Local do evento "a definir" e preço não publicado (aguardam confirmação).

Este repositório é separado do site do escritório de advocacia e não deve compartilhar arquivos, conta ou projeto do Cloudflare com ele.

## Instagram (publicação automática)

Stories: imagens 1080x1920 em `public/ig/AAAA-MM-DD/stories/01.jpg...` são publicadas como stories no mesmo dia, depois do post (o dia pode ter só stories). No gerador, use `"stories": [lâminas]` no post da pauta. A Meta bloqueia contas novas que publicam muito no mesmo dia: no máximo 1 post e poucos stories por dia.
- Cada post fica em `public/ig/AAAA-MM-DD/`: `01.jpg`, `02.jpg`... (só JPEG, até 10; 1080×1350) e `legenda.txt`. Uma imagem vira post simples; duas ou mais, carrossel.
- Reel: no lugar das imagens, a pasta do dia tem `reel.mp4` (H.264/AAC, 1080×1920, até 25 MB por limite do Cloudflare), `capa.jpg` (opcional) e `legenda.txt`. Só um por dia: imagens ou Reel. Para repetir um Reel, a pasta do dia tem `reel.txt` (nome da pasta com o vídeo original, ex.: `2027-01-02`) e uma `legenda.txt` própria, com a primeira linha diferente das anteriores.
- As imagens vão ao ar com o site, em `https://institutoortega.com/ig/AAAA-MM-DD/`, e a API da Meta as busca por essa URL. Por isso o post precisa estar no `main` antes do dia.
- `.github/workflows/instagram.yml` roda de segunda a sexta às 8h (Brasília) e chama `scripts/publicar_ig.py`. Sem pasta para o dia, não faz nada. Se já houver publicação no dia, não publica de novo.
- Configuração no GitHub (Settings → Secrets and variables → Actions): segredo `IG_TOKEN` (token do usuário do sistema da Meta, com `instagram_basic` e `instagram_content_publish`). O id da conta (@ortegainstituto) e a chave que liga a publicação agendada (`"ativo": true`) ficam em `scripts/ig/config.json`.
- Teste manual: Actions → Instagram → Run workflow, com "Só conferir" marcado (confere arquivos e URLs sem publicar).
- Produção: a pauta da semana fica em `scripts/ig/pautas/AAAA-MM-DD.json` (data da segunda-feira) e `node scripts/ig/gerar.js scripts/ig/pautas/AAAA-MM-DD.json` gera as imagens e legendas em `public/ig/`. A marca (Archivo, símbolo e logos) está em `scripts/ig/assets/`.
