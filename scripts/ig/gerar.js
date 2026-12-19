#!/usr/bin/env node
// Gera os posts do Instagram a partir de uma pauta semanal (scripts/ig/pautas/AAAA-MM-DD.json).
// Para cada post, grava public/ig/<data>/01.jpg, 02.jpg... (1080x1350, JPEG) e legenda.txt.
//
// Uso: node scripts/ig/gerar.js scripts/ig/pautas/2027-01-04.json [pasta-de-saida]
//
// Tipos de lâmina: "capa", "texto" (corpo e/ou itens), "lista" (itens numerados),
// "linha" (linha do tempo: [rótulo, texto]), "citacao" e "fim".
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const RAIZ = path.resolve(__dirname, "..", "..");
const ASSETS = path.join(__dirname, "assets");
const W = 1080, H = 1350;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// **negrito** dentro dos textos
const rich = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
const svg = (nome) => "data:image/svg+xml;base64," + fs.readFileSync(path.join(ASSETS, nome)).toString("base64");

const CSS = `
@font-face{font-family:Archivo;src:url(data:font/ttf;base64,${fs.readFileSync(path.join(ASSETS, "Archivo.ttf")).toString("base64")}) format("truetype");font-weight:100 900;font-stretch:62% 125%}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden}
body{font-family:Archivo,sans-serif;color:#231F1C;background:#fff;position:relative}
.s{position:absolute;inset:0;overflow:hidden;padding:92px 88px 80px;display:flex;flex-direction:column}
.lab{font-size:25px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:#B5122B}
h1,h2{font-weight:700;font-stretch:112%;letter-spacing:-.015em}
h1{font-size:86px;line-height:1.03}
h2{font-size:68px;line-height:1.06}
p{font-size:38px;line-height:1.4}
b{font-weight:700}
.pg{position:absolute;top:100px;right:92px;font-size:24px;font-weight:600;letter-spacing:.08em;color:#8A827B}
.fonte{margin-top:auto;padding-top:26px;border-top:3px solid #B5122B;font-size:26px;line-height:1.4;color:#6E6862}
.knot{position:absolute;pointer-events:none}
/* capa */
.capa{background:#B5122B;color:#fff}
.capa .lab{color:#fff;margin-bottom:30px}
.capa .logo{width:330px}
.capa .knot{width:900px;right:-300px;top:-210px;opacity:.16}
.capa .base{margin-top:auto;position:relative}
.capa p{font-size:37px;margin-top:34px;max-width:860px;opacity:.95}
.capa .seta{position:absolute;right:88px;top:108px;font-size:26px;font-weight:600;letter-spacing:.12em;text-transform:uppercase}
.capa.unica .seta{display:none}
/* texto */
.texto .knot{width:620px;right:-210px;bottom:-200px;opacity:.07}
.texto h2{margin:28px 0 48px;max-width:900px}
.texto p+p{margin-top:24px}
ul.it{list-style:none;margin-top:6px}
ul.it li{position:relative;padding:0 0 0 44px;font-size:38px;line-height:1.34;margin-bottom:30px}
ul.it li::before{content:"";position:absolute;left:0;top:.48em;width:18px;height:18px;background:#B5122B}
ol.nu{list-style:none;counter-reset:n}
ol.nu li{counter-increment:n;display:grid;grid-template-columns:84px 1fr;font-size:38px;line-height:1.34;margin-bottom:34px}
ol.nu li::before{content:counter(n);font-size:60px;font-weight:700;font-stretch:112%;color:#B5122B;line-height:1}
.tl{display:grid;grid-template-columns:190px 1fr;border-top:2px solid #E6DED8}
.tl div{padding:30px 0;border-bottom:2px solid #E6DED8;font-size:38px;line-height:1.3}
.tl .a{font-weight:700;font-stretch:112%;color:#B5122B;font-size:46px}
/* citação */
.citacao{background:#F6F1EE}
.citacao .knot{width:700px;left:-240px;top:-240px;opacity:.09}
.citacao q{display:block;margin-top:auto;font-size:76px;line-height:1.08;font-weight:700;font-stretch:112%;letter-spacing:-.015em;quotes:"“" "”"}
.citacao .aut{margin-top:40px;font-size:30px;color:#6E6862}
.citacao .ap{margin:auto 0 0;font-size:34px;max-width:880px}
/* fim */
.fim{align-items:center;justify-content:center;text-align:center}
.fim img{width:560px;margin-bottom:70px}
.fim p{font-size:38px;max-width:800px}
.fim .url{margin-top:44px;font-size:36px;font-weight:700;color:#B5122B;letter-spacing:.02em}
.fim .knot{display:none}
`;

