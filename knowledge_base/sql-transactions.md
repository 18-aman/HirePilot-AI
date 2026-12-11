# Technical scope

A transaction groups operations as one atomic unit. A rollback discards changes in that unit. Isolation determines what concurrent transactions can observe, and serializable transactions can require retries after conflicts.
