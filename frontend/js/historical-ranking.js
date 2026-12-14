/* Displays benchmark context for the backend's percentage-improvement ranking. */
(() => {
  const resultsHost = document.querySelector("#result-content");
  if (!resultsHost || !window.cropApi?.predict) return;

  let latestResult = null;
  let decoratedResult = null;
  const originalPredict = window.cropApi.predict.bind(window.cropApi);
  window.cropApi.predict = (payload) => originalPredict(payload).then((result) => {
    latestResult = result;
    decoratedResult = null;
    return result;
  });

  const format = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
  const signed = (value) => `${value > 0 ? "+" : ""}${format.format(value)}`;

  function decorateResults() {
    if (!latestResult || decoratedResult === latestResult) return;
    const rows = resultsHost.querySelectorAll(".ranking-row");
    if (rows.length !== latestResult.rankings.length) return;
    decoratedResult = latestResult;

    const resultsTitle = document.querySelector("#results-title");
    if (resultsTitle) resultsTitle.textContent = "Crop performance vs historical mean";
    const subtitle = document.querySelector("#results-subtitle");
    if (subtitle) {
      subtitle.textContent = `${latestResult.total_crops} crops ranked by percentage improvement over each crop's own historical mean.`;
    }

    const heading = resultsHost.querySelector(".ranking-header h3");
    const description = resultsHost.querySelector(".ranking-header p");
    if (heading) heading.textContent = "Historical yield comparison";
    if (description) description.textContent = "Predicted yield, ranked by improvement vs own historical mean";

    latestResult.rankings.forEach((crop, index) => {
      const row = rows[index];
      const name = row?.querySelector(".crop-name");
      if (!name) return;
      row.querySelectorAll(".decision-meta").forEach((node) => node.remove());

      const details = [];
      if (crop.historical_mean_yield !== null && crop.historical_mean_yield !== undefined) {
        details.push(`Historical mean: ${format.format(crop.historical_mean_yield)} ${crop.unit}`);
        if (crop.difference_from_historical_mean !== null && crop.difference_from_historical_mean !== undefined) {
          details.push(`Difference: ${signed(crop.difference_from_historical_mean)} ${crop.unit}`);
        }
        if (crop.difference_vs_historical_mean_pct !== null && crop.difference_vs_historical_mean_pct !== undefined) {
          details.push(`Change: ${signed(crop.difference_vs_historical_mean_pct)}%`);
        }
        if (crop.historical_years) details.push(`${crop.historical_years} historical years`);
        if (crop.benchmark_source) details.push(crop.benchmark_source);
      } else {
        details.push("No historical yield record for this crop in the selected region; ranked last.");
      }

      const meta = document.createElement("small");
      meta.className = "decision-meta";
      meta.textContent = details.join(" · ");
      name.insertAdjacentElement("afterend", meta);
      row.classList.toggle("benchmark-positive", Number(crop.difference_vs_historical_mean_pct) > 0);
      row.classList.toggle("benchmark-negative", Number(crop.difference_vs_historical_mean_pct) < 0);
    });

    const caption = resultsHost.querySelector(".winner-caption");
    if (caption) caption.textContent = latestResult.ranking_note ||
      "Ranked by percentage improvement over each crop's own historical mean.";
  }

  const observer = new MutationObserver(decorateResults);
  observer.observe(resultsHost, { childList: true, subtree: true });
  decorateResults();
})();
