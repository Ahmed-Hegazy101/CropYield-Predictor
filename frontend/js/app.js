(() => {
  const authShell = document.querySelector("#auth-shell");
  const appShell = document.querySelector("#app-shell");
  const appNav = document.querySelector("#app-nav");
  const headerNote = document.querySelector("#header-note");
  const authGlobalStatus = document.querySelector("#auth-global-status");
  const loginForm = document.querySelector("#login-form");
  const signupForm = document.querySelector("#signup-form");
  const verifyForm = document.querySelector("#verify-form");
  const resetRequestForm = document.querySelector("#reset-request-form");
  const resetCompleteForm = document.querySelector("#reset-complete-form");
  const predictionForm = document.querySelector("#prediction-form");
  const fieldHost = document.querySelector("#input-fields");
  const submitButton = document.querySelector("#predict-button");
  const statusBox = document.querySelector("#global-status");
  const resultContent = document.querySelector("#result-content");
  const resultSubtitle = document.querySelector("#results-subtitle");
  const numberFormat = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });

  const authScreens = ["login-screen", "signup-screen", "verify-screen", "reset-screen"];
  const appViews = ["dashboard-view", "history-view", "billing-view"];
  let metadata;
  let user;
  let quota;
  let fields = [];
  let verificationEmail = "";
  let resetEmail = "";
  let selectedPaymentMethod = "card_demo";

  function setMessage(target, message, isError = false) {
    target.textContent = message;
    target.classList.toggle("error", isError);
    target.classList.toggle("success", Boolean(message) && !isError);
  }

  function setStatus(message, isError = false) {
    setMessage(statusBox, message, isError);
  }

  function showAuthScreen(id, message = "") {
    authShell.hidden = false;
    appShell.hidden = true;
    appNav.hidden = true;
    headerNote.hidden = false;
    for (const screenId of authScreens) {
      document.getElementById(screenId).hidden = screenId !== id;
    }
    setMessage(authGlobalStatus, message, Boolean(message));
  }

  function showAppView(id) {
    authShell.hidden = true;
    appShell.hidden = false;
    appNav.hidden = false;
    headerNote.hidden = true;
    for (const viewId of appViews) {
      document.getElementById(viewId).hidden = viewId !== id;
    }
    if (id === "history-view") loadHistory();
    if (id === "billing-view") loadBilling();
  }

  function showApiError(target, error, fallback) {
    const message = error instanceof TypeError
      ? "The service is unreachable. Check that the backend is running and try again."
      : (error.message || fallback);
    setMessage(target, message, true);
  }

  function createField(field, options = {}) {
    const wrapper = document.createElement("div");
    wrapper.className = "field";
    if (options.wide) wrapper.classList.add("field-wide");

    const label = document.createElement("label");
    label.htmlFor = `input-${field.key}`;
    label.textContent = field.label;
    wrapper.append(label);

    const controlWrap = document.createElement("div");
    controlWrap.className = "control-wrap";
    const control = field.type === "select"
      ? document.createElement("select")
      : document.createElement("input");
    control.id = `input-${field.key}`;
    control.name = field.key;
    control.required = true;

    if (field.type === "select") {
      for (const value of field.options || []) {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = value;
        control.append(option);
      }
    } else {
      control.type = "number";
      control.inputMode = "decimal";
      control.step = "any";
      control.min = String(field.minimum);
      control.max = String(field.maximum);
      control.classList.toggle("has-unit", Boolean(field.unit));
    }

    controlWrap.append(control);
    if (field.unit) {
      const unit = document.createElement("span");
      unit.className = "unit-chip";
      unit.textContent = field.unit;
      controlWrap.append(unit);
    }
    wrapper.append(controlWrap);
    return wrapper;
  }

  function buildPredictionForm(data) {
    metadata = data;
    const regionField = {
      key: "region",
      label: "Region",
      type: "select",
      options: data.region_options,
    };
    fields = [regionField, ...data.input_fields];
    fieldHost.replaceChildren();
    for (const field of fields) {
      fieldHost.append(createField(field, { wide: field.key === "region" }));
    }

    const regionControl = predictionForm.elements.namedItem("region");
    regionControl.addEventListener("change", fillRegionDefaults);
    fillRegionDefaults();
    submitButton.disabled = false;
  }

  function fillRegionDefaults() {
    const region = predictionForm.elements.namedItem("region").value;
    const defaults = metadata.region_defaults[region] || {};
    for (const field of fields) {
      if (field.key === "region") continue;
      const control = predictionForm.elements.namedItem(field.key);
      const value = defaults[field.key];
      if (value !== undefined && value !== null) control.value = String(value);
    }
  }

  function makeElement(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function renderResults(result) {
    resultContent.replaceChildren();
    resultSubtitle.textContent = `${result.rankings.length} model-supported crops ranked for ${result.region}.`;

    const best = makeElement("section", "top-result");
    best.setAttribute("aria-label", "Top recommended crop");
    const topHead = makeElement("div", "top-result-head");
    const identity = document.createElement("div");
    identity.append(makeElement("div", "result-kicker", "TOP RECOMMENDED CROP"));
    const winner = makeElement("div", "winner-line");
    winner.append(makeElement("span", "winner-icon", "♧"));
    winner.append(makeElement("h3", "winner-name", result.recommended_crop));
    identity.append(winner);
    topHead.append(identity);

    const yieldBlock = makeElement("div", "yield-block");
    yieldBlock.append(makeElement("div", "yield-label", "PREDICTED YIELD"));
    const yieldValue = makeElement("p", "yield-value");
    yieldValue.append(document.createTextNode(numberFormat.format(result.predicted_yield)));
    yieldValue.append(makeElement("span", "yield-unit", ` ${result.unit}`));
    yieldBlock.append(yieldValue);
    topHead.append(yieldBlock);
    best.append(topHead);

    const caption = makeElement("p", "winner-caption");
    caption.append(makeElement("span", "", "→"));
    caption.append(document.createTextNode("Highest predicted yield under this scenario using the saved model."));
    best.append(caption);
    resultContent.append(best);

    const rankingHeader = makeElement("div", "ranking-header");
    const rankingTitle = document.createElement("div");
    rankingTitle.append(makeElement("h3", "", "Crop yield comparison"));
    rankingTitle.append(makeElement("p", "", "Predicted yield per hectare"));
    rankingHeader.append(rankingTitle);
    rankingHeader.append(makeElement("span", "ranking-unit", result.unit));
    resultContent.append(rankingHeader);

    const list = makeElement("div", "ranking-list");
    list.setAttribute("role", "list");
    const maxYield = Math.max(...result.rankings.map((item) => item.predicted_yield), 1);
    result.rankings.forEach((item, index) => {
      const row = makeElement("div", "ranking-row");
      row.setAttribute("role", "listitem");
      row.append(makeElement("span", "rank-number", `#${index + 1}`));
      row.append(makeElement("span", "crop-name", item.crop));

      const track = makeElement("div", "bar-track");
      track.setAttribute("aria-label", `${Math.round((item.predicted_yield / maxYield) * 100)} percent of top predicted yield`);
      const bar = makeElement("div", "bar-fill");
      bar.style.width = `${Math.max(0, Math.min(100, (item.predicted_yield / maxYield) * 100))}%`;
      track.append(bar);
      row.append(track);

      const value = makeElement("span", "crop-yield");
      value.append(document.createTextNode(numberFormat.format(item.predicted_yield)));
      value.append(makeElement("small", "", ` ${item.unit}`));
      row.append(value);
      list.append(row);
    });
    resultContent.append(list);
  }

  function renderQuota(value) {
    quota = value;
    const box = document.querySelector("#quota-summary");
    box.replaceChildren();
    const copy = document.createElement("p");
    copy.textContent = value.plan === "pro"
      ? "Pro plan · Unlimited predictions"
      : `Free plan · ${value.used} of ${value.limit} predictions used${value.remaining === 0 ? " · limit reached" : ` · ${value.remaining} remaining`}`;
    box.append(copy);
    const button = makeElement("button", "text-button quota-upgrade", value.plan === "pro" ? "Manage subscription" : "View plans");
    button.type = "button";
    button.addEventListener("click", () => showAppView("billing-view"));
    box.append(button);
  }

  async function refreshAccount() {
    const account = await window.cropApi.me();
    user = account.user;
    renderQuota(account.quota);
    document.querySelector("#nav-user").textContent = user.full_name;
  }

  async function enterApp(account) {
    user = account.user;
    appNav.hidden = false;
    authShell.hidden = true;
    appShell.hidden = false;
    document.querySelector("#nav-user").textContent = user.full_name;
    renderQuota(account.quota);
    showAppView("dashboard-view");
    setStatus("");
    try {
      buildPredictionForm(await window.cropApi.getMetadata());
    } catch (error) {
      setStatus(error.message || "Could not load model metadata.", true);
    }
  }

  function readPayload() {
    const inputs = {};
    for (const field of metadata.input_fields) {
      const control = predictionForm.elements.namedItem(field.key);
      if (field.type === "select") {
        inputs[field.key] = control.value;
        continue;
      }
      const number = control.valueAsNumber;
      if (!Number.isFinite(number)) {
        control.setAttribute("aria-invalid", "true");
        control.focus();
        throw new Error(`Enter a valid value for ${field.label}.`);
      }
      if (number < field.minimum || number > field.maximum) {
        control.setAttribute("aria-invalid", "true");
        control.focus();
        throw new Error(`${field.label} must be between ${field.minimum} and ${field.maximum}.`);
      }
      control.removeAttribute("aria-invalid");
      inputs[field.key] = number;
    }
    return { region: predictionForm.elements.namedItem("region").value, inputs };
  }

  function renderHistory(data) {
    const host = document.querySelector("#history-list");
    host.replaceChildren();
    if (!data.items.length) {
      host.append(makeElement("div", "empty-state panel", "No predictions have been saved yet."));
      return;
    }
    for (const item of data.items) {
      const card = makeElement("article", "panel history-card");
      const heading = makeElement("div", "history-heading");
      const titleGroup = document.createElement("div");
      titleGroup.append(makeElement("h2", "", item.result.recommended_crop));
      titleGroup.append(makeElement("p", "", item.region));
      heading.append(titleGroup);
      const date = new Date(item.created_at);
      heading.append(makeElement("time", "history-date", Number.isNaN(date.valueOf()) ? item.created_at : date.toLocaleString()));
      card.append(heading);

      const summary = makeElement("p", "history-summary", `Predicted yield: ${numberFormat.format(item.result.predicted_yield)} ${item.result.unit} · ${item.result.rankings.length} crops compared`);
      card.append(summary);
      const details = document.createElement("details");
      const summaryLabel = makeElement("summary", "", "View saved inputs and ranking");
      details.append(summaryLabel);
      const inputList = makeElement("dl", "history-inputs");
      for (const [key, value] of Object.entries(item.inputs)) {
        inputList.append(makeElement("dt", "", key));
        inputList.append(makeElement("dd", "", String(value)));
      }
      details.append(inputList);
      const ranking = makeElement("ol", "history-ranking");
      for (const crop of item.result.rankings) {
        ranking.append(makeElement("li", "", `${crop.crop}: ${numberFormat.format(crop.predicted_yield)} ${crop.unit}`));
      }
      details.append(ranking);
      card.append(details);
      host.append(card);
    }
  }

  async function loadHistory() {
    const host = document.querySelector("#history-list");
    setMessage(document.querySelector("#history-status"), "");
    host.replaceChildren(makeElement("p", "loading-copy", "Loading your history…"));
    try {
      renderHistory(await window.cropApi.history());
    } catch (error) {
      host.replaceChildren();
      showApiError(document.querySelector("#history-status"), error, "Could not load prediction history.");
    }
  }

  function renderBilling(status) {
    const card = document.querySelector("#subscription-status-card");
    card.replaceChildren();
    const planName = status.plan === "pro" ? "Pro Plan" : "Free Plan";
    card.append(makeElement("div", "linked-account", `${user.email} · ${planName}`));
    const activeBox = makeElement("div", status.plan === "pro" ? "active-box" : "inactive-box");
    activeBox.append(makeElement("strong", "", status.plan === "pro" ? "Active demo subscription" : "Free plan active"));
    activeBox.append(makeElement("p", "", status.plan === "pro" ? "Unlimited model predictions are unlocked." : `The free plan includes ${quota.limit} predictions.`));
    card.append(activeBox);
    const price = makeElement("div", "renewal-box");
    price.append(makeElement("span", "", "PLAN REFERENCE"));
    price.append(makeElement("strong", "", `$${status.price_reference.amount}.00 / month`));
    price.append(makeElement("small", "", "No payment is collected in this local demo."));
    card.append(price);
    if (status.started_at) card.append(makeElement("p", "subscription-footnote", `Activated ${new Date(status.started_at).toLocaleString()} · ${status.payment_method === "mobile_wallet_demo" ? "Mobile wallet demo" : "Card demo"}`));
  }

  async function loadBilling() {
    const card = document.querySelector("#subscription-status-card");
    card.replaceChildren(makeElement("p", "loading-copy", "Loading subscription…"));
    try {
      const [status, account] = await Promise.all([window.cropApi.billingStatus(), window.cropApi.me()]);
      user = account.user;
      renderQuota(account.quota);
      renderBilling(status);
      document.querySelector("#upgrade-button").disabled = status.plan === "pro";
      document.querySelector("#upgrade-button").querySelector("span").textContent = status.plan === "pro" ? "Pro access active" : "Activate demo Pro";
    } catch (error) {
      card.replaceChildren();
      showApiError(document.querySelector("#billing-status"), error, "Could not load subscription status.");
    }
  }

  async function initializeApp() {
    try {
      const account = await window.cropApi.me();
      await enterApp(account);
    } catch {
      showAuthScreen("login-screen");
    }
  }

  for (const button of document.querySelectorAll("[data-show-screen]")) {
    button.addEventListener("click", () => showAuthScreen(button.dataset.showScreen));
  }
  for (const button of document.querySelectorAll("[data-view-link]")) {
    button.addEventListener("click", () => showAppView(button.dataset.viewLink));
  }

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(loginForm);
    const button = loginForm.querySelector("button[type='submit']");
    button.disabled = true;
    setMessage(document.querySelector("#login-status"), "");
    try {
      const account = await window.cropApi.login({ email: form.get("email"), password: form.get("password") });
      await enterApp(account);
    } catch (error) {
      showApiError(document.querySelector("#login-status"), error, "Could not sign in.");
    } finally {
      button.disabled = false;
    }
  });

  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(signupForm);
    const button = signupForm.querySelector("button[type='submit']");
    button.disabled = true;
    setMessage(document.querySelector("#signup-status"), "");
    try {
      const result = await window.cropApi.signup({
        full_name: form.get("full_name"),
        email: form.get("email"),
        password: form.get("password"),
        confirm_password: form.get("confirm_password"),
        terms_accepted: form.get("terms_accepted") === "on",
      });
      verificationEmail = result.email;
      sessionStorage.setItem("verificationEmail", verificationEmail);
      document.querySelector("#verification-email").textContent = verificationEmail;
      verifyForm.elements.namedItem("code").value = "";
      showAuthScreen("verify-screen");
    } catch (error) {
      showApiError(document.querySelector("#signup-status"), error, "Could not create your account.");
    } finally {
      button.disabled = false;
    }
  });

  verifyForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const code = verifyForm.elements.namedItem("code").value.trim();
    const button = verifyForm.querySelector("button[type='submit']");
    button.disabled = true;
    setMessage(document.querySelector("#verify-status"), "");
    try {
      const account = await window.cropApi.verifyEmail({ email: verificationEmail, code });
      sessionStorage.removeItem("verificationEmail");
      await enterApp(account);
    } catch (error) {
      showApiError(document.querySelector("#verify-status"), error, "Could not verify your email.");
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("#resend-code").addEventListener("click", async () => {
    try {
      const result = await window.cropApi.resendVerification({ email: verificationEmail });
      setMessage(document.querySelector("#verify-status"), result.message);
    } catch (error) {
      showApiError(document.querySelector("#verify-status"), error, "Could not resend the code.");
    }
  });

  resetRequestForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    resetEmail = resetRequestForm.elements.namedItem("email").value;
    try {
      const result = await window.cropApi.requestPasswordReset({ email: resetEmail });
      resetCompleteForm.hidden = false;
      setMessage(document.querySelector("#reset-status"), result.message);
    } catch (error) {
      showApiError(document.querySelector("#reset-status"), error, "Could not request a reset code.");
    }
  });

  resetCompleteForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const result = await window.cropApi.resetPassword({
        email: resetEmail,
        code: resetCompleteForm.elements.namedItem("reset-code").value,
        new_password: resetCompleteForm.elements.namedItem("new-password").value,
      });
      setMessage(document.querySelector("#reset-status"), result.message);
      resetCompleteForm.reset();
    } catch (error) {
      showApiError(document.querySelector("#reset-status"), error, "Could not update the password.");
    }
  });

  document.querySelector("#logout-button").addEventListener("click", async () => {
    try { await window.cropApi.logout(); } catch { /* The server may already have expired the session. */ }
    user = undefined;
    quota = undefined;
    predictionForm.reset();
    showAuthScreen("login-screen", "You have been signed out.");
  });

  predictionForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submitButton.disabled) return;
    setStatus("");
    let payload;
    try {
      payload = readPayload();
    } catch (error) {
      setStatus(error.message, true);
      return;
    }
    submitButton.disabled = true;
    submitButton.querySelector("span").textContent = "Predicting…";
    try {
      const result = await window.cropApi.predict(payload);
      renderResults(result);
      setStatus("");
      await refreshAccount();
    } catch (error) {
      if (error.code === "upgrade_required") {
        setMessage(document.querySelector("#billing-status"), error.message, true);
        showAppView("billing-view");
      } else {
        showApiError(statusBox, error, "The prediction could not be completed.");
      }
    } finally {
      submitButton.disabled = false;
      submitButton.querySelector("span").textContent = "Predict & compare crops";
    }
  });

  for (const eventName of ["input", "change"]) {
    predictionForm.addEventListener(eventName, (event) => {
      if (event.target.matches("input, select")) event.target.removeAttribute("aria-invalid");
    });
  }

  for (const option of document.querySelectorAll("[data-payment-method]")) {
    option.addEventListener("click", () => {
      selectedPaymentMethod = option.dataset.paymentMethod;
      for (const item of document.querySelectorAll("[data-payment-method]")) {
        const selected = item === option;
        item.classList.toggle("selected", selected);
        item.setAttribute("aria-pressed", String(selected));
      }
    });
  }

  document.querySelector("#upgrade-button").addEventListener("click", async () => {
    const button = document.querySelector("#upgrade-button");
    button.disabled = true;
    try {
      const status = await window.cropApi.demoUpgrade(selectedPaymentMethod);
      setMessage(document.querySelector("#billing-status"), "Demo Pro activated. No payment was collected.");
      renderBilling(status);
      await refreshAccount();
      button.querySelector("span").textContent = "Pro access active";
    } catch (error) {
      showApiError(document.querySelector("#billing-status"), error, "Could not activate demo plan.");
      button.disabled = false;
    }
  });

  initializeApp();
})();
