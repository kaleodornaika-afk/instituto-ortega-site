// Cole no javascript_tool (Claude in Chrome) com o compositor da Página aberto
// (https://www.linkedin.com/company/145616674/admin/page-posts/published/?share=true).
// Antes, clique no botão "+" (Mais) da barra do compositor: o botão de documento fica escondido.
// Troque PASTA e TITULO. Monta um PDF com as lâminas do Instagram (public/ig/<PASTA>/NN.jpg,
// servidas com CORS em institutoortega.com/ig/) e anexa como documento (carrossel).
// O CSP do LinkedIn bloqueia fetch; <img crossOrigin> + canvas funciona.
const PASTA = '2026-12-19-12', TITULO = 'Por que Ortega?';
const jpg = async u => { const i = await new Promise((ok, no) => { const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => ok(im); im.onerror = () => no('falhou ' + u); im.src = u + '?v=' + Date.now(); });
  const c = document.createElement('canvas'); c.width = i.naturalWidth; c.height = i.naturalHeight; c.getContext('2d').drawImage(i, 0, 0);
  const b = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.92)); return { w: c.width, h: c.height, data: new Uint8Array(await b.arrayBuffer()) }; };
const pdf = (imgs, title) => { const enc = new TextEncoder(), parts = [], offs = []; let len = 0;
  const push = x => { const u = typeof x === 'string' ? enc.encode(x) : x; parts.push(u); len += u.length; };
  const obj = (id, body) => { offs[id] = len; push(id + ' 0 obj\n'); [].concat(body).forEach(push); push('\nendobj\n'); };
  const n = imgs.length; push('%PDF-1.4\n');
  obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
  obj(2, '<< /Type /Pages /Kids [' + imgs.map((_, k) => (4 + k * 3) + ' 0 R').join(' ') + '] /Count ' + n + ' >>');
  obj(3, '<< /Title <FEFF' + [...title].map(ch => ch.charCodeAt(0).toString(16).padStart(4, '0')).join('') + '> >>');
  imgs.forEach((im, k) => { const p = 4 + k * 3, W = im.w * 0.75, H = im.h * 0.75, s = 'q ' + W + ' 0 0 ' + H + ' 0 0 cm /Im0 Do Q';
    obj(p, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + W + ' ' + H + '] /Resources << /XObject << /Im0 ' + (p + 2) + ' 0 R >> >> /Contents ' + (p + 1) + ' 0 R >>');
    obj(p + 1, '<< /Length ' + s.length + ' >>\nstream\n' + s + '\nendstream');
    obj(p + 2, ['<< /Type /XObject /Subtype /Image /Width ' + im.w + ' /Height ' + im.h + ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + im.data.length + ' >>\nstream\n', im.data, '\nendstream']); });
  const total = 4 + n * 3, xref = len; let x = 'xref\n0 ' + total + '\n0000000000 65535 f \n';
  for (let id = 1; id < total; id++) x += String(offs[id]).padStart(10, '0') + ' 00000 n \n';
  push(x); push('trailer\n<< /Size ' + total + ' /Root 1 0 R /Info 3 0 R >>\nstartxref\n' + xref + '\n%%EOF\n');
  return new Blob(parts, { type: 'application/pdf' }); };
const imgs = []; for (let k = 1; k <= 10; k++) { try { imgs.push(await jpg('https://institutoortega.com/ig/' + PASTA + '/' + String(k).padStart(2, '0') + '.jpg')); } catch (e) { break; } }
if (!imgs.length) throw 'sem lâminas em ' + PASTA;
for (let t = 0; t < 20 && !document.querySelector('button[aria-label="Adicione um documento"]'); t++) await new Promise(r => setTimeout(r, 500));
document.querySelector('button[aria-label="Adicione um documento"]').click();
for (let t = 0; t < 20 && !document.querySelector('input[type=file][accept*=pdf]'); t++) await new Promise(r => setTimeout(r, 300));
const inp = document.querySelector('input[type=file][accept*=pdf]'), dt = new DataTransfer();
dt.items.add(new File([pdf(imgs, TITULO)], PASTA + '.pdf', { type: 'application/pdf' })); inp.files = dt.files; inp.dispatchEvent(new Event('change', { bubbles: true }));
'anexado: ' + imgs.length + ' lâminas';
