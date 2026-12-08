import pandas as pd
from app.analyzer import analyze_dataframe


def test_detects_missing_and_duplicate_rows():
    df = pd.DataFrame({
        "name": ["A", "B", "B", "D"],
        "amount": [10, 20, 20, None],
    })
    result = analyze_dataframe(df)
    assert result["summary"]["missing_cells"] == 1
    assert result["summary"]["duplicate_rows"] == 1
    assert result["summary"]["rows_with_missing_values"] == 1


def test_anomaly_detection_skips_small_dataset():
    df = pd.DataFrame({"amount": [10, 20, 30]})
    result = analyze_dataframe(df)
    assert result["anomaly_note"] is not None
    assert result["summary"]["anomaly_rows"] == 0
