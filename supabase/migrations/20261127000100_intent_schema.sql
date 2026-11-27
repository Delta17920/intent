BEGIN;
CREATE SCHEMA IF NOT EXISTS intent;
REVOKE ALL ON SCHEMA intent FROM PUBLIC, anon, authenticated;

CREATE TABLE IF NOT EXISTS intent.merchants (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  slug text NOT NULL UNIQUE,
  configuration jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS intent.catalog_imports (
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL REFERENCES intent.merchants(id),
  source text NOT NULL,
  record_count integer NOT NULL CHECK (record_count >= 0),
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS intent.experiments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  hypothesis text,
  provider text NOT NULL,
  external_experiment_id bigint NOT NULL,
  environment_reference text NOT NULL,
  feature_key text NOT NULL,
  configuration jsonb NOT NULL DEFAULT '{}',
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (provider, external_experiment_id, environment_reference)
);
CREATE TABLE IF NOT EXISTS intent.benchmark_runs (
  id uuid PRIMARY KEY,
  experiment_id uuid NOT NULL REFERENCES intent.experiments(id),
  dataset_version text NOT NULL,
  seed integer NOT NULL,
  requested_sessions integer NOT NULL CHECK (requested_sessions > 0),
  completed_sessions integer NOT NULL CHECK (completed_sessions BETWEEN 0 AND requested_sessions),
  algorithm_versions jsonb NOT NULL,
  configuration jsonb NOT NULL,
  status text NOT NULL,
  started_at timestamptz NOT NULL,
  completed_at timestamptz
);
CREATE TABLE IF NOT EXISTS intent.search_sessions (
  id uuid PRIMARY KEY,
  benchmark_run_id uuid NOT NULL REFERENCES intent.benchmark_runs(id),
  anonymous_identity text NOT NULL,
  query_hash text NOT NULL,
  query_category text NOT NULL,
  assigned_variant text,
  exposure_status text NOT NULL,
  outcome_status text NOT NULL,
  ranking_latency_ms double precision,
  end_to_end_latency_ms double precision,
  exact_match_top1 boolean,
  exact_match_top3 boolean,
  ndcg_at_10 double precision,
  reciprocal_rank double precision,
  irrelevant_top1 boolean,
  event_delivery_status text NOT NULL,
  failure_reason text,
  created_at timestamptz NOT NULL,
  UNIQUE (benchmark_run_id, anonymous_identity)
);
CREATE TABLE IF NOT EXISTS intent.experiment_metric_events (
  id text PRIMARY KEY,
  search_session_id uuid NOT NULL REFERENCES intent.search_sessions(id),
  event_name text NOT NULL,
  event_value jsonb,
  delivery_status text NOT NULL,
  delivery_attempts integer NOT NULL CHECK (delivery_attempts >= 0),
  created_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS intent.regression_findings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  benchmark_run_id uuid NOT NULL REFERENCES intent.benchmark_runs(id),
  cohort text NOT NULL,
  metric text NOT NULL,
  control_value double precision,
  treatment_value double precision,
  sample_sizes jsonb NOT NULL,
  uncertainty jsonb,
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (benchmark_run_id, cohort, metric)
);
CREATE TABLE IF NOT EXISTS intent.rollout_history (
  id uuid PRIMARY KEY,
  experiment_id uuid REFERENCES intent.experiments(id),
  previous_configuration jsonb,
  proposed_configuration jsonb,
  applied_configuration jsonb,
  decision_reason text NOT NULL,
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS intent_imports_by_merchant ON intent.catalog_imports (merchant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS intent_runs_by_experiment ON intent.benchmark_runs (experiment_id, started_at DESC);
CREATE INDEX IF NOT EXISTS intent_sessions_by_cohort ON intent.search_sessions (benchmark_run_id, query_category, assigned_variant);
CREATE INDEX IF NOT EXISTS intent_events_by_session ON intent.experiment_metric_events (search_session_id, event_name);
CREATE INDEX IF NOT EXISTS intent_rollouts_by_experiment ON intent.rollout_history (experiment_id, created_at DESC);

DO $$
DECLARE relation text;
BEGIN
  FOREACH relation IN ARRAY ARRAY['merchants','catalog_imports','experiments','benchmark_runs','search_sessions',
    'experiment_metric_events','regression_findings','rollout_history']
  LOOP
    EXECUTE format('ALTER TABLE intent.%I ENABLE ROW LEVEL SECURITY', relation);
    EXECUTE format('REVOKE ALL ON TABLE intent.%I FROM PUBLIC, anon, authenticated', relation);
  END LOOP;
END $$;
COMMIT;
