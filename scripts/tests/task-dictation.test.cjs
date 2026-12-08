const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../../static/js/task-dictation.js"), "utf8");
function setup({ supported = true } = {}) {
  const events = {};
  const button = { disabled: true, attributes: {}, setAttribute(k, v) { this.attributes[k] = v; }, addEventListener(k, fn) { events[k] = fn; } };
  const status = {}, label = {}, preview = {};
  const submits = [];
  let onSubmit;
  const save = { value: "save" };
  const complete = { value: "complete" };
  const form = { addEventListener(k, fn) { onSubmit = fn; }, querySelector() { return save; }, requestSubmit(btn) { submits.push(btn); } };
  const field = { value: "Texto existente", selectionEnd: 15, form,
    setRangeText(text, start, end) { this.value = this.value.slice(0, start) + text + this.value.slice(end); this.selectionEnd = start + text.length; }, dispatchEvent() {} };
  const panel = { classList: { toggle() {} }, querySelector(selector) { return {"[data-dictation-toggle]": button, "[data-dictation-button-label]": label, "[data-dictation-status]": status, "[data-dictation-preview]": preview}[selector]; } };
  let recognition;
  class Recognition {
    constructor() { recognition = this; }
    start() { this.starts = (this.starts || 0) + 1; }
    stop() { this.stops = (this.stops || 0) + 1; }
    abort() {}
  }
  const timers = new Map();
  const window = { isSecureContext: true, SpeechRecognition: supported ? Recognition : undefined,
    addEventListener() {}, setTimeout(fn) { timers.set(1, fn); return 1; }, clearTimeout(id) { timers.delete(id); } };
  const document = { querySelector() { return panel; }, getElementById() { return field; } };
  vm.runInNewContext(source, { window, document, Event: class {} });
  return { button, status, label, preview, field, form, submits, complete, recognition, timers,
    click() { events.click(); },
    submit(btn = complete) { const event = { submitter: btn, prevented: false, preventDefault() { this.prevented = true; } }; onSubmit(event); return event; } };
}
const result = (text, final) => Object.assign([{ transcript: text }], { isFinal: final });
test("unsupported browser keeps manual input available", () => {
  const ui = setup({ supported: false });
  assert.equal(ui.button.disabled, true);
  assert.match(ui.status.textContent, /indisponível/);
  assert.equal(ui.field.value, "Texto existente");
});
test("final results are appended once and interim text stays separate", () => {
  const ui = setup(); ui.click();
  assert.equal(ui.recognition.lang, "pt-BR");
  ui.recognition.onresult({ results: [result("Ligar amanhã", false)] });
  assert.equal(ui.field.value, "Texto existente");
  assert.equal(ui.preview.textContent, "Ligar amanhã");
  ui.recognition.onresult({ results: [result("Ligar amanhã.", true)] });
  ui.recognition.onresult({ results: [result("Ligar amanhã.", true)] });
  assert.equal(ui.field.value, "Texto existente Ligar amanhã.");
  ui.recognition.onend();
  assert.equal(ui.button.attributes["aria-pressed"], "false");
  ui.click();
  ui.recognition.onresult({ results: [result("Enviar proposta.", true)] });
  assert.equal(ui.field.value, "Texto existente Ligar amanhã. Enviar proposta.");
});
test("microphone denial restores the button and preserves text", () => {
  const ui = setup(); ui.click();
  ui.recognition.onerror({ error: "not-allowed" }); ui.recognition.onend();
  assert.match(ui.status.textContent, /não autorizado/);
  assert.equal(ui.button.disabled, false);
  assert.equal(ui.field.value, "Texto existente");
});
test("save waits for final words and retains the original complete action", () => {
  const ui = setup(); ui.click();
  const event = ui.submit();
  assert.equal(event.prevented, true);
  assert.equal(ui.submits.length, 0);
  ui.recognition.onresult({ results: [result("Cliente confirmou.", true)] });
  ui.recognition.onend();
  assert.equal(ui.submits[0], ui.complete);
  assert.equal(ui.field.value, "Texto existente Cliente confirmou.");
  assert.equal(ui.timers.size, 0);
});
test("recognition timeout does not silently submit unfinished text", () => {
  const ui = setup(); ui.click(); ui.submit();
  ui.timers.get(1)(); ui.recognition.onend();
  assert.equal(ui.submits.length, 0);
  assert.match(ui.status.textContent, /clique novamente/);
});
