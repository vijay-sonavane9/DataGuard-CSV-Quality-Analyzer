"""Small, explainable data-quality and anomaly analysis functions."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def _json_value(value):
    """Convert pandas/numpy values into JSON-safe Python values."""
    if pd.isna(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def analyze_dataframe(dataframe: pd.DataFrame) -> dict:
    """Profile a CSV dataframe and return missing, duplicate and anomaly findings."""
    if dataframe.empty:
        raise ValueError("The CSV has no data rows.")

    df = dataframe.copy().reset_index(drop=True)
    df.columns = [str(column).strip() or f"column_{i + 1}" for i, column in enumerate(df.columns)]

    row_count, column_count = df.shape
    missing_by_column = [
        {"column": str(column), "missing": int(count)}
        for column, count in df.isna().sum().items()
        if count > 0
    ]
    missing_mask = df.isna().any(axis=1)
    duplicate_mask = df.duplicated(keep=False)
    duplicate_count = int(df.duplicated(keep="first").sum())

    # Isolation Forest works here only on numeric columns. All-null and constant
    # columns are removed because they cannot help distinguish unusual records.
    numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
    usable_numeric_columns = [
        column for column in numeric_columns
        if df[column].dropna().nunique() > 1
    ]

    anomaly_mask = pd.Series(False, index=df.index)
    anomaly_note = None
    if row_count < 20:
        anomaly_note = "Anomaly detection skipped: at least 20 data rows are recommended."
    elif not usable_numeric_columns:
        anomaly_note = "Anomaly detection skipped: no useful numeric columns were found."
    else:
        features = df[usable_numeric_columns].replace([np.inf, -np.inf], np.nan)
        model = make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            IsolationForest(n_estimators=100, contamination=0.05, random_state=42),
        )
        predictions = model.fit_predict(features)
        anomaly_mask = pd.Series(predictions == -1, index=df.index)

    flagged_rows = []
    for position in df.index:
        reasons = []
        if bool(missing_mask.loc[position]):
            reasons.append("Missing value")
        if bool(duplicate_mask.loc[position]):
            reasons.append("Duplicate row")
        if bool(anomaly_mask.loc[position]):
            reasons.append("Potential anomaly")

        if reasons:
            values = {str(column): _json_value(df.at[position, column]) for column in df.columns}
            flagged_rows.append({
                "row_number": int(position) + 2,  # CSV line number, including header
                "reasons": reasons,
                "values": values,
            })

    # Keep the API response readable for large files. Summary counts remain exact.
    flagged_rows_total = len(flagged_rows)
    flagged_rows_display = flagged_rows[:500]

    return {
        "summary": {
            "rows": int(row_count),
            "columns": int(column_count),
            "missing_cells": int(df.isna().sum().sum()),
            "rows_with_missing_values": int(missing_mask.sum()),
            "duplicate_rows": duplicate_count,
            "anomaly_rows": int(anomaly_mask.sum()),
            "flagged_rows": flagged_rows_total,
        },
        "missing_by_column": missing_by_column,
        "numeric_columns_used": [str(column) for column in usable_numeric_columns],
        "anomaly_note": anomaly_note,
        "flagged_rows": flagged_rows_display,
        "flagged_rows_truncated": flagged_rows_total > len(flagged_rows_display),
    }