function lamina(l, i, n) {
  const pg = n > 1 ? `<div class="pg">${i + 1}/${n}</div>` : "";
  const fonte = l.fonte ? `<div class="fonte">${rich(l.fonte)}</div>` : "";
  const itens = (l.itens || []).map((x) => `<li><span>${rich(x)}</span></li>`).join("");
  const corpo = [].concat(l.corpo || []).map((x) => `<p>${rich(x)}</p>`).join("");
  switch (l.tipo) {
    case "capa":
      return `<div class="s capa${n === 1 ? " unica" : ""}"><img class="knot" src="${svg("simbolo-branco.svg")}">
        <img class="logo" src="${svg("horizontal-branco.svg")}">
        <div class="base"><div class="lab">${rich(l.lab)}</div><h1>${rich(l.titulo)}</h1>${l.sub ? `<p>${rich(l.sub)}</p>` : ""}</div>
        <div class="seta">Arraste →</div></div>`;
    case "citacao":
      return `<div class="s citacao"><img class="knot" src="${svg("simbolo-carmim.svg")}">${pg}
        <div class="lab">${rich(l.lab)}</div><q>${rich(l.texto)}</q><div class="aut">${rich(l.autor)}</div>
        ${l.apoio ? `<p class="ap" style="margin-top:56px">${rich(l.apoio)}</p>` : ""}</div>`;
    case "fim":
      return `<div class="s fim"><img src="${svg("vertical-positivo.svg")}">
        <p>${rich(l.texto || "Gestão pública municipal, de segunda a sexta, às 8h.")}</p>
        <div class="url">${rich(l.url || "institutoortega.com")}</div></div>`;
    case "lista":
      return `<div class="s texto"><img class="knot" src="${svg("simbolo-carmim.svg")}">${pg}
        <div class="lab">${rich(l.lab)}</div><h2>${rich(l.titulo)}</h2>${corpo}<ol class="nu">${itens}</ol>${fonte}</div>`;
    case "linha": {
      const rows = l.linhas.map(([a, b]) => `<div class="a">${rich(a)}</div><div>${rich(b)}</div>`).join("");
      return `<div class="s texto"><img class="knot" src="${svg("simbolo-carmim.svg")}">${pg}
        <div class="lab">${rich(l.lab)}</div><h2>${rich(l.titulo)}</h2>${corpo}<div class="tl">${rows}</div>${fonte}</div>`;
    }
    default:
      return `<div class="s texto"><img class="knot" src="${svg("simbolo-carmim.svg")}">${pg}
        <div class="lab">${rich(l.lab)}</div><h2>${rich(l.titulo)}</h2>${corpo}${itens ? `<ul class="it">${itens}</ul>` : ""}${fonte}</div>`;
  }
}

async function main() {
  const [arq, saidaArg] = process.argv.slice(2);
  if (!arq) throw new Error("uso: node scripts/ig/gerar.js <pauta.json> [saida]");
  const pauta = JSON.parse(fs.readFileSync(arq, "utf8"));
  const saida = saidaArg || path.join(RAIZ, "public", "ig");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  for (const post of pauta.posts) {
    const dir = path.join(saida, post.data);
    fs.mkdirSync(dir, { recursive: true });
    for (const f of fs.readdirSync(dir)) if (/^\d\d\.jpg$/.test(f)) fs.unlinkSync(path.join(dir, f));
    const n = post.laminas.length;
    for (let i = 0; i < n; i++) {
      await page.setContent(`<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><style>${CSS}</style></head><body>${lamina(post.laminas[i], i, n)}</body></html>`);
      await page.evaluate(() => document.fonts.ready);
      const estouro = await page.evaluate(() => {
        const s = document.querySelector(".s");
        const limite = s.clientHeight - parseFloat(getComputedStyle(s).paddingBottom);
        const filhos = [...s.children].filter((e) => getComputedStyle(e).position !== "absolute");
        return filhos.some((e) => e.getBoundingClientRect().bottom > limite + 1);
      });
      if (estouro) console.warn(`AVISO ${post.data} lâmina ${i + 1}: texto passa da altura`);
      await page.screenshot({ path: path.join(dir, `${String(i + 1).padStart(2, "0")}.jpg`), type: "jpeg", quality: 90 });
    }
    fs.writeFileSync(path.join(dir, "legenda.txt"), post.legenda.trim() + "\n");
    console.log(`${post.data}: ${n} lâmina(s)`);
  }
  await browser.close();
}

main().catch((e) => { console.error(e); process.exit(1); });
