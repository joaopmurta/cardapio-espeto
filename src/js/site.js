/* Cardápio Espetô · v1 estática.
   Tudo roda no celular da pessoa: sem servidor, sem cookies.
   Parâmetros de validação:
     ?agora=2026-12-09T20:15  simula data e hora de São Paulo (fica valendo na aba; ?agora=real volta ao normal)
     ?lembrete=1              força o lembrete de avaliação (?lembrete=volta mostra o texto de quem voltou) */
(() => {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const D = JSON.parse($("#dados").textContent);
  const params = new URLSearchParams(location.search);
  const MIN = 60e3, HORA = 60 * MIN, DIA = 24 * HORA;
  const DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

  const guardar = (chave, valor, onde = localStorage) => { try { onde.setItem(chave, JSON.stringify(valor)); } catch (e) { /* modo privado */ } };
  const ler = (chave, onde = localStorage) => { try { return JSON.parse(onde.getItem(chave)); } catch (e) { return null; } };
  const track = (evento, dados) => { try { window.umami && window.umami.track(evento, dados); } catch (e) { /* sem métricas */ } };
  // mesa do QR (guardada na aba pelo <head>): vira dado da sessão no Umami, para filtrar tudo por mesa
  try { const mesa = sessionStorage.getItem("espeto.mesa"); if (mesa && window.umami) window.umami.identify({ mesa }); } catch (e) { /* sem métricas */ }

  /* ------------------------------------------------------------ tempo em cada tela e em cada produto */
  // Conta só o tempo com a tela à vista: trocar de app ou bloquear o celular fecha a contagem (e manda);
  // ao voltar, começa outra. "tempo-na-tela" é por página; "tempo-no-produto", por ficha aberta.
  const PAGINA = location.pathname;
  const faixa = (s) => s < 10 ? "até 10 s" : s < 30 ? "10 a 30 s" : s < 60 ? "30 s a 1 min" : s < 180 ? "1 a 3 min" : "mais de 3 min";
  const cronometro = (evento, dados) => {
    let inicio = Date.now(), enviado = false;
    return {
      dados,
      enviar() {
        if (enviado) return;
        enviado = true;
        const s = Math.round((Date.now() - inicio) / 1000);
        if (s >= 1) track(evento, { ...dados, segundos: s, faixa: faixa(s) });
      },
    };
  };
  let tela = document.visibilityState === "visible" ? cronometro("tempo-na-tela", { pagina: PAGINA }) : null;
  let produto = null;
  const medirProduto = (id) => { if (produto) produto.enviar(); produto = cronometro("tempo-no-produto", { item: id, pagina: PAGINA }); };
  const pararProduto = () => { if (produto) produto.enviar(); produto = null; };
  const sair = () => { if (tela) tela.enviar(); if (produto) produto.enviar(); };
  const voltar = () => {
    tela = cronometro("tempo-na-tela", { pagina: PAGINA });   // nova contagem a cada volta
    if (produto) produto = cronometro("tempo-no-produto", produto.dados);
  };
  document.addEventListener("visibilitychange", () => (document.visibilityState === "hidden" ? sair() : voltar()));
  addEventListener("pagehide", sair);
  addEventListener("pageshow", (e) => { if (e.persisted) voltar(); });   // voltou pelo botão Voltar (cache do navegador)

  // chegou por um link compartilhado (?de=compartilhar): uma vez por aba e por página
  if (params.get("de") === "compartilhar") {
    try {
      const chave = "espeto.chegou." + PAGINA;
      if (!sessionStorage.getItem(chave)) { sessionStorage.setItem(chave, "1"); track("chegou-por-compartilhamento", { pagina: PAGINA }); }
    } catch (e) { track("chegou-por-compartilhamento", { pagina: PAGINA }); }
  }

  /* ------------------------------------------------------------ hora de São Paulo */
  // Brasil sem horário de verão desde 2019: UTC-3 fixo.
  const SP = -3 * HORA;
  (() => {
    const p = params.get("agora");
    if (p === null) return;
    if (p === "" || p === "real") { try { sessionStorage.removeItem("espeto.agora"); } catch (e) { /* */ } return; }
    const m = p.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{1,2}):(\d{2})$/);
    if (m) {
      const alvo = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]) - SP;
      guardar("espeto.agora", alvo - Date.now(), sessionStorage);
    }
  })();
  const deslocamento = ler("espeto.agora", sessionStorage) || 0;
  const agora = () => Date.now() + deslocamento;
  const hm = (txt) => { const [h, m] = txt.split(":").map(Number); return h * 60 + m; };
  const virada = hm(D.virada);

  // "Noite" do bar: até 05:00 ainda conta como o dia anterior; os minutos passam de 24:00 (01:00 = 25:00).
  function noite(ms = agora()) {
    const local = new Date(ms + SP);
    const minutos = local.getUTCHours() * 60 + local.getUTCMinutes();
    const base = new Date(ms + SP - (minutos < virada ? DIA : 0));
    return {
      dia: base.getUTCDay(),
      id: base.toISOString().slice(0, 10),
      min: minutos + (minutos < virada ? 24 * 60 : 0),
      seg: local.getUTCSeconds(),
    };
  }
  const horarioDo = (dia) => D.horarios.find((h) => h.dias.includes(dia));

  // Data e hora de Brasília em texto ("2026-12-20T18:00") -> instante
  const msDe = (txt) => Date.parse(`${txt}:00Z`) - SP;
  const especial = (p) => p.tipo === "eventual";
  // Prorrogação ("estender até 22h") vale só na noite gravada em "prorrogada"
  const fimDe = (p, n = noite()) => (p.prorrogada && p.prorrogada.noite === n.id ? p.prorrogada.fim : p.fim);

  // Estado: antes (hoje, ainda não começou) | ativa | encerrada | futura (oferta especial de outro dia)
  function estadoPromo(p, n = noite()) {
    if (especial(p)) {
      const t = agora(), ini = msDe(p.inicio_em), fim = msDe(p.fim_em);
      if (t >= fim) return { estado: "encerrada" };
      if (t >= ini) return { estado: "ativa", resta: Math.ceil((fim - t) / MIN) };
      if (noite(ini).id === n.id) return { estado: "antes", abre: hm(p.inicio_em.slice(11)) };
      return { estado: "futura" };
    }
    if (p.dia !== n.dia) return null;
    const h = horarioDo(n.dia);
    const abre = h ? hm(h.abre) : 17 * 60;
    const fim = hm(fimDe(p, n));
    if (n.min < abre) return { estado: "antes", abre };
    if (n.min < fim) return { estado: "ativa", resta: fim - n.min };
    return { estado: "encerrada" };
  }
  const deHoje = (e) => !!e && (e.estado === "antes" || e.estado === "ativa");
  const promoValendo = (id) => {
    const p = D.promos.find((x) => x.id === id);
    return !!p && deHoje(estadoPromo(p));
  };
  const horaTxt = (min) => { const h = Math.floor(min / 60) % 24, m = min % 60; return m ? `${h}h${String(m).padStart(2, "0")}` : `${h}h`; };
  const restaTxt = (min) => {
    if (min < 60) return `${min} min`;
    const h = Math.floor(min / 60), m = min % 60;
    return m ? `${h}h${String(m).padStart(2, "0")}` : `${h}h`;
  };
  const horaFimTxt = (hhmm) => (hm(hhmm) % (24 * 60) === 0 ? "meia-noite" : horaTxt(hm(hhmm)));
  function fimTxt(p, n = noite()) {
    if (!especial(p)) return horaFimTxt(fimDe(p, n));
    if (noite(msDe(p.fim_em) - 1).id === n.id) return horaFimTxt(p.fim_em.slice(11));
    const dia = DIAS[new Date(msDe(p.fim_em) + SP).getUTCDay()]; // oferta de vários dias: "até sexta, 23h"
    return `${dia}, ${horaFimTxt(p.fim_em.slice(11))}`;
  }
  // o card especial já vem com as ofertas juntas ("Chopp 300 ml por R$ 9,90 e Caipirinha de limão em dobro")
  const ofertaTxt = (p) => p.texto || `${p.oferta}${p.destaque.startsWith("R$") ? " por" : ""} ${p.destaque}`;

  // Ordem cíclica (RF-13): a oferta especial antes de tudo (só uma, a próxima a acontecer);
  // depois a de hoje; a de hoje que acabou vai para o fim. Oferta especial que acabou some.
  function ordemPromos(n = noite()) {
    let especialVista = false;
    return D.promos
      .map((p) => {
        const e = estadoPromo(p, n);
        let chave;
        if (especial(p)) chave = e.estado === "encerrada" ? null : -1 + msDe(p.inicio_em) / 1e15;
        else chave = e && e.estado === "encerrada" ? 7 : (p.dia - n.dia + 7) % 7;
        return { p, e, chave };
      })
      .filter((x) => x.chave !== null)
      .sort((a, b) => a.chave - b.chave)
      .filter((x) => {
        if (!especial(x.p)) return true;
        if (especialVista) return false;
        especialVista = true;
        return true;
      });
  }

  // Na noite em que a promoção foi prorrogada, o horário escrito no card, nas regras e nos selos muda junto.
  function aplicarProrrogacao(raiz = document) {
    const n = noite();
    D.promos.forEach((p) => {
      if (especial(p) || fimDe(p, n) === p.fim) return;
      const antes = horaFimTxt(p.fim), depois = horaFimTxt(fimDe(p, n));
      raiz.querySelectorAll(`[data-promo="${p.id}"]`).forEach((el) => {
        const hora = el.querySelector(".promo-hora");
        if (hora) hora.textContent = `até ${depois}`;
        const textos = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        while (textos.nextNode()) {
          const t = textos.currentNode;
          if (t.nodeValue.includes(antes)) t.nodeValue = t.nodeValue.split(antes).join(depois);
        }
      });
    });
  }
  aplicarProrrogacao();

  /* ------------------------------------------------------------ utilidades de tela */
  function toast(texto) {
    $$(".toast").forEach((t) => t.remove());
    const t = document.createElement("div");
    t.className = "toast";
    t.setAttribute("role", "status");
    t.textContent = texto;
    document.body.append(t);
    setTimeout(() => t.remove(), 2600);
  }

  async function copiar(texto) {
    try {
      await navigator.clipboard.writeText(texto);
      return true;
    } catch (e) {
      const ta = document.createElement("textarea");
      ta.value = texto;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;opacity:0";
      document.body.append(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e2) { /* */ }
      ta.remove();
      return ok;
    }
  }

  const abertos = new Set();
  function abrirDialogo(d) {
    if (d.open) return;
    if (d.showModal) d.showModal(); else d.setAttribute("open", "");
    abertos.add(d);
    document.body.classList.add("travado");
  }
  function fecharDialogo(d) {
    if (!d.open) return;
    if (d.close) d.close(); else { d.removeAttribute("open"); d.dispatchEvent(new Event("close")); }
  }
  $$("dialog").forEach((d) => {
    d.addEventListener("close", () => {
      abertos.delete(d);
      if (!abertos.size) document.body.classList.remove("travado");
    });
    // toque fora (no fundo escuro) fecha
    d.addEventListener("click", (e) => { if (e.target === d) fecharDialogo(d); });
  });
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-fechar]");
    if (b) fecharDialogo(b.closest("dialog"));
  });

  /* ------------------------------------------------------------ topo: menu e compartilhar */
  const menu = $("#menu"), botaoMenu = $("#abrir-menu");
  botaoMenu.addEventListener("click", () => { abrirDialogo(menu); botaoMenu.setAttribute("aria-expanded", "true"); });
  menu.addEventListener("close", () => botaoMenu.setAttribute("aria-expanded", "false"));

  $("#compartilhar").addEventListener("click", async () => {
    if (menu.open) menu.close();
    // compartilha a tela que a pessoa está vendo (sem a mesa); ?de=compartilhar mostra quem chegou por ali
    const url = location.origin + location.pathname + "?de=compartilhar";
    const dados = { title: "Espetô · Espetinhos & Cervejas", text: "Olha o cardápio do Espetô:", url };
    if (navigator.share) {
      try { await navigator.share(dados); track("compartilhar", { pagina: PAGINA, resultado: "enviado" }); }
      catch (e) { track("compartilhar", { pagina: PAGINA, resultado: "cancelado" }); }
      return;
    }
    const ok = await copiar(url);
    track("compartilhar", { pagina: PAGINA, resultado: ok ? "link copiado" : "não copiou" });
    toast(ok ? "Link do cardápio copiado" : url);
  });

  document.addEventListener("click", async (e) => {
    const c = e.target.closest("[data-copiar]");
    if (c) toast((await copiar(c.dataset.copiar)) ? "Senha copiada ✓" : "Não deu para copiar. A senha está na tela.");
    const p = e.target.closest("[data-pendente]");
    if (p) { e.preventDefault(); toast(p.dataset.pendente); }
  });

  /* ------------------------------------------------------------ letreiro */
  function textoPromoLetreiro() {
    const n = noite();
    const lista = ordemPromos(n);
    // oferta especial de outro dia não tira do letreiro a promoção que vale hoje
    const primeira = lista.find((x) => deHoje(x.e)) || lista[0];
    if (!primeira) return null;
    const { p, e } = primeira;
    if (deHoje(e)) return `★ Hoje: ${ofertaTxt(p)}, até ${fimTxt(p, n)}`;
    if (especial(p)) {
      const dia = DIAS[new Date(msDe(p.inicio_em) + SP).getUTCDay()];
      return `★ ${dia[0].toUpperCase() + dia.slice(1)}, ${p.inicio_em.slice(8, 10)}/${p.inicio_em.slice(5, 7)}: ${ofertaTxt(p)}`;
    }
    const amanha = (n.dia + 1) % 7 === p.dia && n.min < 24 * 60; // depois da meia-noite, "amanhã" confunde
    const dia = amanha ? "Amanhã" : DIAS[p.dia][0].toUpperCase() + DIAS[p.dia].slice(1);
    return `★ ${dia}: ${ofertaTxt(p)}`;
  }

  const letreiro = $(".letreiro");
  if (letreiro) {
    const faixa = $(".letreiro-faixa", letreiro);
    const msgPromo = $("[data-promo-msg]", faixa);
    const txt = textoPromoLetreiro();
    if (txt) {
      const estrela = document.createElement("span");
      estrela.setAttribute("aria-hidden", "true");
      estrela.textContent = "★ ";
      msgPromo.replaceChildren(estrela, txt.replace(/^★ /, ""));
    }
    // segurar o dedo (ou o mouse) no letreiro pausa a passagem
    const pausar = () => letreiro.classList.add("pausado");
    const soltar = () => letreiro.classList.remove("pausado");
    letreiro.addEventListener("pointerdown", pausar);
    ["pointerup", "pointercancel", "pointerleave"].forEach((ev) => letreiro.addEventListener(ev, soltar));
    if (document.body.dataset.pagina === "inicio") msgPromo.href = "#t-promos";

    const reduz = matchMedia("(prefers-reduced-motion: reduce)");
    if (reduz.matches) {
      letreiro.classList.add("estatico");
      const msgs = $$(".letreiro-msg", faixa);
      let i = 0;
      setInterval(() => {
        msgs[i].classList.remove("ativa");
        i = (i + 1) % msgs.length;
        msgs[i].classList.add("ativa");
      }, 5000);
    } else {
      const janela = $(".letreiro-janela", letreiro);
      const originais = $$(".letreiro-msg", faixa);
      const clonar = () => originais.forEach((m) => {
        const c = m.cloneNode(true);
        c.setAttribute("aria-hidden", "true");
        c.tabIndex = -1;
        faixa.append(c);
      });
      // Um "conjunto" precisa cobrir a largura da tela; depois duplica para o loop não ter emenda.
      while (faixa.scrollWidth < janela.clientWidth) clonar();
      const conjunto = faixa.scrollWidth;
      [...faixa.children].forEach((m) => {
        const c = m.cloneNode(true);
        c.setAttribute("aria-hidden", "true");
        c.tabIndex = -1;
        faixa.append(c);
      });
      faixa.style.setProperty("--duracao", `${Math.max(12, conjunto / 55)}s`);

    }
  }

  /* ------------------------------------------------------------ barra de categorias: mostra a atual */
  const chipAtual = $(".cats-chips [aria-current]");
  if (chipAtual) {
    const barra = chipAtual.parentElement;
    barra.scrollLeft = chipAtual.offsetLeft - barra.offsetLeft - (barra.clientWidth - chipAtual.offsetWidth) / 2;
  }

  /* ------------------------------------------------------------ itens em Fotos ou em Lista */
  const raiz = document.documentElement;
  const botoesModo = $$(".modo [data-modo]");
  if (botoesModo.length) {
    const marcar = () => botoesModo.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modo === raiz.dataset.modo)));
    const escolher = (modo) => { try { localStorage.setItem("espeto.modo", modo); } catch (e) { /* */ } };
    const pm = params.get("modo");
    if (pm === "fotos" || pm === "lista") escolher(pm);
    botoesModo.forEach((b) => b.addEventListener("click", () => {
      raiz.dataset.modo = b.dataset.modo;
      escolher(b.dataset.modo);
      marcar();
      track("modo", { modo: b.dataset.modo });
    }));
    marcar();
  }

  /* ------------------------------------------------------------ selos de promoção nos itens */
  function aplicarSelos(raiz = document) {
    $$(".selo-promo[data-promo]", raiz).forEach((s) => { s.hidden = !promoValendo(s.dataset.promo); });
  }
  aplicarSelos();

  /* ------------------------------------------------------------ Início: eventos somem depois da data */
  $$(".destaque[data-ate]").forEach((d) => { if (noite().id > d.dataset.ate) d.hidden = true; });

  /* ------------------------------------------------------------ Início: promoções */
  const listaPromos = $("#promos-lista");
  if (listaPromos) {
    const cards = Object.fromEntries($$(".promo", listaPromos).map((c) => [c.dataset.promo, c]));
    const render = () => {
      const n = noite();
      Object.values(cards).forEach((c) => { c.hidden = true; });
      ordemPromos(n).forEach(({ p, e }) => {
        const card = cards[p.id];
        if (!card) return;
        listaPromos.append(card);
        card.hidden = false;
        const hoje = deHoje(e);
        card.classList.toggle("hoje", hoje);
        $(".promo-hoje", card).hidden = !hoje;
        const rel = $(".promo-relogio", card);
        // card especial ligado antes de abrir: só "Só hoje, até…"; o relógio aparece quando começa
        rel.hidden = !hoje || (especial(p) && e.estado === "antes");
        if (e && e.estado === "antes") rel.textContent = `Hoje, a partir das ${horaTxt(e.abre)}`;
        if (e && e.estado === "ativa") rel.textContent = `⏱ termina em ${restaTxt(e.resta)}`;
      });
    };
    render();
    // atualiza no começo de cada minuto
    setTimeout(() => { render(); setInterval(render, MIN); }, (60 - noite().seg) * 1000);
  }

  const pontos = $("#pontos");
  const abrirPontos = () => {
    if (pontos && location.hash === "#pontos") {
      pontos.open = true;
      pontos.scrollIntoView({ block: "start" });
    }
  };
  abrirPontos();
  addEventListener("hashchange", abrirPontos);

  /* ------------------------------------------------------------ ficha do produto */
  const ficha = $("#ficha");
  let fechandoPorVoltar = false;
  if (ficha) {
    const conteudo = $(".ficha-conteudo", ficha);
    const mostrar = (id) => {
      const t = document.getElementById(`t-${id}`);
      if (!t) return false;
      conteudo.replaceChildren(t.content.cloneNode(true));
      aplicarSelos(conteudo);
      abrirDialogo(ficha);
      $(".ficha-corpo", ficha).scrollTop = 0;
      track("ficha", { item: id });
      medirProduto(id);
      return true;
    };
    const idDoHash = () => decodeURIComponent(location.hash.slice(1));

    document.addEventListener("click", (e) => {
      const alvo = e.target.closest("[data-item]");
      if (!alvo) return;
      const id = alvo.dataset.item;
      if (!document.getElementById(`t-${id}`)) return;
      e.preventDefault();
      // dentro da ficha, trocar de produto não empilha histórico
      if (ficha.open && history.state && history.state.ficha) history.replaceState({ ficha: id }, "", `#${id}`);
      else history.pushState({ ficha: id }, "", `#${id}`);
      mostrar(id);
    });

    ficha.addEventListener("close", () => {
      pararProduto();
      if (fechandoPorVoltar) { fechandoPorVoltar = false; return; }
      if (history.state && history.state.ficha) history.back();
      else history.replaceState(null, "", location.pathname + location.search);
      setTimeout(verificarLembrete, 400);
    });

    addEventListener("popstate", () => {
      const id = idDoHash();
      if (id && document.getElementById(`t-${id}`)) mostrar(id);
      else if (ficha.open) { fechandoPorVoltar = true; fecharDialogo(ficha); }
    });

    // chegou com #produto (busca ou "Combina com" de outra página): o Voltar fecha a ficha antes de sair
    const inicial = idDoHash();
    if (inicial && document.getElementById(`t-${inicial}`)) {
      history.replaceState(null, "", location.pathname + location.search);
      history.pushState({ ficha: inicial }, "", `#${inicial}`);
      mostrar(inicial);
    }
  }

  /* ------------------------------------------------------------ cardápio: busca e filtros */
  const busca = $("#busca");
  if (busca) {
    const grade = $("#grade"), resultados = $("#resultados");
    const filtros = $$(".filtro");
    let indice = null;
    const carregar = async () => {
      if (!indice) indice = await fetch("/busca.json").then((r) => r.json());
      return indice;
    };
    const norm = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

    async function atualizar() {
      const q = norm(busca.value).trim();
      const ativos = filtros.filter((f) => f.getAttribute("aria-pressed") === "true").map((f) => f.dataset.filtro);
      if (!q && !ativos.length) { resultados.hidden = true; grade.hidden = false; return; }
      const { itens } = await carregar();
      const toks = q.split(/\s+/).filter(Boolean);
      const casa = (h) => toks.every((t) => h.includes(t));
      const achados = itens.filter((it) => casa(it.h) && ativos.every((f) => it[f] || (f === "sem_carne" && it.vo.length)));

      let html = "";
      const grupos = new Map();
      achados.forEach((it) => { if (!grupos.has(it.c)) grupos.set(it.c, []); grupos.get(it.c).push(it); });
      const contagem = achados.length === 1 ? "1 item" : `${achados.length} itens`;
      html = `<p class="resultados-cont">${contagem}</p>`;
      grupos.forEach((lst, cat) => {
        html += `<h2 class="sub-vermelho">${esc(cat)}</h2><ul class="res-lista">` + lst.map((it) => {
          const veg = ativos.includes("sem_carne") && !it.sem_carne && it.vo.length ? `<span class="res-cat">Opção vegetariana: ${esc(it.vo.join(", "))}</span>` : "";
          return `<li><a class="res${it.x ? " res-indisponivel" : ""}" href="${esc(it.u)}"><span class="res-nome">${esc(it.n)}${veg}</span><span class="res-preco">${it.x ? "Não disponível" : esc(it.p)}</span></a></li>`;
        }).join("") + "</ul>";
      });
      if (!achados.length) html += '<p class="res-vazio">Nada encontrado. Tente outra palavra ou pergunte ao atendente.</p>';
      resultados.innerHTML = html;
      resultados.hidden = false;
      grade.hidden = true;
    }

    let espera;
    busca.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(atualizar, 120); });
    busca.addEventListener("focus", () => { carregar().catch(() => {}); }, { once: true });
    busca.addEventListener("search", atualizar);
    filtros.forEach((f) => f.addEventListener("click", () => {
      // os filtros nunca se cruzam: ligar um desliga os outros
      const ligado = f.getAttribute("aria-pressed") !== "true";
      filtros.forEach((x) => x.setAttribute("aria-pressed", String(x === f && ligado)));
      if (ligado) track("filtro", { filtro: f.dataset.filtro });
      atualizar();
    }));
    // ao voltar para a página (botão Voltar), o navegador pode ter guardado o texto digitado
    addEventListener("pageshow", () => { if (busca.value || filtros.some((f) => f.getAttribute("aria-pressed") === "true")) atualizar(); });
  }

  /* ------------------------------------------------------------ guia: modo garçom */
  const garcom = $("#garcom");
  if (garcom) {
    document.addEventListener("click", (e) => {
      const t = e.target.closest("[data-termo]");
      if (!t) return;
      $(".garcom-pt", garcom).textContent = t.dataset.pt;
      abrirDialogo(garcom);
    });
  }

  /* ------------------------------------------------------------ lembrete de avaliação (RF-23) */
  const lembrete = $("#lembrete");
  const CHAVE = "espeto.lembrete";
  const n0 = noite();
  const est = ler(CHAVE) || {};
  if (est.noite !== n0.id) {
    est.volta = !!est.noite; // já veio em outra noite
    est.noite = n0.id;
    est.inicio = agora();
    est.aberturas = 0;
  }
  est.aberturas += 1;
  guardar(CHAVE, est);

  function mostrarLembrete(volta) {
    const p = $(".lembrete-texto", lembrete);
    p.textContent = volta ? p.dataset.volta : p.dataset.normal;
    lembrete.hidden = false;
    est.mostrado = est.noite;
    guardar(CHAVE, est);
    track("lembrete-mostrado", { volta });
  }
  function verificarLembrete() {
    if (!lembrete || !lembrete.hidden) return;
    if (ficha && ficha.open) return;
    const forcar = params.get("lembrete");
    if (forcar) return mostrarLembrete(forcar === "volta");
    const t = agora(), passou = t - est.inicio;
    if (est.mostrado === est.noite) return;
    if (est.silencio && t < est.silencio) return;
    if (passou < 20 * MIN) return;
    if (est.aberturas >= 3 || passou >= 60 * MIN || est.volta) mostrarLembrete(est.volta);
  }
  if (lembrete) {
    const silenciar = (dias) => {
      est.silencio = agora() + dias * DIA;
      guardar(CHAVE, est);
      lembrete.hidden = true;
    };
    $("#lembrete-avaliar").addEventListener("click", () => silenciar(90));
    $("#lembrete-nao").addEventListener("click", () => silenciar(7));
    setTimeout(verificarLembrete, 1500);
  }

  /* ------------------------------------------------------------ aviso de simulação */
  if (deslocamento) {
    const n = noite();
    const local = new Date(agora() + SP);
    const a = document.createElement("a");
    a.className = "simulacao";
    a.href = "?agora=real";
    a.textContent = `Simulação: ${DIAS[local.getUTCDay()]} ${String(local.getUTCHours()).padStart(2, "0")}:${String(local.getUTCMinutes()).padStart(2, "0")} (noite de ${DIAS[n.dia]}) · sair`;
    document.body.append(a);
  }
})();
