/* componente: dica-web v3 (fonte: Project-GAIA/componentes/dica.js; atualizar com scripts/componentes.py) */
/* Balão das dicas (hover) nas páginas do ecossistema, no lugar do `title` do navegador.

   Basta carregar o arquivo: ele traz o próprio CSS e vale para todo elemento com
   `data-dica` ou `title`, inclusive os criados depois. Par em Qt: dica.py.

   Toda dica tem título em dourado. As marcas, as mesmas de dica.py:
     # Título                 primeira linha; sem a marca, vira título a dica curta de uma
                              linha só e a primeira linha curta de uma dica com várias
     - Escolha: explicação    uma por linha; fica em dourado a escolhida no <select> ao lado
                              ou, em interruptor, Ligado ou Desligado

   Cópia idêntica em cada projeto. Catálogo: Project-GAIA/docs/COMPONENTES.md. */
(function () {
  const ESPERA = 300;
  const estilo = document.createElement('style');
  estilo.textContent = `
    .eco-dica { position: fixed; z-index: 2147483000; width: max-content; max-width: min(360px, calc(100vw - 16px));
      box-sizing: border-box; padding: 12px 16px; border: 1px solid #44444b; border-radius: 10px; background: #28282c;
      color: #f1efe9; font: 400 14px/1.45 'Segoe UI', system-ui, sans-serif; text-align: left; letter-spacing: normal;
      text-transform: none; white-space: pre-line; text-wrap: balance; overflow-wrap: anywhere; pointer-events: none;
      box-shadow: 0 8px 24px rgba(0, 0, 0, .5); animation: eco-dica .12s ease-out; }
    .eco-dica[hidden] { display: none; }
    .eco-dica::before { content: ""; position: absolute; left: var(--seta); top: -7px; width: 12px; height: 12px;
      background: inherit; border: solid #44444b; border-width: 1px 0 0 1px; transform: rotate(45deg); }
    .eco-dica.acima::before { top: auto; bottom: -7px; transform: rotate(225deg); }
    .eco-dica * + * { margin-top: 4px; }
    .eco-dica b { display: block; color: #d4af6a; font-weight: 600; }
    .eco-dica dl { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 4px 12px; margin: 0; white-space: normal; }
    .eco-dica dl > *, .eco-dica * + dl > * { margin: 0; }
    .eco-dica * + dl { margin-top: 8px; }
    .eco-dica dt { font-weight: 600; } .eco-dica dt.atual { color: #d4af6a; }
    .eco-dica dd { margin: 0; color: #c9c7c2; }
    @keyframes eco-dica { from { opacity: 0; } }
    @media (prefers-reduced-motion: reduce) { .eco-dica { animation: none; } }`;
  document.head.append(estilo);

  let balao, alvo, espera, saida;

  function criar(nome, texto, classe) {
    const e = document.createElement(nome);
    e.textContent = texto;
    if (classe) e.className = classe;
    return e;
  }

  function preencher(texto) {
    const linhas = texto.trim().split('\n');
    const eTitulo = (l) => l.startsWith('# ') || (l.length <= 45 && !/^[-•!] |[.,;:]$/.test(l));
    const titulo = eTitulo(linhas[0]) ? linhas.shift().replace(/^# /, '').trim() : '';
    const escolhas = linhas.map((l) => l.match(/^- ([^:]{1,40}): (.+)$/)).filter(Boolean);
    const corrido = linhas.filter((l) => !/^- [^:]{1,40}: .+$/.test(l)).join('\n').trim();
    balao.replaceChildren();
    if (titulo) balao.append(criar('b', titulo));
    if (corrido) balao.append(criar('div', corrido));
    if (escolhas.length) {
      // o campo fica ao lado do ⓘ ou, com o ⓘ dentro do rótulo, um nível acima
      const CAMPO = 'select, input[type=checkbox]';
      const acima = alvo.parentElement?.parentElement;
      const linha = !alvo.parentElement?.querySelector(CAMPO) && acima?.querySelectorAll(CAMPO).length === 1 ? acima : alvo.parentElement;
      const campos = linha ? [...linha.querySelectorAll('select')] : [];
      const caixa = alvo.matches('input[type=checkbox]') ? alvo : linha?.querySelector('input[type=checkbox]');
      const atuais = campos.length || !caixa ? campos.map((s) => s.selectedOptions[0]?.textContent.trim())
        : [caixa.checked ? 'Ligado' : 'Desligado'];
      const lista = document.createElement('dl');
      escolhas.forEach(([, nome, explicacao]) => lista.append(criar('dt', nome, atuais.includes(nome) ? 'atual' : ''), criar('dd', explicacao)));
      balao.append(lista);
    }
  }

  /* O `title` sai do elemento para o navegador não abrir o balão dele por cima. */
  function textoDe(e) {
    if (e.hasAttribute('title')) {
      e.dataset.dica = e.title;      // vazio também: apaga a dica que estava
      if (e.title && !e.hasAttribute('aria-label') && !e.textContent.trim()) e.setAttribute('aria-label', e.title);
      e.removeAttribute('title');
    }
    return e.dataset.dica || '';
  }

  function abrir(e) {
    clearTimeout(saida);
    if (!e.isConnected || !textoDe(e).trim()) return;
    if (!balao) { balao = criar('div', '', 'eco-dica'); balao.setAttribute('role', 'tooltip'); }
    alvo = e;
    preencher(textoDe(e));
    (e.closest('dialog[open]') || document.body).append(balao);
    balao.hidden = false;
    const r = e.getBoundingClientRect();
    const d = balao.getBoundingClientRect();
    const meio = r.left + Math.min(r.width, 320) / 2;
    const x = Math.max(8, Math.min(meio - 30, innerWidth - d.width - 8));
    const acima = r.bottom + 11 + d.height > innerHeight && r.top > d.height + 11;
    balao.classList.toggle('acima', acima);
    balao.style.left = `${x}px`;
    balao.style.top = `${acima ? r.top - d.height - 11 : r.bottom + 11}px`;
    balao.style.setProperty('--seta', `${Math.max(10, Math.min(meio - x - 7, d.width - 26))}px`);
  }

  function fechar() {
    clearTimeout(espera);
    clearTimeout(saida);
    alvo = null;
    if (balao) balao.hidden = true;
  }

  const comDica = (e) => e.target.closest && e.target.closest('[data-dica], [title]:not(iframe)');
  document.addEventListener('mouseover', (e) => {
    const novo = comDica(e);
    clearTimeout(espera);
    if (!novo) { if (alvo) { clearTimeout(saida); saida = setTimeout(fechar, 150); } return; }
    if (novo === alvo) { clearTimeout(saida); return; }
    textoDe(novo);
    if (alvo) fechar();
    espera = setTimeout(() => abrir(novo), ESPERA);
  });
  document.documentElement.addEventListener('mouseleave', fechar);
  document.addEventListener('focusin', (e) => { const novo = comDica(e); if (novo && e.target.matches(':focus-visible')) abrir(novo); });
  document.addEventListener('focusout', fechar);
  document.addEventListener('pointerdown', fechar, true);
  document.addEventListener('scroll', fechar, true);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') fechar(); }, true);
})();
