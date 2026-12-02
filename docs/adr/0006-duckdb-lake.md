# ADR 0006: Parquet files queried with DuckDB as the data lake

- Status: accepted
- Date: 2026-12-02

## Context

In production, cost and revenue would come from an ETL into S3, queried with Athena. A portfolio project needs the same shape (SQL over date-partitioned files, written by one job and read by another) without a cloud account or a bill, and it must run in CI and on a laptop.

## Decision

Keep the lake as Parquet files partitioned by date (`costrev/dt=2026-12-01/part-0.parquet`, and the same for revenue revisions, Trends and the hidden truth table), and query them with DuckDB:

- The simulator (datagen and the scheduler's ticks) is the only writer. Writing a date replaces that partition, so replaying a day is idempotent.
- The worker and the API mount the lake read-only and query it with SQL over a glob of files, the way Athena reads S3.
- Operational data that changes (campaigns, budgets, rules, recommendations, the LLM log) stays in MySQL.

## Consequences

- Runs anywhere with no services: tests and backtests read the same files the demo does.
- Swapping in S3 + Athena later only changes the read and write helpers in `lake/store.py`.
- One writer by design. There is no locking, so a second writer would need a real table format (Iceberg, Delta) or a coordinator.
- DuckDB reads only the partitions a query needs, so a 90-day window stays fast as history grows.
