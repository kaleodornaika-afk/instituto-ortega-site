# instituto-ortega-site

Site institucional do Instituto Ortega (capacitação de servidores municipais).

- `public/` é o site publicado: `index.html`, `logo.svg`, `no.svg` (o nó), `favicon.png` e `apple-touch-icon.png`.
- A publicação é automática: o Cloudflare Pages publica o conteúdo de `public/` a cada alteração no ramo `main`. Não há etapa de build.
- Para alterar um texto, edite `public/index.html`. As seções (Início, Missão, Valores, Curso, Contratação, Contato) estão todas nesse arquivo.

## Identidade visual
- Carmim `#B5122B` sobre fundo branco; texto em tinta `#231F1C` (não usar preto puro com vermelho).
- Fonte Archivo (Google Fonts).
- Marca só "Instituto Ortega"; a homenagem a Ortega y Gasset fica no texto institucional.

## Prévia antes de publicar
Alterações enviadas ao ramo `previa` ficam visíveis em um endereço de prévia do Cloudflare Pages, sem mudar o site principal. Depois de aprovadas, vão para o `main`.

## Provisórios
- E-mail `contato@institutoortega.com.br`: o domínio .com.br ainda está em liberação.
- CNPJ "em registro" e sede: atualizar quando a empresa for registrada.

Este repositório é separado do site do escritório de advocacia e não deve compartilhar arquivos, conta ou projeto do Cloudflare com ele.
