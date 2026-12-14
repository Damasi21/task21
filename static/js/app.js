if (window.lucide) {
  window.lucide.createIcons();
}

document.addEventListener("dblclick", (event) => {
  if (event.target.closest("a, button, input, select, textarea")) return;
  const row = event.target.closest("[data-negotiation-url], [data-task-url], [data-customer-url], [data-product-url], [data-service-url], [data-proposal-url], [data-project-url]");
  if (row) window.location.assign(row.dataset.negotiationUrl || row.dataset.taskUrl || row.dataset.customerUrl || row.dataset.productUrl || row.dataset.serviceUrl || row.dataset.proposalUrl || row.dataset.projectUrl);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && event.target.matches("[data-negotiation-url], [data-task-url], [data-customer-url], [data-product-url], [data-service-url], [data-proposal-url], [data-project-url]")) {
    event.preventDefault();
    window.location.assign(event.target.dataset.negotiationUrl || event.target.dataset.taskUrl || event.target.dataset.customerUrl || event.target.dataset.productUrl || event.target.dataset.serviceUrl || event.target.dataset.proposalUrl || event.target.dataset.projectUrl);
  }
});

document.addEventListener("click", (event) => {
  const tagPicker = event.target.closest("[data-tag-picker]");

  document.querySelectorAll("[data-tag-picker][open]").forEach((openPicker) => {
    if (openPicker !== tagPicker) {
      openPicker.removeAttribute("open");
    }
  });

  const addContactButton = event.target.closest("[data-add-contact]");

  if (addContactButton) {
    const template = document.querySelector("#empty-contact-form");
    const totalForms = document.querySelector("#id_contacts-TOTAL_FORMS");
    const container = document.querySelector(".contacts-formset");

    if (!template || !totalForms || !container) {
      return;
    }

    const formIndex = Number(totalForms.value);
    const html = template.innerHTML.replaceAll("__prefix__", formIndex);
    container.insertAdjacentHTML("beforeend", html);
    totalForms.value = formIndex + 1;
    initializePhoneFields(container);

    if (window.lucide) {
      window.lucide.createIcons();
    }
  }

  const cnpjSearchButton = event.target.closest("[data-cnpj-search]");

  if (cnpjSearchButton) {
    searchCnpj();
  }

  const removeContactButton = event.target.closest("[data-remove-contact]");

  if (removeContactButton) {
    const row = removeContactButton.closest(".contact-row");
    const deleteCheckbox = row?.querySelector("input[type='checkbox'][name$='-DELETE']");

    if (deleteCheckbox) {
      deleteCheckbox.checked = true;
    }

    row?.classList.add("is-removed");
  }

  const editSettingsButton = event.target.closest("[data-edit-settings]");

  if (editSettingsButton) {
    const form = editSettingsButton.closest(".settings-item");
    form?.querySelectorAll("input:not([type='hidden'])").forEach((input) => {
      input.disabled = false;
    });
    editSettingsButton.hidden = true;
    form?.querySelector(".settings-save")?.removeAttribute("hidden");
  }
});

document.addEventListener("submit", (event) => {
  event.target.querySelectorAll('input[type="email"]').forEach(applyEmailLowercase);
  event.target.querySelectorAll("[data-registration-text]").forEach(applyRegistrationText);
  const form = event.target.closest("[data-confirm-delete], [data-confirm-submit]");

  if (!form) {
    return;
  }

  const message = form.dataset.confirmSubmit || form.dataset.confirmDelete || "Deseja realmente deletar este registro?";

  if (!window.confirm(message)) {
    event.preventDefault();
  }
});

document.addEventListener("change", (event) => {
  if (event.target.matches('input[type="email"]')) {
    applyEmailLowercase(event.target);
  }
  if (event.target.matches("[data-registration-text]")) {
    applyRegistrationText(event.target);
  }
  if (event.target.matches(phoneFieldSelector)) {
    applyPhoneMask(event.target);
  }

  if (event.target.closest("[data-tag-picker]")) {
    updateTagPickers();
  }

  const selectAll = event.target.closest("[data-select-all-customers]");

  if (!selectAll) {
    return;
  }

  document.querySelectorAll("[data-customer-checkbox]").forEach((checkbox) => {
    checkbox.checked = selectAll.checked;
  });
});

const updateTagPickers = () => {
  document.querySelectorAll("[data-tag-picker]").forEach((picker) => {
    const summary = picker.querySelector("[data-tag-summary]");
    const checkedLabels = Array.from(picker.querySelectorAll("input[type='checkbox']:checked"))
      .map((input) => input.closest("label")?.textContent.trim())
      .filter(Boolean);

    if (!summary) {
      return;
    }

    summary.textContent = checkedLabels.length ? checkedLabels.join(", ") : "Nenhuma tag selecionada";
  });
};

const onlyDigits = (value) => (value || "").replace(/\D/g, "");

