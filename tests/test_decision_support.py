from backend.app.services.decision_support import DecisionSupportData


def build_support():
    return DecisionSupportData(
        benchmark_records=[
            {"Region": "Adilabad, Telangana", "Crop": "Crop A",
             "Historical Mean Yield (kg/ha)": 1000,
             "Historical Median Yield (kg/ha)": 950,
             "Historical Std (kg/ha)": 100,
             "Historical Q25 (kg/ha)": 900,
             "Historical Q75 (kg/ha)": 1100,
             "Historical Years": 8,
             "Benchmark Source": "Same Region-Crop recent window",
             "Benchmark Start Year": 2010, "Benchmark End Year": 2017},
            {"Region": "Adilabad, Telangana", "Crop": "Crop B",
             "Historical Mean Yield (kg/ha)": 5000,
             "Historical Median Yield (kg/ha)": 4900,
             "Historical Std (kg/ha)": 500,
             "Historical Q25 (kg/ha)": 4600,
             "Historical Q75 (kg/ha)": 5400,
             "Historical Years": 8,
             "Benchmark Source": "Same Region-Crop recent window",
             "Benchmark Start Year": 2010, "Benchmark End Year": 2017},
        ],
        history_lookup={},
        crop_names=["Crop A", "Crop B", "Crop C"],
        latest_historical_year=2017,
    )


def test_rank_by_relative_improvement_not_raw_yield():
    result = build_support().enrich_and_rank("Adilabad, Telangana", [
        {"crop": "Crop A", "predicted_yield": 1200, "unit": "kg/ha"},  # +20%
        {"crop": "Crop B", "predicted_yield": 5500, "unit": "kg/ha"},  # +10%
    ])
    assert result["rankings"][0]["crop"] == "Crop A"
    assert result["rankings"][0]["difference_vs_historical_mean_pct"] == 20
    assert result["rankings"][1]["difference_vs_historical_mean_pct"] == 10
    assert result["recommended_crop"] == "Crop A"
    assert result["ranking_basis"] == "relative_improvement_vs_same_region_crop_historical_mean_pct"


def test_show_negative_and_positive_crops_but_sort_highest_improvement_first():
    result = build_support().enrich_and_rank("Adilabad, Telangana", [
        {"crop": "Crop B", "predicted_yield": 4500, "unit": "kg/ha"},  # -10%
        {"crop": "Crop A", "predicted_yield": 1050, "unit": "kg/ha"},  # +5%
    ])
    assert [r["crop"] for r in result["rankings"]] == ["Crop A", "Crop B"]
    assert result["rankings"][1]["above_historical_mean"] is False


def test_crop_without_local_benchmark_is_placed_last():
    result = build_support().enrich_and_rank("Adilabad, Telangana", [
        {"crop": "Crop C", "predicted_yield": 99999, "unit": "kg/ha"},
        {"crop": "Crop A", "predicted_yield": 1100, "unit": "kg/ha"},
    ])
    assert [r["crop"] for r in result["rankings"]] == ["Crop A", "Crop C"]
    assert result["rankings"][1]["historical_mean_yield"] is None


def test_legacy_artifact_uses_same_region_crop_history_mean():
    support = DecisionSupportData(
        benchmark_records=[],
        history_lookup={("Adilabad, Telangana", "Crop A"): {
            "RC_HistMean": 1000, "RC_HistStd": 100, "RC_HistCount": 6
        }},
        crop_names=["Crop A"],
        latest_historical_year=2017,
    )
    result = support.enrich_and_rank("Adilabad, Telangana", [
        {"crop": "Crop A", "predicted_yield": 1250, "unit": "kg/ha"}
    ])
    assert result["rankings"][0]["difference_vs_historical_mean_pct"] == 25
    assert "legacy artifact" in result["rankings"][0]["benchmark_source"]


def test_if_no_local_benchmarks_fallback_to_predicted_yield_and_explain():
    support = DecisionSupportData(
        benchmark_records=[], history_lookup={}, crop_names=["Crop A", "Crop B"],
        latest_historical_year=2017,
    )
    result = support.enrich_and_rank("Adilabad, Telangana", [
        {"crop": "Crop A", "predicted_yield": 100, "unit": "kg/ha"},
        {"crop": "Crop B", "predicted_yield": 200, "unit": "kg/ha"},
    ])
    assert result["recommended_crop"] == "Crop B"
    assert result["ranking_basis"] == "predicted_yield_fallback_no_local_benchmark"
    assert "No same-region" in result["ranking_note"]
