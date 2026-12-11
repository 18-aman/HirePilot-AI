# Technical scope

An idempotency key represents one logical operation. A server can atomically record the key with the result and return that result on retry. A repeated key with a different request payload should be rejected to avoid ambiguous intent.
