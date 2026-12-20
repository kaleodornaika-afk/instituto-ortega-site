# LinkedIn do Instituto Ortega

Enquanto não há CNPJ (a API da Página exige empresa registrada), os posts são agendados no
agendador nativo da Página pelo Chrome do Kaleo (Claude in Chrome), uma vez por semana.

Fluxo de um post:
1. Abrir `https://www.linkedin.com/company/145616674/admin/page-posts/published/?share=true`.
2. Clicar no "+" da barra do compositor; rodar `anexar-carrossel.js` (javascript_tool) com PASTA e TITULO.
   Ele monta o PDF com as lâminas de `institutoortega.com/ig/<PASTA>/` e anexa como documento.
3. Preencher "Título do documento", clicar "Concluído", colar o texto.
4. Relógio (Agendar publicação): escolher o dia no calendário e 08:00 na lista (digitar a hora falha), "Avançar", "Agendar".
5. Registrar em `fila.json` (tirar da fila, pôr em agendados).

Depois do CNPJ: pedir a Community Management API e publicar pelo GitHub Actions, como no Instagram.
