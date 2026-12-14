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
  const addScenarioButton = document.querySelector("#add-scenario-button");
  const compareScenariosButton = document.querySelector("#compare-scenarios-button");
  const scenarioList = document.querySelector("#scenario-list");
  const statusBox = document.querySelector("#global-status");
  const resultContent = document.querySelector("#result-content");
  const resultSubtitle = document.querySelector("#results-subtitle");
  const numberFormat = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });

  const authScreens = ["login-screen", "signup-screen", "verify-screen", "reset-screen"];
  const appViews = ["dashboard-view", "history-view"];
  let metadata;
  let user;
  let fields = [];
  let verificationEmail = "";
  let resetEmail = "";
  let comparisonScenarios = [];
  let activeResultMode = "";
  let comparisonInProgress = false;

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
    renderScenarioList();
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
    activeResultMode = "single";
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

  function renderScenarioList() {
    scenarioList.replaceChildren();
    comparisonScenarios.forEach((scenario, index) => {
      const card = makeElement("article", "scenario-card");
      const heading = makeElement("div", "scenario-card-heading");
      const identity = document.createElement("div");
      identity.append(makeElement("strong", "", `Scenario ${index + 1}`));
      identity.append(makeElement("span", "", `${scenario.region} · ${scenario.inputs.soil_type}`));
      heading.append(identity);

      const removeButton = makeElement("button", "text-button scenario-remove", "Remove");
      removeButton.type = "button";
      removeButton.dataset.removeScenario = String(index);
      removeButton.setAttribute("aria-label", `Remove scenario ${index + 1}`);
      heading.append(removeButton);
      card.append(heading);

      const details = document.createElement("details");
      details.append(makeElement("summary", "", "View saved conditions"));
      const values = makeElement("dl", "scenario-inputs");
      for (const field of fields) {
        if (field.key === "region") continue;
        values.append(makeElement("dt", "", field.label));
        values.append(makeElement("dd", "", String(scenario.inputs[field.key])));
      }
      details.append(values);
      card.append(details);
      scenarioList.append(card);
    });

    compareScenariosButton.disabled = comparisonScenarios.length < 2 || comparisonInProgress;
    compareScenariosButton.textContent = comparisonInProgress
      ? "Comparing scenarios…"
      : `Compare ${comparisonScenarios.length} scenarios`;
    addScenarioButton.disabled = comparisonScenarios.length >= 4 || comparisonInProgress || !metadata;
    addScenarioButton.textContent = comparisonScenarios.length >= 4
      ? "Maximum of 4 scenarios"
      : "Add current conditions";
  }

  function clearComparisonResults() {
    if (activeResultMode !== "comparison") return;
    activeResultMode = "";
    resultSubtitle.textContent = "Run a prediction to see the model ranking.";
    resultContent.replaceChildren();
    const empty = makeElement("div", "empty-state");
    empty.append(makeElement("span", "empty-mark", "↗"));
    empty.append(makeElement("h3", "", "Your crop comparison will appear here"));
    empty.append(makeElement("p", "", "Save at least two sets of conditions, then compare their model estimates."));
    resultContent.append(empty);
  }

  function renderScenarioComparison(scenarios, results) {
    activeResultMode = "comparison";
    resultContent.replaceChildren();
    resultSubtitle.textContent = `Predicted crop yields across ${scenarios.length} field-condition scenarios.`;

    const summaries = makeElement("div", "scenario-results-grid");
    results.forEach((result, index) => {
      const card = makeElement("article", "scenario-result-card");
      card.append(makeElement("p", "result-kicker", `SCENARIO ${index + 1} · ${result.region}`));
      card.append(makeElement("h3", "", result.recommended_crop));
      const yieldValue = makeElement("p", "scenario-result-yield");
      yieldValue.append(document.createTextNode(numberFormat.format(result.predicted_yield)));
      yieldValue.append(makeElement("small", "", ` ${result.unit}`));
      card.append(yieldValue);
      card.append(makeElement("p", "scenario-result-caption", `Top predicted crop · ${scenarios[index].inputs.soil_type}`));
      summaries.append(card);
    });
    resultContent.append(summaries);

    const rankingHeader = makeElement("div", "ranking-header scenario-table-heading");
    const rankingTitle = document.createElement("div");
    rankingTitle.append(makeElement("h3", "", "Crop yields by scenario"));
    rankingTitle.append(makeElement("p", "", "The highest estimate for each crop is highlighted."));
    rankingHeader.append(rankingTitle);
    rankingHeader.append(makeElement("span", "ranking-unit", results[0].unit));
    resultContent.append(rankingHeader);

    const tableWrap = makeElement("div", "comparison-table-wrap");
    tableWrap.tabIndex = 0;
    tableWrap.setAttribute("role", "region");
    tableWrap.setAttribute("aria-label", "Crop yield comparison by scenario");
    const table = makeElement("table", "comparison-table");
    const caption = document.createElement("caption");
    caption.textContent = `Predicted crop yield in ${results[0].unit}`;
    table.append(caption);

    const head = document.createElement("thead");
    const headerRow = document.createElement("tr");
    const cropHeading = makeElement("th", "", "Crop");
    cropHeading.scope = "col";
    headerRow.append(cropHeading);
    results.forEach((result, index) => {
      const heading = makeElement("th", "", `Scenario ${index + 1}`);
      heading.scope = "col";
      heading.append(makeElement("small", "", result.region));
      headerRow.append(heading);
    });
    head.append(headerRow);
    table.append(head);

    const rankingsByCrop = results.map((result) => new Map(
      result.rankings.map((item) => [item.crop, item]),
    ));
    const body = document.createElement("tbody");
    for (const crop of results[0].rankings) {
      const row = document.createElement("tr");
      const cropName = makeElement("th", "", crop.crop);
      cropName.scope = "row";
      row.append(cropName);
      const values = rankingsByCrop.map((ranking) => ranking.get(crop.crop)?.predicted_yield);
      const maximum = Math.max(...values.filter(Number.isFinite));
      values.forEach((value, index) => {
        const cell = makeElement("td", Number.isFinite(value) && value === maximum ? "comparison-best" : "");
        cell.textContent = Number.isFinite(value) ? numberFormat.format(value) : "—";
        cell.setAttribute("aria-label", Number.isFinite(value)
          ? `${numberFormat.format(value)} ${results[index].unit}${value === maximum ? ", highest for this crop" : ""}`
          : "No estimate available");
        row.append(cell);
      });
      body.append(row);
    }
    table.append(body);
    tableWrap.append(table);
    resultContent.append(tableWrap);
  }

  function renderQuota() {
    const box = document.querySelector("#quota-summary");
    box.replaceChildren();
    box.append(makeElement("p", "", "Unlimited predictions available"));
  }

  async function refreshAccount() {
    const account = await window.cropApi.me();
    user = account.user;
    renderQuota();
    document.querySelector("#nav-user").textContent = user.full_name;
  }

  async function enterApp(account) {
    user = account.user;
    appNav.hidden = false;
    authShell.hidden = true;
    appShell.hidden = false;
    document.querySelector("#nav-user").textContent = user.full_name;
    renderQuota();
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
    comparisonScenarios = [];
    clearComparisonResults();
    renderScenarioList();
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
      showApiError(statusBox, error, "The prediction could not be completed.");
    } finally {
      submitButton.disabled = false;
      submitButton.querySelector("span").textContent = "Predict & compare crops";
    }
  });

  addScenarioButton.addEventListener("click", () => {
    setStatus("");
    let payload;
    try {
      payload = readPayload();
    } catch (error) {
      setStatus(error.message, true);
      return;
    }

    const isDuplicate = comparisonScenarios.some((scenario) => (
      scenario.region === payload.region
      && fields.every((field) => field.key === "region"
        || scenario.inputs[field.key] === payload.inputs[field.key])
    ));
    if (isDuplicate) {
      setStatus("These conditions are already in your comparison. Change at least one field before adding them again.", true);
      return;
    }
    if (comparisonScenarios.length >= 4) {
      setStatus("Remove a scenario before adding another. Comparisons are limited to four scenarios.", true);
      return;
    }

    comparisonScenarios.push({
      region: payload.region,
      inputs: { ...payload.inputs },
    });
    clearComparisonResults();
    renderScenarioList();
    setStatus(comparisonScenarios.length === 1
      ? "Scenario 1 saved. Adjust the field conditions and add another scenario to compare."
      : `Scenario ${comparisonScenarios.length} saved. Compare when you are ready.`);
  });

  scenarioList.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-scenario]");
    if (!button || comparisonInProgress) return;
    comparisonScenarios.splice(Number(button.dataset.removeScenario), 1);
    clearComparisonResults();
    renderScenarioList();
    setStatus("");
  });

  compareScenariosButton.addEventListener("click", async () => {
    if (comparisonScenarios.length < 2 || comparisonInProgress) return;
    comparisonInProgress = true;
    renderScenarioList();
    setStatus("");
    const results = [];
    try {
      for (const [index, scenario] of comparisonScenarios.entries()) {
        setStatus(`Predicting scenario ${index + 1} of ${comparisonScenarios.length}…`);
        try {
          results.push(await window.cropApi.predict(scenario));
        } catch (error) {
          const message = error instanceof TypeError
            ? "The service is unreachable. Check that the backend is running and try again."
            : (error.message || "The prediction could not be completed.");
          throw new Error(`Scenario ${index + 1} failed: ${message} Predictions completed earlier in this comparison may already be saved to your history.`);
        }
      }
      renderScenarioComparison(comparisonScenarios, results);
      setStatus("");
    } catch (error) {
      setStatus(error.message || "The scenario comparison could not be completed.", true);
    } finally {
      comparisonInProgress = false;
      renderScenarioList();
    }
  });

  for (const eventName of ["input", "change"]) {
    predictionForm.addEventListener(eventName, (event) => {
      if (event.target.matches("input, select")) event.target.removeAttribute("aria-invalid");
    });
  }

  initializeApp();
})();
