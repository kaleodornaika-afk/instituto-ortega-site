// Worker do site do Instituto Ortega.
// Serve os arquivos de public/ e recebe dois formulários: a pré-inscrição (POST /api/pre-inscricao)
// e o pedido de proposta da página da turma de março, /marco (POST /api/interesse),
// enviando os dados por e-mail pelo Email Sending do Cloudflare (binding PREINSCRICAO).
import { EmailMessage } from "cloudflare:email";

const REMETENTE = "inscricoes@site.institutoortega.com"; // subdomínio do Email Sending; a raiz usa o Google Workspace
const DESTINO = "kaleodornaika@gmail.com"; // precisa ser endereço verificado na conta Cloudflare

const CAMPOS = [
  ["nome", "Nome", true],
  ["cargo", "Cargo", true],
  ["esfera", "Esfera", true],
  ["orgao", "Órgão", true],
  ["municipio", "Cidade", true],
  ["uf", "UF", true],
  ["email", "E-mail", true],
  ["telefone", "Telefone/WhatsApp", true],
  ["turma", "Curso/turma", true],
  ["participantes", "Nº de participantes", false],
  ["mensagem", "Mensagem", false],
];

const CAMPOS_INTERESSE = [
  ["nome", "Nome", true],
  ["cargo", "Cargo", true],
  ["orgao", "Órgão e cidade", true],
  ["telefone", "WhatsApp", true],
  ["email", "E-mail", false],
  ["origem", "Origem", false],
];

const FORMULARIOS = {
  "/api/pre-inscricao": {
    campos: CAMPOS,
    titulo: "Nova pré-inscrição pelo site institutoortega.com",
    assunto: (d) => `Pré-inscrição: ${d.orgao} (${d.municipio}/${d.uf}), ${d.nome}`,
    volta: (r) => `/?r=${r}#inscricao`,
  },
  "/api/interesse": {
    campos: CAMPOS_INTERESSE,
    titulo: "Novo pedido de proposta: turma de 16 a 18/03/2027 (Controle e fazenda)",
    assunto: (d) => `Pedido de proposta (março): ${d.orgao}, ${d.nome}`,
    volta: (r) => `/marco?r=${r}#proposta`,
  },
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (Object.hasOwn(FORMULARIOS, url.pathname)) {
      if (request.method !== "POST") return new Response("Método não permitido", { status: 405 });
      return receber(request, env, FORMULARIOS[url.pathname]);
    }
    return env.ASSETS.fetch(request);
  },
};

async function receber(request, env, form) {
  const tipo = request.headers.get("content-type") || "";
  const viaJs = tipo.includes("application/json");
  const resposta = (ok, erro) => responder(request, viaJs, form, ok, erro);
  let dados = {};
  try {
    if (viaJs) dados = await request.json();
    else dados = Object.fromEntries(await request.formData());
  } catch {
    return resposta(false, "Não foi possível ler o formulário.");
  }

  // armadilha para robôs: campo oculto que pessoas não preenchem
  if (dados.site) return resposta(true);

  const limpo = {};
  for (const [k, , obrig] of form.campos) {
    const v = String(dados[k] ?? "").replace(/\r/g, "").trim().slice(0, k === "mensagem" ? 2000 : 200);
    if (obrig && !v) return resposta(false, "Preencha todos os campos obrigatórios.");
    limpo[k] = v;
  }
  if (limpo.email && !/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(limpo.email))
    return resposta(false, "Confira o e-mail informado.");
  if (dados.lgpd !== "on" && dados.lgpd !== true)
    return resposta(false, "É preciso concordar com o uso dos dados para o contato.");

  const quando = new Date().toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" });
  const corpo =
    `${form.titulo}\n\n` +
    form.campos.map(([k, rotulo]) => `${rotulo}: ${limpo[k] || "-"}`).join("\n") +
    `\n\nRecebida em ${quando} (horário de Brasília).\n` +
    (limpo.email ? "Responda a este e-mail para falar direto com o interessado.\n" : "Sem e-mail informado: responda pelo WhatsApp acima.\n");
  const assunto = form.assunto(limpo).replace(/\s+/g, " ");

  const mime = [
    `From: "Site Instituto Ortega" <${REMETENTE}>`,
    `To: <${DESTINO}>`,
    ...(limpo.email ? [`Reply-To: <${limpo.email}>`] : []),
    `Subject: =?UTF-8?B?${b64(assunto)}?=`,
    `Date: ${new Date().toUTCString().replace("GMT", "+0000")}`,
    `Message-ID: <${crypto.randomUUID()}@site.institutoortega.com>`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=UTF-8",
    "Content-Transfer-Encoding: base64",
    "",
    b64(corpo).replace(/.{1,76}/g, "$&\r\n"),
  ].join("\r\n");

  try {
    await env.PREINSCRICAO.send(new EmailMessage(REMETENTE, DESTINO, mime));
  } catch (e) {
    console.error("falha no envio do formulário", e);
    return resposta(false, "Não foi possível enviar agora. Escreva para contato@institutoortega.com.");
  }
  return resposta(true);
}

function b64(texto) {
  const bytes = new TextEncoder().encode(texto);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

function responder(request, viaJs, form, ok, erro) {
  if (viaJs) return Response.json(ok ? { ok: true } : { ok: false, erro }, { status: ok ? 200 : 400 });
  // sem JavaScript: volta à página do formulário com o resultado
  return Response.redirect(new URL(form.volta(ok ? "ok" : "erro"), request.url).href, 303);
}
