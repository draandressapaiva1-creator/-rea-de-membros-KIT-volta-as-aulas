const view = document.querySelector("#view");
const dialog = document.querySelector("#detail");
const detail = document.querySelector("#detail-body");
const icon = name => `<i data-lucide="${name}" aria-hidden="true"></i>`;
const escapeContent = value => String(value ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const routes = { inicio: "Início", biblioteca: "Biblioteca", materiais: "Materiais de apoio", bonus: "Bônus Premium", projetar: "Projetar na sala", conta: "Minha sessão", entrar: "Entrar" };
const projectionRoutes = { "projetar-mapa": "interest", "projetar-jardim": "garden", "projetar-combinados": "agreement" };
const projectionDays = { 2: "projetar-mapa", 5: "projetar-jardim", 6: "projetar-combinados" };
const navigation = [
  ["inicio", "layout-grid"], ["biblioteca", "book-open-text"], ["materiais", "files"], ["projetar", "presentation"], ["bonus", "gift"]
];
const categoryStyles = [
  ["hand-heart", "menta"], ["users-round", "amarelo"], ["clipboard-list", "lilas"],
  ["search", "rosa"], ["calendar-days", "azul"]
];
const library = { items: kitItems, categories: kitCategories };
const filters = { search: "", year: "", category: "" };
const sessionKey = "kit-primeiros-dias-entrada";
let returnFocus;
let currentRoute;
let entered = false;
try { entered = sessionStorage.getItem(sessionKey) === "1"; } catch {}
const yearLabel = years => years === "1,2" ? "1º e 2º ano" : years === "1" || years === "2" ? years + "º ano" : "";
const heading = (title, summary) => `<div class="page-heading"><h1>${title}</h1><p>${summary}</p></div>`;
const uiLink = (route, label, cls = "text-button") => `<a class="${cls}" href="#${route}">${label} ${icon("arrow-right")}</a>`;

function activityCards(items) {
  if (!items.length) return '<div class="empty">Nenhuma dinâmica encontrada.</div>';
  return `<div class="grid">${items.map(item => {
    const [symbol, color] = categoryStyles[Math.max(0, library.categories.indexOf(item.category)) % categoryStyles.length];
    return `
      <article class="card">
        <div class="card-top">
          <span class="tile ${item.color || color}">${icon(item.icon || symbol)}</span>
          <span class="tag">Dia ${String(item.day).padStart(2, "0")} · ${yearLabel(item.years)}</span>
        </div>
        <h3>${escapeContent(item.title)}</h3><p>${escapeContent(item.summary)}
          ${currentRoute === "biblioteca" ? `<small class="material-reference">${escapeContent(item.category)}</small>` : ""}
        </p>
        <div class="card-bottom">
          <span class="duration">${item.time ? icon("clock-3") + escapeContent(item.time) : ""}</span>
          <button class="text-button" data-entry="${escapeContent(item.id)}" aria-label="Abrir roteiro: ${escapeContent(item.title)}">Abrir roteiro ${icon("arrow-right")}</button>
        </div>
      </article>`;
  }).join("")}</div>`;
}

function pageCount(item) {
  return `${item.pages} ${item.pages === 1 ? "página" : "páginas"}`;
}

function materialCards(items) {
  return `<div class="grid">${items.map(item => {
    const activity = library.items.find(candidate => candidate.id === item.activityId);
    return `<article class="card">
      <div class="card-top"><span class="tile ${item.color}">${icon(item.icon)}</span>
      <span class="tag">${item.kind === "bonus" ? "Bônus" : "PDF"} · ${pageCount(item)}</span></div>
      <h3>${escapeContent(item.title)}</h3>
      <p>${escapeContent(item.summary)}${activity ? `<small class="material-reference">Dia ${String(activity.day).padStart(2, "0")} · ${escapeContent(activity.title)}</small>` : ""}</p>
      <div class="card-bottom">
        <button class="text-button" data-entry="${escapeContent(item.id)}" aria-label="Ver material: ${escapeContent(item.title)}">Ver material ${icon("arrow-right")}</button>
        ${pdfLink(item)}
      </div>
    </article>`;
  }).join("")}</div>`;
}

function pdfLink(item, primary = false, download = true) {
  const href = `pdfs/${encodeURIComponent(item.id)}.pdf`;
  const title = escapeContent(item.title);
  if (!download) {
    return `<a class="button button-outline" href="${href}" target="_blank" rel="noopener">
      ${icon("printer")} Abrir PDF para imprimir
    </a>`;
  }
  const filename = item.title.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + ".pdf";
  return `<a class="${primary ? "button button-green" : "text-button"}" href="${href}" download="${filename}" aria-label="Baixar PDF: ${title}">
    ${icon("download")} Baixar PDF
  </a>`;
}

function collectionCards() {
  return `<div class="grid">${kitCollections.map(item => `<article class="card">
    <div class="card-top"><span class="tile ${item.color}">${icon(item.icon)}</span><span class="tag">${pageCount(item)}</span></div>
    <h3>${escapeContent(item.title)}</h3><p>${escapeContent(item.summary)}</p>
    <div class="card-bottom">${pdfLink(item)}</div>
  </article>`).join("")}</div>`;
}

function home() {
  const featured = library.items.filter(item => item.kind === "activity").slice(0, 3);
  return `
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-copy">
        <span class="hero-label">${icon("sparkles")} VOLTA ÀS AULAS 2027</span>
        <h1 id="hero-title">Kit Primeiros Dias</h1>
        <p class="hero-message">Chega de salvar ideias.<br>Prepare a primeira aula.</p>
        <p class="hero-help">Escolha o que você quer trabalhar com a turma e abra o roteiro da dinâmica.</p>
        <div class="hero-links">${uiLink("biblioteca", "Explorar biblioteca", "button button-gold")}
        ${uiLink("projetar", "Projetar na sala", "button hero-secondary")}</div>
      </div>
    </section>
    <section class="stats" aria-label="Atalhos do kit">
      <a class="stat" href="#biblioteca"><span class="tile menta">${icon("book-open-text")}</span><span><strong>Biblioteca</strong><small>Roteiros por objetivo</small></span>${icon("chevron-right")}</a>
      <a class="stat" href="#materiais"><span class="tile amarelo">${icon("files")}</span><span><strong>Materiais de apoio</strong><small>Recursos para imprimir</small></span>${icon("chevron-right")}</a>
      <a class="stat" href="#bonus"><span class="tile lilas">${icon("gift")}</span><span><strong>Bônus Premium</strong><small>Acesso livre</small></span>${icon("chevron-right")}</a>
    </section>
    <section class="section" aria-labelledby="downloads-title">
      <div class="section-head"><div><h2 id="downloads-title">Cadernos do kit</h2><p>Imprima as páginas de que sua turma precisa.</p></div></div>
      ${collectionCards()}
    </section>
    <section class="section" aria-labelledby="featured-title">
      <div class="section-head"><div><h2 id="featured-title">Comece pela turma</h2><p>Dinâmicas para acolher, conhecer e criar vínculos.</p></div>${uiLink("biblioteca", "Ver biblioteca")}</div>
      ${activityCards(featured)}
    </section>`;
}

function libraryView() {
  return heading("Biblioteca de dinâmicas", "Escolha o que trabalhar com a turma e encontre um roteiro para aplicar.") + `
    <div class="filters">
      <label>Pesquisar por nome <span class="input-wrap">${icon("search")}<input id="search" type="search" value="${escapeContent(filters.search)}" placeholder="Buscar uma dinâmica"></span></label>
      <label>Ano escolar<select id="year"><option value="">Todos os anos</option><option value="1" ${filters.year === "1" ? "selected" : ""}>1º ano</option><option value="2" ${filters.year === "2" ? "selected" : ""}>2º ano</option></select></label>
      <label>Objetivo<select id="category"><option value="">Todos os objetivos</option>${library.categories.map(category => `<option ${category === filters.category ? "selected" : ""}>${escapeContent(category)}</option>`).join("")}</select></label>
    </div>
    <p id="results-count" class="results-count" aria-live="polite"></p>
    <div id="results"></div>`;
}

function updateResults() {
  const normalize = text => text.toLocaleLowerCase("pt-BR").normalize("NFD").replace(/\p{M}/gu, "");
  const search = normalize(filters.search.trim());
  const results = library.items.filter(item => item.kind === "activity"
    && normalize(item.title).includes(search)
    && (!filters.year || item.years.split(",").includes(filters.year))
    && (!filters.category || item.category === filters.category));
  document.querySelector("#results-count").textContent = `${results.length} ${results.length === 1 ? "dinâmica" : "dinâmicas"}`;
  document.querySelector("#results").innerHTML = activityCards(results);
  lucide.createIcons();
}

function loginView() {
  return `<section class="entry" aria-labelledby="entry-title">
    <div class="entry-art">
      <span class="hero-label">${icon("sparkles")} VOLTA ÀS AULAS 2027</span>
      <h1>Kit Primeiros Dias</h1>
      <p>Chega de salvar ideias.<br>Prepare a primeira aula.</p>
    </div>
    <div class="entry-panel">
      <span class="tile menta">${icon("book-open")}</span>
      <h2 id="entry-title">Acesse o kit</h2>
      <p>Preencha os campos para abrir a biblioteca e os bônus. </p>
      <form id="entry-gate" autocomplete="off">
        <label>E-mail de compra<input id="entry-email" type="email" inputmode="email" placeholder="exemplo@email.com" required></label>
        <label>Senha<input id="entry-password" type="password" placeholder="Digite sua senha ou crie sua nova" required></label>
        <button class="button button-green">Entrar na plataforma ${icon("arrow-right")}</button>
      </form>
      <p class="entry-note">Sem verificação. Os dados digitados não são salvos.</p>
    </div>
  </section>`;
}

function accountView() {
  return heading("Minha sessão", "O kit e os bônus estão liberados para todos os visitantes.") + `
    <div class="card form-card">
      <button class="button button-outline" data-logout>Sair da plataforma ${icon("log-out")}</button>
    </div>`;
}

function navigationView() {
  document.querySelector("#navigation").innerHTML = '<p class="nav-label">SEU KIT</p>' + navigation.map(([route, name]) =>
    `<a href="#${route}" ${currentRoute === route ? 'aria-current="page"' : ""}>${icon(name)}${routes[route]}</a>`
  ).join("");
  document.querySelector("#sidebar-plan").innerHTML =
    '<a class="plan-card" href="#conta">' + icon("badge-check") + '<span><strong>Acesso livre</strong><small>Kit e bônus incluídos</small></span></a>';
}

function bonusView() {
  return heading("Bônus Premium", "Os cinco materiais da oferta, com acesso livre para quem entra no kit.") +
    materialCards(library.items.filter(item => item.kind === "bonus"));
}

function render() {
  const hash = location.hash.slice(1);
  currentRoute = Object.hasOwn(projectionRoutes, hash) ? "projetar"
    : Object.hasOwn(routes, hash) && hash !== "entrar" ? hash : "inicio";
  document.body.classList.toggle("entry-only", !entered);
  if (!entered) {
    view.innerHTML = loginView();
    lucide.createIcons();
    return;
  }
  document.querySelector("#breadcrumb").textContent = routes[currentRoute];
  document.querySelector("#account-link span").textContent = "Minha sessão";
  navigationView();

  const pages = {
    inicio: home, biblioteca: libraryView, materiais: () => heading("Materiais de apoio", "Recursos para preparar e aplicar as dinâmicas.") + materialCards(library.items.filter(item => item.kind === "material")),
    bonus: bonusView, projetar: () => heading("Projetar na sala", "Mostre as figuras à turma e jogue uma rodada coletiva antes de distribuir os impressos.") + '<div id="projection"></div>', conta: accountView
  };
  view.innerHTML = pages[currentRoute]();
  if (currentRoute === "biblioteca") updateResults();
  if (currentRoute === "projetar") mountProjection(document.querySelector("#projection"), projectionRoutes[hash]);
  lucide.createIcons();
}

function paragraphs(label, text) {
  return text ? `<section><h3>${label}</h3><p>${escapeContent(text)}</p></section>` : "";
}

function openEntry(item) {
  const activity = item.kind === "activity";
  const attached = library.items.filter(material => material.activityId === item.id);
  const label = activity ? `DIA ${String(item.day).padStart(2, "0")} · ${escapeContent(item.category)}`
    : item.kind === "bonus" ? "BÔNUS PREMIUM" : "MATERIAL DE APOIO";
  detail.innerHTML = `
    <div class="detail-header">
      <div class="eyebrow">${label}</div>
      <button class="icon-button" data-close aria-label="Fechar">${icon("x")}</button>
      <h2 id="detail-title">${escapeContent(item.title)}</h2>
      <p>${escapeContent(item.summary)}</p>
      <div class="detail-meta">
        ${activity ? `<span class="tag">${yearLabel(item.years)}</span><span class="duration">${icon("clock-3")} ${escapeContent(item.time)}</span>` : ""}
        <span class="duration">${icon("file-text")} ${pageCount(item)} em A4</span>
      </div>
    </div>
    <div class="detail-actions">
      ${pdfLink(item, false, false)}
      ${pdfLink(item, true)}
    </div>
    <div class="detail-content">
    ${activity ? `
      ${attached.length ? `<section class="attachments linked-support"><h3>Para imprimir neste dia</h3>${attached.map(material =>
        `<button class="text-button" data-entry="${escapeContent(material.id)}">${escapeContent(material.title)} ${icon("arrow-right")}</button>`).join("")}</section>` : ""}
      ${paragraphs("Objetivo", item.objective)}
      ${paragraphs("Organização", item.requirements)}
      ${paragraphs("Materiais", item.materials)}
      ${paragraphs("Antes da aula", item.preparation)}
      <section class="linked-support"><h3>Demonstração em 1 minuto</h3><p>${escapeContent(item.demonstration)}</p>
        ${projectionDays[item.day] ? uiLink(projectionDays[item.day], "Projetar na sala") : ""}
      </section>
      <section><h3>Passo a passo</h3><ol class="route-steps">${item.steps.map(([time, title, instruction]) =>
        `<li><strong>${escapeContent(title)}</strong> <span class="tag">${escapeContent(time)}</span><p>${escapeContent(instruction)}</p></li>`).join("")}</ol></section>
      ${paragraphs("Falas e perguntas", item.prompts)}
      ${paragraphs("Para o 1º ano", item.year1)}
      ${paragraphs("Para o 2º ano", item.year2)}
      ${paragraphs("Outras maneiras de participar", item.participation)}
      ${paragraphs("O que observar", item.observation)}
      ${paragraphs("Encerramento", item.closing)}
      ${paragraphs("Próximo encontro", item.next)}
    ` : `<figure class="print-preview"><img src="paginas/${encodeURIComponent(item.id)}.webp" width="680" height="962" alt="Prévia de uma página de ${escapeContent(item.title)}"></figure>`}
    </div>`;
  lucide.createIcons();
  if (!dialog.open) dialog.showModal();
  else {
    dialog.scrollTop = 0;
    detail.querySelector("[data-close]").focus();
  }
}

view.addEventListener("input", event => {
  const { id, value } = event.target;
  if (id === "search") {
    filters.search = value;
    updateResults();
  }
});

view.addEventListener("change", event => {
  const { id, value } = event.target;
  if (id === "year" || id === "category") {
    filters[id] = value;
    updateResults();
  }
});

view.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.dataset.entry) {
    returnFocus = button;
    openEntry(library.items.find(item => item.id === button.dataset.entry));
  }
  if (button.hasAttribute("data-logout")) {
    entered = false;
    try { sessionStorage.removeItem(sessionKey); } catch {}
    history.replaceState(null, "", "#entrar");
    render();
    view.querySelector("#entry-email").focus();
  }
});

view.addEventListener("submit", event => {
  if (event.target.id !== "entry-gate") return;
  event.preventDefault();
  event.target.reset();
  entered = true;
  try { sessionStorage.setItem(sessionKey, "1"); } catch {}
  render();
  document.querySelector("#principal").focus();
});

dialog.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (button?.hasAttribute("data-close")) dialog.close();
  if (button?.dataset.entry) openEntry(library.items.find(item => item.id === button.dataset.entry));
});
dialog.addEventListener("close", () => returnFocus?.focus());
window.addEventListener("hashchange", () => {
  if (location.hash === "#principal") return;
  if (dialog.open) dialog.close();
  render();
  window.scrollTo(0, 0);
  document.querySelector("#principal").focus({ preventScroll: true });
});
render();
