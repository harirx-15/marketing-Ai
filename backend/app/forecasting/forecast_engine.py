from __future__ import annotations

from typing import Any
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from statsmodels.tsa.holtwinters import ExponentialSmoothing, Holt, SimpleExpSmoothing

from app.services.data_quality import _to_numeric_clean

warnings.filterwarnings("ignore")


def inspect_forecast_eligibility(df: pd.DataFrame, columns: list[Any]) -> dict[str, Any]:
    date_cols = [c.column_name for c in columns if c.inferred_role == "date" and c.column_name in df.columns]
    numeric_cols = [
        {
            "column_name": c.column_name,
            "mapped_metric": c.mapped_metric,
            "label": c.mapped_metric.replace("_", " ").title() if c.mapped_metric else c.column_name,
        }
        for c in columns
        if c.inferred_role == "numeric" and c.column_name in df.columns
    ]

    if not date_cols:
        return {
            "eligible": False,
            "reason": "No date/timestamp column was detected in this dataset. Time-series forecasting requires a date column.",
            "date_columns": [],
            "target_metrics": numeric_cols,
            "detected_frequency": None,
            "observation_count": 0,
        }

    primary_date = date_cols[0]
    parsed = pd.to_datetime(df[primary_date], errors="coerce", format="mixed").dropna().sort_values()
    unique_dates = parsed.dt.normalize().nunique()
    freq, freq_label = _infer_frequency(parsed)

    if unique_dates < 7:
        return {
            "eligible": False,
            "reason": f"Only {unique_dates} unique date period(s) found in '{primary_date}'. At least 7 historical periods are required.",
            "date_columns": date_cols,
            "target_metrics": numeric_cols,
            "detected_frequency": freq_label,
            "observation_count": int(unique_dates),
        }

    if not numeric_cols:
        return {
            "eligible": False,
            "reason": "No numerical metric columns found to forecast.",
            "date_columns": date_cols,
            "target_metrics": [],
            "detected_frequency": freq_label,
            "observation_count": int(unique_dates),
        }

    return {
        "eligible": True,
        "reason": f"Ready for time-series forecasting using '{primary_date}' ({unique_dates} unique {freq_label.lower()} periods).",
        "date_columns": date_cols,
        "target_metrics": numeric_cols,
        "detected_frequency": freq_label,
        "observation_count": int(unique_dates),
    }


def _infer_frequency(dates: pd.Series) -> tuple[str, str]:
    uniq = dates.dt.normalize().drop_duplicates().sort_values()
    if len(uniq) < 2:
        return "D", "Daily"
    diffs = uniq.diff().dropna().dt.days
    median_gap = float(diffs.median()) if not diffs.empty else 1.0
    if median_gap <= 2:
        return "D", "Daily"
    if median_gap <= 10:
        return "W", "Weekly"
    return "MS", "Monthly"


