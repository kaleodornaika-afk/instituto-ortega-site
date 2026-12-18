# instituto-ortega-site

Site institucional do Instituto Ortega (capacitação de servidores municipais).

- `public/` é o site publicado: `index.html`, `logo.svg`, `no.svg` (o nó), `favicon.png` e `apple-touch-icon.png`.
- A publicação é automática: o Worker `instituto-ortega` do Cloudflare (Workers Builds, configurado em `wrangler.jsonc`) publica o conteúdo de `public/` a cada alteração no ramo `main`. Não há etapa de build de site; o Cloudflare só roda `npx wrangler deploy`.
- Para alterar um texto, edite `public/index.html`. As seções (Início, Missão, Valores, Curso, Contratação, Contato) estão todas nesse arquivo.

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
- CNPJ "em registro" e sede: atualizar quando a empresa for registrada.

Este repositório é separado do site do escritório de advocacia e não deve compartilhar arquivos, conta ou projeto do Cloudflare com ele.
