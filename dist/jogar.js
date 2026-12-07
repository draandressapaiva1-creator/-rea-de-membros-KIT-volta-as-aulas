const playTabs = {
  interest: "Mapa de interesses",
  garden: "Jardim em pares",
  agreement: "Cenas de convivência"
};
const playState = {
  mode: "interest",
  column: 0,
  interests: [[], [], []],
  clue: "",
  pairs: [],
  scene: 0,
  revealed: false,
  feedback: ""
};
const interestColumns = ["Eu gosto", "Meu colega gosta", "Nós dois"];
const gardenAnswerOrder = [3, 1, 5, 0, 2, 4];

function playImage(card) {
  return `<img src="arte/${card.id}.webp" alt="${escapeContent(card.description || "")}" width="240" height="180">`;
}

function playChoice(card, action, pressed = false) {
  return `<button class="play-choice" data-play="${action}:${card.id}" aria-pressed="${pressed}">
    ${playImage(card)}<span>${escapeContent(card.label)}</span>
  </button>`;
}

function playInterests() {
  return `
    <p class="play-instruction">Escolha uma coluna. Aponte a figura que deseja colocar nela. Se a dupla descobrir um gosto em comum, coloque uma cópia na coluna “Nós dois”.</p>
    <div class="play-columns">${interestColumns.map((title, index) => `
      <section class="play-column">
        <button class="button button-outline" data-play="column:${index}" aria-pressed="${index === playState.column}">${title}</button>
        <div class="play-slots">${playState.interests[index].map(id => {
          const card = kitProjection.interest.find(item => item.id === id);
          return `<button data-play="remove:${index}:${id}" aria-label="Tirar ${escapeContent(card.label)} de ${title}">
            ${playImage(card)}<span>${escapeContent(card.label)} ×</span></button>`;
        }).join("") || '<span class="play-empty">Até duas figuras</span>'}</div>
      </section>`).join("")}
    </div>
    <div class="play-deck">${kitProjection.interest.map(card => playChoice(card, "place", playState.interests[playState.column].includes(card.id))).join("")}</div>`;
}

function playGarden() {
  const clues = kitProjection.garden.filter(pair => !playState.pairs.includes(pair.clue.id));
  const answers = gardenAnswerOrder.map(index => kitProjection.garden[index]).filter(pair => !playState.pairs.includes(pair.clue.id));
  return `
    <p class="play-instruction">Uma pessoa escolhe uma pista. A outra aponta uma figura que combina. Conversem sobre a relação e troquem de vez.</p>
    ${clues.length ? `<h3>1. Escolha uma pista</h3><div class="play-deck play-deck--garden">${clues.map(pair => playChoice(pair.clue, "clue", pair.clue.id === playState.clue)).join("")}</div>
    <h3>2. Escolha uma resposta</h3><div class="play-deck play-deck--garden">${answers.map(pair => playChoice(pair.answer, "answer")).join("")}</div>` : '<p class="notice">O jardim ficou completo. Escolham a ligação que mais gostaram de explicar.</p>'}
    <h3>Pares montados · ${playState.pairs.length} de 6</h3>
    <ol class="play-pairs">${playState.pairs.map(id => {
      const pair = kitProjection.garden.find(p => p.clue.id === id);
      return `<li><strong>${escapeContent(pair.clue.label)} + ${escapeContent(pair.answer.label)}</strong> ${escapeContent(pair.reason)}</li>`;
    }).join("")}</ol>`;
}

function playAgreements() {
  const scene = kitProjection.agreement[playState.scene];
  return `
    <p class="play-instruction">Repare no que as crianças estão fazendo. Mostre a cena sem revelar a frase. Convide a turma a conversar e representar a ação.</p>
    <div class="play-scene">
      <figure>${playImage(scene)}<figcaption>Cena ${playState.scene + 1} de ${kitProjection.agreement.length}</figcaption></figure>
      <div>
        <h3>Olhe, converse e encene</h3>
        <ol><li>O que você vê nesta cena?</li><li>Que gesto ou objeto dá uma pista?</li><li>Como a nossa turma poderia praticar essa ação hoje?</li></ol>
        ${playState.revealed ? `<p class="notice"><strong>${escapeContent(scene.label)}</strong> ${escapeContent(scene.action)}</p>` : '<button class="button button-green" data-play="reveal">Revelar a ação</button>'}
        <div class="play-controls">
          <button class="button button-outline" data-play="scene:-1" ${playState.scene === 0 ? "disabled" : ""}>Cena anterior</button>
          <button class="button button-outline" data-play="scene:1" ${playState.scene === kitProjection.agreement.length - 1 ? "disabled" : ""}>Próxima cena</button>
        </div>
      </div>
    </div>`;
}