def run_forecast(
    df: pd.DataFrame,
    date_column: str,
    target_column: str,
    horizon_days: int = 30,
) -> dict[str, Any]:
    if date_column not in df.columns:
        raise ValueError(f"Date column '{date_column}' not found.")
    if target_column not in df.columns:
        raise ValueError(f"Target metric column '{target_column}' not found.")

    work = pd.DataFrame(
        {
            "ds": pd.to_datetime(df[date_column], errors="coerce", format="mixed"),
            "y": _to_numeric_clean(df[target_column]),
        }
    ).dropna(subset=["ds"])

    if work.empty:
        raise ValueError("No valid dated observations remain after parsing dates.")

    work["y"] = work["y"].fillna(0.0)
    work = work.sort_values("ds")

    freq_code, freq_label = _infer_frequency(work["ds"])
    # Aggregate duplicate timestamps by period sum
    if freq_code == "D":
        work["period"] = work["ds"].dt.normalize()
        steps = horizon_days
    elif freq_code == "W":
        work["period"] = work["ds"].dt.to_period("W").dt.start_time
        steps = max(1, round(horizon_days / 7))
    else:
        work["period"] = work["ds"].dt.to_period("M").dt.start_time
        steps = max(1, round(horizon_days / 30))

    grouped = work.groupby("period", as_index=False)["y"].sum().sort_values("period")
    full_idx = pd.date_range(grouped["period"].min(), grouped["period"].max(), freq=freq_code)
    raw_len = len(grouped)
    series = grouped.set_index("period")["y"].reindex(full_idx)
    missing_periods = int(series.isna().sum())

    notes_parts: list[str] = [f"Detected {freq_label.lower()} time frequency across {raw_len} observed period(s)."]
    if missing_periods > 0:
        # Interpolate interior gaps linearly to keep time-series continuous without inventing spikes
        series = series.interpolate(method="linear").bfill().ffill()
        notes_parts.append(
            f"{missing_periods} missing {freq_label.lower()} period(s) were linearly interpolated so models stay chronologically continuous."
        )

    values = series.values.astype(float)
    dates = series.index

    if len(values) < 7:
        raise ValueError(f"Only {len(values)} periods available. At least 7 periods are required for forecasting.")

    # Constant value safeguard
    if float(np.std(values)) < 1e-9:
        const_val = float(values[-1])
        future_dates = pd.date_range(dates[-1], periods=steps + 1, freq=freq_code)[1:]
        points = [
            {"date": d.strftime("%Y-%m-%d"), "actual": round(float(v), 2), "predicted": None, "lower": None, "upper": None}
            for d, v in zip(dates, values)
        ] + [
            {"date": d.strftime("%Y-%m-%d"), "actual": None, "predicted": round(const_val, 2), "lower": round(const_val, 2), "upper": round(const_val, 2)}
            for d in future_dates
        ]
        notes_parts.append("Historical values are constant; returning a flat baseline without claiming trend dynamics.")
        return {
            "status": "constant_baseline",
            "frequency": freq_label,
            "steps_forecasted": steps,
            "best_model": "Naive Baseline",
            "eligibility_notes": " ".join(notes_parts),
            "model_comparisons": [
                {"model_name": "Naive Baseline", "mae": 0.0, "rmse": 0.0, "mape": 0.0, "is_best": True, "notes": "Constant historical series"}
            ],
            "forecast_points": points,
            "explanation": f"The metric '{target_column}' stayed constant at {const_val:,.2f} across all {len(values)} historical periods. A flat baseline projection is shown.",
            "recommendations": ["Verify data collection for this metric before making trend-based budget changes."],
        }

    # Chronological train/test split
    test_size = min(max(3, int(len(values) * 0.2)), 14)
    if len(values) - test_size < 5:
        test_size = max(2, len(values) - 5)
    train = values[:-test_size]
    test = values[-test_size:]

    candidates: list[dict[str, Any]] = []
    model_runners = [
        ("Naive Baseline", _fit_predict_naive),
        ("Moving Average", _fit_predict_ma),
        ("Exponential Smoothing", _fit_predict_ses),
        ("Holt Linear Trend", _fit_predict_holt),
        ("Linear Regression", _fit_predict_linear),
    ]
    seasonal_period = 7 if freq_code == "D" else (4 if freq_code == "W" else 12)
    if len(train) >= seasonal_period * 2:
        model_runners.append(("Holt-Winters Seasonal", lambda tr, h: _fit_predict_hw(tr, h, seasonal_period)))

    for name, fn in model_runners:
        try:
            preds_test, _ = fn(train, len(test))
            preds_test = np.maximum(0.0, np.asarray(preds_test, dtype=float))
            mae, rmse, mape = _calc_error_metrics(test, preds_test)
            candidates.append(
                {
                    "model_name": name,
                    "mae": round(mae, 2),
                    "rmse": round(rmse, 2),
                    "mape": round(mape, 2) if mape is not None else None,
                    "is_best": False,
                    "notes": f"Evaluated on chronological holdout ({len(test)} periods).",
                    "_fn": fn,
                }
            )
        except Exception as exc:
            candidates.append(
                {
                    "model_name": name,
                    "mae": None,
                    "rmse": None,
                    "mape": None,
                    "is_best": False,
                    "notes": f"Skipped: {type(exc).__name__}",
                    "_fn": None,
                }
            )

    valid_candidates = [c for c in candidates if c["rmse"] is not None and c["_fn"] is not None]
    if valid_candidates:
        best = min(valid_candidates, key=lambda c: c["rmse"])
    else:
        best = candidates[0]
        best["_fn"] = _fit_predict_naive
    best["is_best"] = True

    # Fit best model on full historical series
    future_preds, resid_std = best["_fn"](values, steps)
    future_preds = np.maximum(0.0, np.asarray(future_preds, dtype=float))
    if resid_std <= 0:
        resid_std = float(np.std(np.diff(values))) if len(values) > 1 else float(np.std(values))

    future_dates = pd.date_range(dates[-1], periods=steps + 1, freq=freq_code)[1:]
    points: list[dict[str, Any]] = [
        {
            "date": d.strftime("%Y-%m-%d"),
            "actual": round(float(v), 2),
            "predicted": None,
            "lower": None,
            "upper": None,
        }
        for d, v in zip(dates, values)
    ]
    for step_idx, (d, pred) in enumerate(zip(future_dates, future_preds), start=1):
        margin = 1.645 * resid_std * np.sqrt(min(step_idx, 10))
        low = max(0.0, float(pred - margin))
        high = float(pred + margin)
        points.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "actual": None,
                "predicted": round(float(pred), 2),
                "lower": round(low, 2),
                "upper": round(high, 2),
            }
        )

    if len(values) < 14:
        notes_parts.append("Limited historical length (<14 periods); treat prediction intervals cautiously.")

    hist_avg = float(np.mean(values[-min(len(values), 14):]))
    fc_avg = float(np.mean(future_preds))
    pct_diff = ((fc_avg - hist_avg) / hist_avg * 100.0) if hist_avg > 0 else 0.0
    direction = "increase" if pct_diff > 2 else ("decrease" if pct_diff < -2 else "remain relatively steady")

    mape_str = f" and {best['mape']:.1f}% MAPE" if best["mape"] is not None else ""
    explanation = (
        f"Compared {len(valid_candidates)} statistical models using a chronological holdout of {len(test)} {freq_label.lower()} period(s). "
        f"{best['model_name']} achieved the lowest RMSE ({best['rmse']:,.2f}{mape_str}). "
        f"Over the next {steps} {freq_label.lower()} period(s), '{target_column}' is projected to {direction} "
        f"(projected avg {fc_avg:,.2f} vs recent avg {hist_avg:,.2f}, {pct_diff:+.1f}%)."
    )

    recommendations = _build_forecast_recommendations(target_column, pct_diff, best["model_name"], len(values))

    clean_comparisons = [
        {k: v for k, v in c.items() if k != "_fn"} for c in candidates
    ]

    return {
        "status": "completed",
        "frequency": freq_label,
        "steps_forecasted": steps,
        "best_model": best["model_name"],
        "eligibility_notes": " ".join(notes_parts),
        "model_comparisons": clean_comparisons,
        "forecast_points": points,
        "explanation": explanation,
        "recommendations": recommendations,
    }


