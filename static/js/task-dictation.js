(() => {
  const panel = document.querySelector("[data-task-dictation]");
  if (!panel) return;
  const field = document.getElementById("id_description");
  const toggle = panel.querySelector("[data-dictation-toggle]");
  const label = panel.querySelector("[data-dictation-button-label]");
  const status = panel.querySelector("[data-dictation-status]");
  const preview = panel.querySelector("[data-dictation-preview]");
  const form = field.form;
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition || !window.isSecureContext) {
    status.textContent = !window.isSecureContext
      ? "O ditado por voz precisa de uma conexão HTTPS ou do acesso local ao sistema. Você pode digitar normalmente."
      : "Ditado por voz indisponível neste navegador. Use um navegador compatível ou digite normalmente.";
    return;
  }
  let recognition;
  try { recognition = new Recognition(); } catch {
    status.textContent = "Não foi possível iniciar o reconhecimento de voz neste navegador. Você pode digitar normalmente.";
    return;
  }
  recognition.lang = "pt-BR";
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  let active = false;
  let stopping = false;
  let hadError = false;
  let received = false;
  let processed = new Set();
  let pendingSubmit = null;
  let submitTimer = null;
  const setState = (recording, waiting = false) => {
    active = recording;
    stopping = waiting;
    toggle.disabled = waiting;
    toggle.setAttribute("aria-pressed", String(recording));
    panel.classList.toggle("is-listening", recording);
    label.textContent = waiting ? "Finalizando ditado…" : recording ? "Parar ditado" : "Ditar descrição";
  };
  const appendText = (text) => {
    const phrase = text.trim();
    if (!phrase) return;
    // Insert at the current caret without replacing text the user has written.
    const position = field.selectionEnd ?? field.value.length;
    const before = field.value.slice(0, position);
    const after = field.value.slice(position);
    const inserted = (before && !/\s$/.test(before) ? " " : "") + phrase + (after && !/^\s/.test(after) ? " " : "");
    field.setRangeText(inserted, position, position, "end");
    field.dispatchEvent(new Event("input", { bubbles: true }));
    received = true;
  };
  const finishSubmit = () => {
    if (submitTimer) window.clearTimeout(submitTimer);
    submitTimer = null;
    const button = pendingSubmit;
    pendingSubmit = null;
    if (button) form.requestSubmit(button);
  };
  toggle.disabled = false;
  status.textContent = "Clique em Ditar descrição, permita o microfone e fale em português.";
  toggle.addEventListener("click", () => {
    if (active) {
      setState(true, true);
      status.textContent = "Finalizando o texto reconhecido…";
      try { recognition.stop(); } catch { setState(false); }
      return;
    }
    hadError = false;
    received = false;
    processed = new Set();
    preview.hidden = true;
    preview.textContent = "";
    // Mark as active immediately, preventing multiple starts during permission prompts.
    setState(true);
    status.textContent = "Aguardando acesso ao microfone…";
    try { recognition.start(); } catch {
      setState(false);
      status.textContent = "Não foi possível iniciar o ditado. Confira o microfone e tente novamente.";
    }
  });
  recognition.onstart = () => {
    if (!stopping) status.textContent = "Ouvindo… fale sua descrição. Clique em Parar ditado ao terminar.";
  };
  recognition.onresult = (event) => {
    const interim = [];
    for (let index = 0; index < event.results.length; index += 1) {
      const result = event.results[index];
      if (result.isFinal && !processed.has(index)) {
        processed.add(index);
        appendText(result[0].transcript);
      } else if (!result.isFinal) interim.push(result[0].transcript);
    }
    preview.textContent = interim.join(" ");
    preview.hidden = !preview.textContent;
  };
  recognition.onerror = (event) => {
    hadError = true;
    const messages = {
      "not-allowed": "Acesso ao microfone não autorizado. Permita o microfone nas configurações do navegador para usar o ditado.",
      "service-not-allowed": "O reconhecimento de voz não está autorizado neste navegador.",
      "audio-capture": "Microfone não encontrado ou indisponível. Confira a conexão e as permissões.",
      "network": "O serviço de reconhecimento de voz está indisponível. Confira sua conexão e tente novamente.",
      "no-speech": "Nenhuma fala foi detectada. Clique em Ditar descrição para tentar novamente.",
      "language-not-supported": "O serviço de reconhecimento não oferece português neste navegador.",
      "aborted": "Ditado interrompido. O texto já reconhecido foi mantido."
    };
    status.textContent = messages[event.error] || "O ditado foi interrompido. O texto já reconhecido foi mantido; você pode continuar digitando.";
    // Some implementations don't dispatch end reliably after an error.
    setState(false);
    preview.hidden = true;
    preview.textContent = "";
  };
  recognition.onend = () => {
    setState(false);
    preview.hidden = true;
    preview.textContent = "";
    if (!hadError) status.textContent = received
      ? "Ditado finalizado. Revise o texto e salve a tarefa."
      : "Nenhum texto foi reconhecido. Tente novamente ou digite a descrição.";
    finishSubmit();
  };
  form.addEventListener("submit", (event) => {
    if (!active && !stopping) return;
    event.preventDefault();
    if (pendingSubmit) return;
    pendingSubmit = event.submitter || form.querySelector('button[value="save"]');
    setState(true, true);
    status.textContent = "Finalizando o ditado antes de salvar…";
    // Wait for final results before preserving the original submit action.
    submitTimer = window.setTimeout(() => {
      pendingSubmit = null;
      setState(false);
      hadError = true;
      try { recognition.abort(); } catch { /* Recognition may already have ended. */ }
      status.textContent = "O ditado demorou a finalizar. Revise o texto reconhecido e clique novamente para salvar.";
    }, 5000);
    try { recognition.stop(); } catch {
      setState(false);
      finishSubmit();
    }
  });
  window.addEventListener("pagehide", () => {
    pendingSubmit = null;
    if (submitTimer) window.clearTimeout(submitTimer);
    if (active) {
      try { recognition.abort(); } catch { /* No active microphone to stop. */ }
    }
  });
})();