function mountProjection(container, mode) {
  if (mode) {
    playState.mode = mode;
    playState.feedback = "";
  }
  const screens = { interest: playInterests, garden: playGarden, agreement: playAgreements };
  function draw(focusFrom = "") {
    container.innerHTML = `
      <div class="play-tabs" aria-label="Atividades para projetar">${Object.entries(playTabs).map(([mode, title]) =>
        `<button class="button button-outline" data-play="mode:${mode}" aria-pressed="${mode === playState.mode}">${title}</button>`).join("")}
      </div>
      <section class="play-panel" aria-label="${playTabs[playState.mode]}" tabindex="-1">
        <div class="play-panel-head"><h2>${playTabs[playState.mode]}</h2><button class="text-button" data-play="reset">Recomeçar</button></div>
        <p class="play-feedback" role="status">${escapeContent(playState.feedback)}</p>
        ${screens[playState.mode]()}
      </section>`;
    if (focusFrom) {
      const previous = [...container.querySelectorAll("[data-play]")].find(button => button.dataset.play === focusFrom && !button.disabled);
      (previous || container.querySelector(".play-panel")).focus({ preventScroll: true });
    }
  }

  container.addEventListener("click", event => {
    const button = event.target.closest("[data-play]");
    if (!button) return;
    const [action, input, target] = button.dataset.play.split(":");
    if (action === "mode") {
      playState.mode = input;
      playState.feedback = "";
    } else if (action === "column") {
      playState.column = Number(input);
      playState.feedback = "";
    } else if (action === "place") {
      const slots = playState.interests[playState.column];
      const name = kitProjection.interest.find(card => card.id === input).label;
      if (slots.includes(input)) {
        slots.splice(slots.indexOf(input), 1);
        playState.feedback = name + " saiu desta coluna.";
      } else if (slots.length < 2) {
        slots.push(input);
        playState.feedback = name + " entrou na coluna “" + interestColumns[playState.column] + "”.";
      } else {
        playState.feedback = "A coluna está cheia. Tire uma figura para colocar outra.";
      }
    } else if (action === "remove") {
      playState.interests[Number(input)] = playState.interests[Number(input)].filter(id => id !== target);
      playState.feedback = "Figura retirada.";
    } else if (action === "clue") {
      playState.clue = input;
      playState.feedback = "Agora escolha uma resposta.";
    } else if (action === "answer") {
      const pair = kitProjection.garden.find(item => item.clue.id === playState.clue);
      if (!pair) playState.feedback = "Escolha primeiro uma pista.";
      else if (pair.answer.id !== input) playState.feedback = "Essa resposta pertence a outro par do tabuleiro. Façam uma pausa, contem a pista ao colega e tentem outra.";
      else {
        playState.pairs.push(pair.clue.id);
        playState.clue = "";
        playState.feedback = "Par montado! " + pair.reason;
      }
    } else if (action === "scene") {
      playState.scene += Number(input);
      playState.revealed = false;
      playState.feedback = "";
    } else if (action === "reveal") {
      playState.revealed = true;
      playState.feedback = "Ação revelada abaixo da cena.";
    } else if (action === "reset") {
      if (playState.mode === "interest") {
        playState.interests = [[], [], []];
        playState.column = 0;
      } else if (playState.mode === "garden") {
        playState.clue = "";
        playState.pairs = [];
      } else {
        playState.scene = 0;
        playState.revealed = false;
      }
      playState.feedback = "Nova rodada.";
    }
    draw(button.dataset.play);
  });
  draw();
}
