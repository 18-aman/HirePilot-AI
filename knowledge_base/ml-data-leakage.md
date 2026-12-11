# Technical scope

Leakage occurs when training or validation uses information unavailable at prediction time. Fit preprocessing on training data and apply the fitted transform to validation data. In cross-validation, fit the preprocessing anew inside each training fold.