const applyEmailLowercase = (field) => {
  if (field.disabled || field.readOnly) return;
  field.value = field.value.toLowerCase();
};

const formatRegistrationText = (value) => value.replace(/\p{L}[\p{L}\p{M}]*/gu,
  (word) => word.charAt(0).toLocaleUpperCase("pt-BR") + word.slice(1).toLocaleLowerCase("pt-BR"));

const applyRegistrationText = (field) => {
  if (field.disabled || field.readOnly) return;
  const start = field.selectionStart;
  const end = field.selectionEnd;
  field.value = formatRegistrationText(field.value);
  if (document.activeElement === field && start !== null) {
    field.setSelectionRange(start, end);
  }
};

const phoneFieldSelector = 'input[name="phone"], input[name="whatsapp"], input[name$="-phone"], input[name$="-whatsapp"]';

const formatPhone = (value) => {
  const digits = onlyDigits(value).slice(0, 11);
  if (!digits) return "";
  if (digits.length <= 2) return `(${digits}`;

  const number = digits.slice(2);
  const prefixLength = digits.length === 11 ? 5 : 4;
  const prefix = number.slice(0, prefixLength);
  const suffix = number.slice(prefixLength);
  return `(${digits.slice(0, 2)}) ${prefix}${suffix ? `-${suffix}` : ""}`;
};

const applyPhoneMask = (field) => {
  const cursor = field.selectionStart;
  const digitsBeforeCursor = onlyDigits(field.value.slice(0, cursor ?? field.value.length)).length;
  const atEnd = cursor === field.value.length;
  field.value = formatPhone(field.value);

  if (document.activeElement === field && cursor !== null) {
    let position = field.value.length;
    if (!atEnd) {
      position = 0;
      let count = 0;
      while (position < field.value.length && count < digitsBeforeCursor) {
        if (/\d/.test(field.value[position])) count += 1;
        position += 1;
      }
    }
    field.setSelectionRange(position, position);
  }
};

const initializePhoneFields = (root = document) => {
  root.querySelectorAll(phoneFieldSelector).forEach((field) => {
    field.type = "tel";
    field.inputMode = "tel";
    field.placeholder = "(xx) xxxxx-xxxx";
    applyPhoneMask(field);
  });
};

document.addEventListener("input", (event) => {
  if (event.target.matches('input[type="email"]')) {
    applyEmailLowercase(event.target);
  }
  if (!event.isComposing && event.target.matches("[data-registration-text]")) {
    applyRegistrationText(event.target);
  }
  if (event.target.matches(phoneFieldSelector)) {
    applyPhoneMask(event.target);
  }
});

const formatCpf = (value) => {
  const digits = onlyDigits(value).slice(0, 11);
  return digits
    .replace(/^(\d{3})(\d)/, "$1.$2")
    .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1-$2");
};

const formatCnpj = (value) => {
  const digits = onlyDigits(value).slice(0, 14);
  return digits
    .replace(/^(\d{2})(\d)/, "$1.$2")
    .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1/$2")
    .replace(/(\d{4})(\d)/, "$1-$2");
};

const setFieldValue = (selector, value, options = {}) => {
  const field = document.querySelector(selector);

  if (!field || value === null || value === undefined || value === "") {
    return;
  }

  if (options.onlyIfEmpty && field.value) {
    return;
  }

  field.value = value;
  field.dispatchEvent(new Event("change", { bubbles: true }));
};

const setTaxIdHint = (message, type = "") => {
  const hint = document.querySelector("[data-tax-id-hint]");

  if (!hint) {
    return;
  }

  hint.textContent = message;
  hint.classList.remove("success", "error");

  if (type) {
    hint.classList.add(type);
  }
};

const updateTaxIdType = () => {
  const taxId = document.querySelector("[data-tax-id]");
  const personType = document.querySelector("[data-person-type]");

  if (!taxId) {
    return;
  }

  const digits = onlyDigits(taxId.value);

  if (digits.length <= 11) {
    taxId.value = formatCpf(digits);
    if (digits.length === 11) {
      setFieldValue("[data-person-type]", "person");
      setTaxIdHint("CPF identificado.");
    } else {
      setTaxIdHint("Digite CPF ou CNPJ.");
    }
  } else {
    taxId.value = formatCnpj(digits);
    if (personType) {
      personType.value = "company";
    }
    if (digits.length === 14) {
      setTaxIdHint("CNPJ identificado. Clique na lupa para consultar no CNPJ.ws.");
    } else {
      setTaxIdHint("CNPJ identificado. Complete os 14 dígitos.");
    }
  }
};

let lastSearchedCnpj = "";
let cnpjSearchController = null;

