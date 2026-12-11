# Technical scope

Scaled dot-product attention compares queries against keys, scales by the square root of key dimension, and normalizes with softmax. The output is a weighted sum of values. A causal mask excludes positions that a decoder must not see yet.
