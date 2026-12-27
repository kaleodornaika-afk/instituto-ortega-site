#!/usr/bin/env node
// Gera os posts do Instagram a partir de uma pauta semanal (scripts/ig/pautas/AAAA-MM-DD.json).
// Para cada post, grava public/ig/<data>/01.jpg, 02.jpg... (1080x1350, JPEG) e legenda.txt.
// "stories": [lâminas] gera public/ig/<data>/stories/01.jpg... (1080x1920); "cta" põe uma linha final.
// Um dia pode ter só stories (sem "laminas") ou só post.
//
// Uso: node scripts/ig/gerar.js scripts/ig/pautas/2027-01-04.json [pasta-de-saida]
//
// Tipos de lâmina: "capa", "texto" (corpo e/ou itens), "lista" (itens numerados),
// "linha" (linha do tempo: [rótulo, texto]), "citacao", "retrato" e "fim".
// "capa" e "retrato" aceitam "foto": arquivo em scripts/ig/fotos/ (créditos em fotos/CREDITOS.txt);
// "pos" ajusta o enquadramento (object-position, ex.: "50% 30%"); no "retrato", "zoom" aproxima (ex.: 1.6).
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const RAIZ = path.resolve(__dirname, "..", "..");
const ASSETS = path.join(__dirname, "assets");
const W = 1080, H = 1350;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// **negrito** dentro dos textos
const rich = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
const FOTOS = path.join(__dirname, "fotos");
const foto = (nome) => "data:image/jpeg;base64," + fs.readFileSync(path.join(FOTOS, nome)).toString("base64");
const svg = (nome) => "data:image/svg+xml;base64," + fs.readFileSync(path.join(ASSETS, nome)).toString("base64");

const CSS = `
@font-face{font-family:Archivo;src:url(data:font/ttf;base64,${fs.readFileSync(path.join(ASSETS, "Archivo.ttf")).toString("base64")}) format("truetype");font-weight:100 900;font-stretch:62% 125%}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden}
html:has(body.st){height:1920px}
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
/* medo: frase curta em letra enorme, legível na miniatura da grade (série "dores do servidor") */
.medo{background:#B5122B;color:#fff;padding:96px 104px 88px}
.medo.claro{background:#fff;color:#B5122B}
.medo .lab{color:inherit;opacity:.9}
.medo .knot{width:900px;right:-300px;top:-210px;opacity:.14}
.medo.claro .knot{opacity:.07}
.medo .big{margin:auto 0;font-weight:800;font-stretch:100%;letter-spacing:-.03em;line-height:.92;font-size:210px;white-space:nowrap}
.medo .rod{display:flex;justify-content:space-between;align-items:flex-end;gap:40px}
.medo .rod p{font-size:34px;line-height:1.3;max-width:640px}
.medo.claro .rod p{color:#231F1C}
.medo .logo{width:250px;flex:none}
/* capa */
.capa{background:#B5122B;color:#fff}
.capa .lab{color:#fff;margin-bottom:30px}
.capa .logo{width:330px}
.capa .knot{width:900px;right:-300px;top:-210px;opacity:.16}
.capa .base{margin-top:auto;position:relative}
.capa p{font-size:37px;margin-top:34px;max-width:860px;opacity:.95}
.capa .seta{position:absolute;right:88px;top:108px;font-size:26px;font-weight:600;letter-spacing:.12em;text-transform:uppercase}
.capa.unica .seta{display:none}
/* capa com foto: imagem cheia, degradê em tinta embaixo */
.capa.foto{background:#231F1C}
.capa.foto .ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:saturate(.75) contrast(1.02)}
.capa.foto .veu{position:absolute;inset:0;background:linear-gradient(180deg,rgba(35,31,28,.55) 0%,rgba(35,31,28,0) 22%,rgba(35,31,28,0) 38%,rgba(35,31,28,.88) 66%,rgba(35,31,28,.96) 100%)}
.capa.foto .logo,.capa.foto .base,.capa.foto .seta{position:relative;z-index:1}
.capa.foto .seta{position:absolute}
.capa.foto .lab{display:inline-block;background:#B5122B;padding:10px 16px 9px;margin-bottom:30px}
.capa.foto .knot{display:none}
/* retrato: foto em cima, texto embaixo */
.retrato{padding:0}
.retrato .ph{width:100%;height:760px;object-fit:cover;display:block;filter:grayscale(1) contrast(1.05)}
.retrato .tx{padding:56px 88px 0;display:flex;flex-direction:column;flex:1}
.retrato h2{margin:22px 0 26px;font-size:62px}
.retrato p{font-size:36px}
.retrato .cred{position:absolute;top:716px;right:24px;font-size:18px;color:#fff;opacity:.85;text-shadow:0 1px 3px rgba(0,0,0,.6)}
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
.tl{display:grid;grid-template-columns:230px 1fr;border-top:2px solid #E6DED8}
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
/* stories (1080x1920): margens maiores por causa da interface do Instagram */
body.st{height:1920px}
body.st .s{padding:270px 88px 330px}
body.st h1{font-size:96px}
body.st h2{font-size:74px}
body.st .capa .seta{display:none}
body.st .capa .logo{width:380px}
body.st .capa .knot{width:1200px;right:-420px;top:-160px}
body.st .capa.foto .veu{background:linear-gradient(180deg,rgba(35,31,28,.6) 0%,rgba(35,31,28,0) 25%,rgba(35,31,28,0) 42%,rgba(35,31,28,.9) 68%,rgba(35,31,28,.97) 100%)}
body.st .pg{display:none}
body.st .texto p,body.st ul.it li{font-size:44px}
body.st .texto h2{margin-bottom:56px}
body.st ul.it{margin-top:44px}
body.st .cta{position:relative;z-index:1;margin-top:40px;font-size:40px;font-weight:700;color:#B5122B}
body.st .capa .cta{color:#fff}
`;

