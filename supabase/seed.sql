INSERT INTO intent.merchants (name, slug, configuration)
VALUES ('INTENT Demo Merchant', 'demo', '{"catalog":"Amazon ESCI US"}')
ON CONFLICT (slug) DO NOTHING;