const searchCnpj = async () => {
  const taxId = document.querySelector("[data-tax-id]");
  const searchButton = document.querySelector("[data-cnpj-search]");

  if (!taxId) {
    return;
  }

  const cnpj = onlyDigits(taxId.value);

  if (cnpj.length !== 14) {
    setTaxIdHint("Para buscar no CNPJ.ws, informe um CNPJ com 14 dígitos.", "error");
    return;
  }

  if (cnpj === lastSearchedCnpj) {
    return;
  }

  lastSearchedCnpj = cnpj;
  setFieldValue("[data-person-type]", "company");
  setTaxIdHint("Consultando CNPJ.ws...", "");

  if (searchButton) {
    searchButton.disabled = true;
  }

  if (cnpjSearchController) {
    cnpjSearchController.abort();
  }

  cnpjSearchController = new AbortController();

  try {
    const response = await fetch(`/integracoes/cnpj-ws/cnpj/${cnpj}/`, {
      signal: cnpjSearchController.signal,
      headers: { Accept: "application/json" },
    });
    let payload = null;

    try {
      payload = await response.json();
    } catch {
      payload = { ok: false, error: "O servidor local nao retornou JSON valido." };
    }

    if (!response.ok || !payload.ok) {
      throw new Error(payload.error || "Não foi possível consultar esse CNPJ.");
    }

    fillCustomerFromCnpjWs(payload.data);
    setTaxIdHint("Dados preenchidos pelo CNPJ.ws.", "success");
  } catch (error) {
    if (error.name !== "AbortError") {
      lastSearchedCnpj = "";
      const message =
        error instanceof TypeError
          ? "Não consegui conectar ao servidor local. Confirme se o Django está rodando em http://127.0.0.1:8021."
          : error.message;
      setTaxIdHint(message, "error");
    }
  } finally {
    if (searchButton) {
      searchButton.disabled = false;
    }
  }
};

const fillCustomerFromCnpjWs = (data) => {
  const establishment = data.estabelecimento || {};
  const mainActivity = establishment.atividade_principal || {};
  const legalNature = data.natureza_juridica || {};
  const city = establishment.cidade || {};
  const state = establishment.estado || {};
  const phone = [establishment.ddd1, establishment.telefone1].filter(Boolean).join("");
  const address = [establishment.tipo_logradouro, establishment.logradouro].filter(Boolean).join(" ");
  const segment = mainActivity.descricao || legalNature.descricao || "";

  setFieldValue("[data-company-name]", data.razao_social);
  setFieldValue("[data-trading-name]", establishment.nome_fantasia);
  setFieldValue("[data-phone]", phone, { onlyIfEmpty: true });
  setFieldValue("[data-whatsapp]", phone, { onlyIfEmpty: true });
  setFieldValue("[data-email]", establishment.email, { onlyIfEmpty: true });
  setFieldValue("[data-postal-code]", establishment.cep);
  setFieldValue("[data-address-line]", address);
  setFieldValue("[data-street-number]", establishment.numero);
  setFieldValue("[data-complement]", establishment.complemento);
  setFieldValue("[data-neighborhood]", establishment.bairro);
  setFieldValue("[data-city]", city.nome);
  setFieldValue("[data-state]", state.sigla);
  setFieldValue("[data-segment]", segment, { onlyIfEmpty: true });

  if ((establishment.situacao_cadastral || "").toLowerCase() === "ativa") {
    setFieldValue("[data-status]", "active");
  }
};

const taxIdInput = document.querySelector("[data-tax-id]");

if (taxIdInput) {
  taxIdInput.addEventListener("input", () => updateTaxIdType());
  taxIdInput.addEventListener("blur", () => updateTaxIdType());
  updateTaxIdType();
}

updateTagPickers();
initializePhoneFields();
document.querySelectorAll('input[type="email"]').forEach((field) => {
  field.autocapitalize = "none";
  applyEmailLowercase(field);
});
document.querySelectorAll("[data-registration-text]").forEach(applyRegistrationText);

const feedbackModal = document.querySelector("[data-feedback-modal]");
if (feedbackModal && window.bootstrap?.Modal) {
  window.bootstrap.Modal.getOrCreateInstance(feedbackModal).show();
}


// Use the current field value so unsaved social URLs can also be opened.
document.querySelectorAll("[data-social-field]").forEach(link => {
  const input = document.getElementById(link.dataset.socialField);
  const refresh = () => {
    try {
      const value = input.value.trim();
      if (!value) throw new Error();
      const url = new URL(/^[a-z][a-z0-9+.-]*:/i.test(value) ? value : `https://${value}`);
      if (!["https:", "http:"].includes(url.protocol)) throw new Error();
      link.href = url.href;
      link.removeAttribute("aria-disabled");
      link.removeAttribute("tabindex");
    } catch {
      link.removeAttribute("href");
      link.setAttribute("aria-disabled", "true");
      link.setAttribute("tabindex", "-1");
    }
  };
  input.addEventListener("input", refresh);
  refresh();
});
