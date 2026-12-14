/* Enhances the existing dependency-free frontend without replacing app.js. */
(() => {
  const form = document.querySelector("#prediction-form");
  const resultsHost = document.querySelector("#result-content");
  if (!form || !window.cropApi || typeof window.cropApi.predict !== "function") return;

  const style = document.createElement("style");
  style.textContent = `
    .decision-filters{margin:1rem 0;padding:1rem;border:1px solid #dce7dd;border-radius:14px;background:#f8fbf8}
    .decision-filters h3{margin:0 0 .25rem;font-size:1rem;color:#203a2a}
    .decision-filters p{margin:.15rem 0 .8rem;color:#657568;font-size:.82rem}
    .decision-filter-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.75rem}
    .decision-filter-field{display:flex;flex-direction:column;gap:.3rem;font-size:.82rem;color:#385342}
    .decision-filter-field input,.decision-filter-field select{width:100%;min-height:38px;border:1px solid #cad8cc;border-radius:8px;padding:.45rem .6rem;background:#fff;color:#203a2a}
    .decision-filter-check{display:flex;align-items:center;gap:.55rem;margin:.65rem 0;color:#385342;font-size:.86rem}
    .decision-filter-check input{width:16px;height:16px}
    .decision-meta{display:block;margin-top:.25rem;color:#64766a;font-size:.73rem;line-height:1.45;white-space:normal}
    .decision-filter-notice{padding:.7rem .9rem;margin:.75rem 0;border-radius:9px;background:#fff4dc;color:#795518;font-size:.85rem}
    @media(max-width:640px){.decision-filter-grid{grid-template-columns:1fr}}
  `;
  document.head.append(style);

  const panel = document.createElement("section");
  panel.className = "decision-filters";
  panel.innerHTML = `
    <h3>Crop decision filters</h3>
    <p>Filters use the benchmark and optional India-specific data available on the server.</p>
    <label class="decision-filter-check"><input type="checkbox" id="filter-above-mean"> Show crops above their historical mean only</label>
    <div class="decision-filter-grid">
      <label class="decision-filter-field">Minimum predicted yield (kg/ha)
        <input id="filter-min-yield" type="number" min="0" step="any" placeholder="No minimum">
      </label>
      <label class="decision-filter-field">Minimum estimated net return (INR/ha)
        <input id="filter-min-profit" type="number" step="any" placeholder="Requires price + cost data">
      </label>
      <label class="decision-filter-field">Maximum total water requirement (mm)
        <input id="filter-max-water" type="number" min="0" step="any" placeholder="Requires water data">
      </label>
      <label class="decision-filter-field">Sort results by
        <select id="filter-sort-by">
          <option value="predicted_yield">Predicted yield</option>
          <option value="profit">Estimated net return</option>
          <option value="water_productivity">Water productivity</option>
        </select>
      </label>
    </div>`;
  const rangeNote = form.querySelector(".range-note");
  if (rangeNote) rangeNote.insertAdjacentElement("afterend", panel);
  else form.insertBefore(panel, form.querySelector("button[type='submit']"));

  const numberOrNull = (id) => {
    const raw = document.getElementById(id)?.value;
    if (raw === undefined || raw === "") return null;
    const value = Number(raw);
    return Number.isFinite(value) ? value : null;
  };

  function readFilters() {
    return {
      above_historical_mean_only: Boolean(document.querySelector("#filter-above-mean")?.checked),
      min_predicted_yield: numberOrNull("filter-min-yield"),
      min_profit_inr_ha: numberOrNull("filter-min-profit"),
      max_total_water_mm: numberOrNull("filter-max-water"),
      sort_by: document.querySelector("#filter-sort-by")?.value || "predicted_yield",
    };
  }

  let latestResult = null;
  let lastDecoratedResult = null;
  const originalPredict = window.cropApi.predict.bind(window.cropApi);
  window.cropApi.predict = (payload) => originalPredict({ ...payload, filters: readFilters() }).then((result) => {
    latestResult = result;
    return result;
  });

  const format = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
  function decorateResults() {
    if (!latestResult || !resultsHost || latestResult === lastDecoratedResult) return;
    lastDecoratedResult = latestResult;
    resultsHost.querySelectorAll(".decision-filter-notice").forEach((node) => node.remove());
    if (latestResult.no_filter_matches) {
      const notice = document.createElement("p");
      notice.className = "decision-filter-notice";
      notice.textContent = "No crops matched all selected filters. The unfiltered ranking is shown below for reference.";
      resultsHost.prepend(notice);
    }

    const rows = resultsHost.querySelectorAll(".ranking-row");
    latestResult.rankings.forEach((crop, index) => {
      const row = rows[index];
      if (!row || row.querySelector(".decision-meta")) return;
      const name = row.querySelector(".crop-name");
      if (!name) return;
      const details = [];
      if (crop.historical_mean_yield !== null && crop.historical_mean_yield !== undefined) {
        const pct = crop.difference_vs_historical_mean_pct;
        const pctText = Number.isFinite(pct) ? ` (${pct >= 0 ? "+" : ""}${format.format(pct)}%)` : "";
        details.push(`Historical mean: ${format.format(crop.historical_mean_yield)} kg/ha${pctText}`);
        if (crop.benchmark_source) details.push(crop.benchmark_source);
      } else {
        details.push("Historical benchmark unavailable");
      }
      if (crop.estimated_net_return_inr_per_ha !== null && crop.estimated_net_return_inr_per_ha !== undefined) {
        details.push(`Estimated net return: ${format.format(crop.estimated_net_return_inr_per_ha)} INR/ha`);
      }
      if (crop.water_productivity_kg_ha_mm !== null && crop.water_productivity_kg_ha_mm !== undefined) {
        details.push(`Water productivity: ${format.format(crop.water_productivity_kg_ha_mm)} kg/ha/mm`);
      }
      const meta = document.createElement("small");
      meta.className = "decision-meta";
      meta.textContent = details.join(" · ");
      name.insertAdjacentElement("afterend", meta);
    });

    const caption = resultsHost.querySelector(".winner-caption");
    const first = latestResult.rankings[0];
    const sortBy = latestResult.filters_applied?.sort_by || "predicted_yield";
    if (caption) {
      const lead = sortBy === "profit"
        ? "Top crop by estimated net return using the available matched price and cost records."
        : sortBy === "water_productivity"
          ? "Top crop by yield per unit of total water requirement using the available water reference."
          : "Highest predicted yield under this scenario using the saved model.";
      caption.textContent = lead;
      if (first && first.historical_mean_yield !== null && first.historical_mean_yield !== undefined) {
        caption.append(document.createTextNode(` Historical comparison: ${first.yield_benchmark_status || "benchmark available"}.`));
      }
    }
  }

  const observer = new MutationObserver(() => decorateResults());
  observer.observe(resultsHost, { childList: true, subtree: true });
})();
