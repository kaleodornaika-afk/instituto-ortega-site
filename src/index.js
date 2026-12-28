// Worker do site do Instituto Ortega.
// Serve os arquivos de public/ e recebe a pré-inscrição do curso (POST /api/pre-inscricao),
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/pre-inscricao") {
      if (request.method !== "POST") return new Response("Método não permitido", { status: 405 });
      return preInscricao(request, env);
    }
    return env.ASSETS.fetch(request);
  },
};

async function preInscricao(request, env) {
  const tipo = request.headers.get("content-type") || "";
  const viaJs = tipo.includes("application/json");
  let dados = {};
  try {
    if (viaJs) dados = await request.json();
    else dados = Object.fromEntries(await request.formData());
  } catch {
    return resposta(viaJs, false, "Não foi possível ler o formulário.");
  }

  // armadilha para robôs: campo oculto que pessoas não preenchem
  if (dados.site) return resposta(viaJs, true);

  const limpo = {};
  for (const [k, , obrig] of CAMPOS) {
    const v = String(dados[k] ?? "").replace(/\r/g, "").trim().slice(0, k === "mensagem" ? 2000 : 200);
    if (obrig && !v) return resposta(viaJs, false, "Preencha todos os campos obrigatórios.");
    limpo[k] = v;
  }
  if (!/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(limpo.email))
    return resposta(viaJs, false, "Confira o e-mail informado.");
  if (dados.lgpd !== "on" && dados.lgpd !== true)
    return resposta(viaJs, false, "É preciso concordar com o uso dos dados para o contato.");

  const quando = new Date().toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" });
  const corpo =
    "Nova pré-inscrição pelo site institutoortega.com\n\n" +
    CAMPOS.map(([k, rotulo]) => `${rotulo}: ${limpo[k] || "-"}`).join("\n") +
    `\n\nRecebida em ${quando} (horário de Brasília).\nResponda a este e-mail para falar direto com o interessado.\n`;
  const assunto = `Pré-inscrição: ${limpo.orgao} (${limpo.municipio}/${limpo.uf}), ${limpo.nome}`;

  const mime = [
    `From: "Site Instituto Ortega" <${REMETENTE}>`,
    `To: <${DESTINO}>`,
    `Reply-To: <${limpo.email}>`,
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
    console.error("falha no envio da pré-inscrição", e);
    return resposta(viaJs, false, "Não foi possível enviar agora. Escreva para contato@institutoortega.com.");
  }
  return resposta(viaJs, true);
}

function b64(texto) {
  const bytes = new TextEncoder().encode(texto);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

function resposta(viaJs, ok, erro) {
  if (viaJs) return Response.json(ok ? { ok: true } : { ok: false, erro }, { status: ok ? 200 : 400 });
  // sem JavaScript: volta ao site com o resultado na página de pré-inscrição
  return Response.redirect(`https://institutoortega.com/?r=${ok ? "ok" : "erro"}#inscricao`, 303);
}