def _calc_error_metrics(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float, float | None]:
    errors = actual - predicted
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    non_zero = np.abs(actual) > 1e-9
    mape = float(np.mean(np.abs(errors[non_zero] / actual[non_zero])) * 100.0) if non_zero.any() else None
    return mae, rmse, mape


def _fit_predict_naive(series: np.ndarray, steps: int) -> tuple[np.ndarray, float]:
    last = float(series[-1])
    resid = np.diff(series) if len(series) > 1 else np.array([0.0])
    return np.full(steps, last), float(np.std(resid))


def _fit_predict_ma(series: np.ndarray, steps: int) -> tuple[np.ndarray, float]:
    window = min(7, len(series))
    avg = float(np.mean(series[-window:]))
    rolling = pd.Series(series).rolling(window).mean().shift(1).dropna()
    resid = series[len(series) - len(rolling):] - rolling.values if len(rolling) > 0 else np.array([0.0])
    return np.full(steps, avg), float(np.std(resid))


def _fit_predict_ses(series: np.ndarray, steps: int) -> tuple[np.ndarray, float]:
    fit = SimpleExpSmoothing(series, initialization_method="estimated").fit()
    preds = fit.forecast(steps)
    return np.asarray(preds, dtype=float), float(np.std(fit.resid))


def _fit_predict_holt(series: np.ndarray, steps: int) -> tuple[np.ndarray, float]:
    fit = Holt(series, damped_trend=True, initialization_method="estimated").fit()
    preds = fit.forecast(steps)
    return np.asarray(preds, dtype=float), float(np.std(fit.resid))


def _fit_predict_hw(series: np.ndarray, steps: int, seasonal_periods: int) -> tuple[np.ndarray, float]:
    fit = ExponentialSmoothing(
        series,
        trend="add",
        seasonal="add",
        seasonal_periods=seasonal_periods,
        damped_trend=True,
        initialization_method="estimated",
    ).fit()
    preds = fit.forecast(steps)
    return np.asarray(preds, dtype=float), float(np.std(fit.resid))


def _fit_predict_linear(series: np.ndarray, steps: int) -> tuple[np.ndarray, float]:
    X = np.arange(len(series)).reshape(-1, 1)
    model = LinearRegression().fit(X, series)
    fitted = model.predict(X)
    resid_std = float(np.std(series - fitted))
    X_future = np.arange(len(series), len(series) + steps).reshape(-1, 1)
    return model.predict(X_future), resid_std


def _build_forecast_recommendations(target: str, pct_diff: float, best_model: str, history_len: int) -> list[str]:
    recs: list[str] = []
    if pct_diff < -5:
        recs.append(f"Projected {abs(pct_diff):.1f}% slowdown in '{target}': review top-of-funnel acquisition volume and creative fatigue early.")
        recs.append("Run a budget sensitivity scenario in Scenario Simulator to quantify spend needed to offset the dip.")
    elif pct_diff > 5:
        recs.append(f"Projected {pct_diff:.1f}% growth in '{target}': confirm sales/fulfillment capacity and automated follow-up workflows can absorb higher volume.")
    else:
        recs.append(f"'{target}' shows a stable trajectory; test targeted optimization experiments to break out of the baseline.")

    if history_len < 30:
        recs.append(f"Collect additional daily/weekly observations (currently {history_len} periods) to improve seasonal stability beyond {best_model}.")
    return recs