function lamina(l, i, n) {
  const pg = n > 1 ? `<div class="pg">${i + 1}/${n}</div>` : "";
  const fonte = l.fonte ? `<div class="fonte">${rich(l.fonte)}</div>` : "";
  const itens = (l.itens || []).map((x) => `<li><span>${rich(x)}</span></li>`).join("");
  const corpo = [].concat(l.corpo || []).map((x) => `<p>${rich(x)}</p>`).join("");
  switch (l.tipo) {
    case "capa":
      if (l.foto) {
        return `<div class="s capa foto${n === 1 ? " unica" : ""}"><img class="ph" src="${foto(l.foto)}" style="object-position:${esc(l.pos || "50% 50%")}"><div class="veu"></div>
        <img class="logo" src="${svg("horizontal-branco.svg")}">
        <div class="base"><div class="lab">${rich(l.lab)}</div><h1>${rich(l.titulo)}</h1>${l.sub ? `<p>${rich(l.sub)}</p>` : ""}</div>
        <div class="seta">Arraste →</div></div>`;
      }
      return `<div class="s capa${n === 1 ? " unica" : ""}"><img class="knot" src="${svg("simbolo-branco.svg")}">
        <img class="logo" src="${svg("horizontal-branco.svg")}">
        <div class="base"><div class="lab">${rich(l.lab)}</div><h1>${rich(l.titulo)}</h1>${l.sub ? `<p>${rich(l.sub)}</p>` : ""}</div>
        <div class="seta">Arraste →</div></div>`;
    case "medo": {
      const claro = l.fundo === "claro";
      return `<div class="s medo${claro ? " claro" : ""}"><img class="knot" src="${svg(claro ? "simbolo-carmim.svg" : "simbolo-branco.svg")}">
        <div class="lab">${rich(l.lab)}</div><div class="big fit">${rich(l.titulo).replace(/\n/g, "<br>")}</div>
        <div class="rod">${l.sub ? `<p>${rich(l.sub)}</p>` : "<span></span>"}<img class="logo" src="${svg(claro ? "horizontal-positivo.svg" : "horizontal-branco.svg")}"></div></div>`;
    }
    case "citacao":
      return `<div class="s citacao"><img class="knot" src="${svg("simbolo-carmim.svg")}">${pg}
        <div class="lab">${rich(l.lab)}</div><q>${rich(l.texto)}</q><div class="aut">${rich(l.autor)}</div>
        ${l.apoio ? `<p class="ap" style="margin-top:56px">${rich(l.apoio)}</p>` : ""}</div>`;
    case "icone": {
      // capa de destaque: carmim com ícone branco no centro (o Instagram recorta um círculo central)
      const I = {
        no: `<img src="${svg("simbolo-branco.svg")}" style="width:100%">`,
        calendario: `<svg viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round"><rect x="14" y="20" width="72" height="66" rx="6"/><path d="M14 40h72M32 10v18M68 10v18"/><path d="M30 56h10M45 56h10M60 56h10M30 70h10M45 70h10" stroke-linecap="round"/></svg>`,
        documento: `<svg viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"><path d="M24 8h36l18 18v66H24z"/><path d="M60 8v18h18"/><path d="M36 58l10 10 20-22"/></svg>`,
        inscricao: `<svg viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"><path d="M18 82l6-22 46-46 16 16-46 46z"/><path d="M60 24l16 16"/><path d="M18 82l22-6"/></svg>`,
      };
      return `<div class="s" style="background:#B5122B;align-items:center;justify-content:center"><div style="width:${l.tamanho || 380}px">${I[l.icone] || I.no}</div></div>`;
    }
    case "retrato":
      return `<div class="s retrato"><div style="height:760px;overflow:hidden"><img class="ph" src="${foto(l.foto)}" style="object-position:${esc(l.pos || "50% 30%")}${l.zoom ? `;transform:scale(${Number(l.zoom)});transform-origin:${esc(l.pos || "50% 30%")}` : ""}"></div>
        ${l.credito ? `<div class="cred">${rich(l.credito)}</div>` : ""}${pg ? pg.replace('class="pg"', 'class="pg" style="color:#fff;top:40px"') : ""}
        <div class="tx"><div class="lab">${rich(l.lab)}</div><h2>${rich(l.titulo)}</h2>${corpo}${fonte}</div></div>`;
    case "fim":
      return `<div class="s fim"><img src="${svg("vertical-positivo.svg")}">
        <p>${rich(l.texto || "Gestão pública, todos os dias, às 8h.")}</p>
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
    const laminas = post.laminas || [];
    if (laminas.length) for (const f of fs.readdirSync(dir)) if (/^\d\d\.jpg$/.test(f)) fs.unlinkSync(path.join(dir, f));
    const n = laminas.length;
    for (let i = 0; i < n; i++) {
      await page.setContent(`<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><style>${CSS}</style></head><body>${lamina(laminas[i], i, n)}</body></html>`);
      await page.evaluate(() => document.fonts.ready);
      // ".fit": reduz a fonte até o texto caber na largura e na altura disponíveis
      await page.evaluate(() => {
        for (const e of document.querySelectorAll(".fit")) {
          let t = parseFloat(getComputedStyle(e).fontSize);
          const s = e.closest(".s");
          const cabe = () => e.scrollWidth <= e.clientWidth + 1 && s.scrollHeight <= s.clientHeight + 1;
          while (!cabe() && t > 60) { t -= 4; e.style.fontSize = t + "px"; }
        }
      });
      const estouro = await page.evaluate(() => {
        const s = document.querySelector(".s");
        const limite = s.clientHeight - parseFloat(getComputedStyle(s).paddingBottom);
        const filhos = [...s.children].filter((e) => getComputedStyle(e).position !== "absolute");
        return filhos.some((e) => e.getBoundingClientRect().bottom > limite + 1);
      });
      if (estouro) console.warn(`AVISO ${post.data} lâmina ${i + 1}: texto passa da altura`);
      await page.screenshot({ path: path.join(dir, `${String(i + 1).padStart(2, "0")}.jpg`), type: "jpeg", quality: 90 });
    }
    if (n) fs.writeFileSync(path.join(dir, "legenda.txt"), post.legenda.trim() + "\n");
    const stories = post.stories || [];
    if (stories.length) {
      const sdir = path.join(dir, "stories");
      fs.mkdirSync(sdir, { recursive: true });
      for (const f of fs.readdirSync(sdir)) if (/^\d\d\.jpg$/.test(f)) fs.unlinkSync(path.join(sdir, f));
      await page.setViewportSize({ width: W, height: 1920 });
      for (let i = 0; i < stories.length; i++) {
        const l = stories[i];
        const html = lamina(l, i, 1).replace(/<\/div>\s*$/, l.cta ? `<div class="cta">${rich(l.cta)}</div></div>` : "</div>");
        await page.setContent(`<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><style>${CSS}</style></head><body class="st">${html}</body></html>`);
        await page.evaluate(() => document.fonts.ready);
        await page.screenshot({ path: path.join(sdir, `${String(i + 1).padStart(2, "0")}.jpg`), type: "jpeg", quality: 90 });
      }
      await page.setViewportSize({ width: W, height: H });
    }
    console.log(`${post.data}: ${n} lâmina(s), ${stories.length} story(s)`);
  }
  await browser.close();
}

main().catch((e) => { console.error(e); process.exit(1); });
