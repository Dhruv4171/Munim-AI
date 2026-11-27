-- Munim 0001: identity, money, goals, chat, RLS, resolver.
-- Applied by scripts/bootstrap.py as the database owner.
-- Money is integer paise everywhere. Dates are dates in the user's time zone.

-- ---------------------------------------------------------------------------
-- Roles. Passwords are set by the bootstrap script, never in this file.
-- ---------------------------------------------------------------------------
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'munim_app') THEN
    EXECUTE 'CREATE ROLE munim_app LOGIN NOBYPASSRLS';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'munim_auth') THEN
    EXECUTE 'CREATE ROLE munim_auth NOLOGIN NOINHERIT BYPASSRLS';
  END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Identity
-- ---------------------------------------------------------------------------
CREATE TABLE profiles (
  id                   uuid PRIMARY KEY,           -- internal id; provider subjects map here
  email                text NOT NULL,
  display_name         text,
  currency             char(3) NOT NULL DEFAULT 'INR',
  timezone             text NOT NULL DEFAULT 'Asia/Kolkata',
  week_starts_on       smallint NOT NULL DEFAULT 1 CHECK (week_starts_on BETWEEN 0 AND 6),
  month_start_day      smallint NOT NULL DEFAULT 1 CHECK (month_start_day BETWEEN 1 AND 28),
  monthly_income_minor bigint CHECK (monthly_income_minor >= 0),
  spending_budget_minor bigint CHECK (spending_budget_minor >= 0),
  onboarding_step      text NOT NULL DEFAULT 'consent',
  onboarding_done_at   timestamptz,
  points_total         bigint NOT NULL DEFAULT 0,
  created_at           timestamptz NOT NULL DEFAULT now(),
  deleted_at           timestamptz
);
CREATE UNIQUE INDEX ux_profiles_email ON profiles (lower(email)) WHERE deleted_at IS NULL;

-- No RLS: only resolve_user() touches it, and munim_app has no grant.
CREATE TABLE auth_identities (
  issuer     text NOT NULL,
  subject    text NOT NULL,
  user_id    uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (issuer, subject)
);
CREATE INDEX ix_auth_identities_user ON auth_identities (user_id);

CREATE TABLE consents (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  kind        text NOT NULL CHECK (kind IN ('privacy_policy','terms','ai_processing')),
  version     text NOT NULL,
  accepted_at timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Money
-- ---------------------------------------------------------------------------
CREATE TABLE accounts (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id       uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  name          text NOT NULL,
  type          text NOT NULL CHECK (type IN ('cash','bank','wallet','credit_card')),
  opening_minor bigint NOT NULL DEFAULT 0,
  is_archived   boolean NOT NULL DEFAULT false,
  created_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, id),
  UNIQUE (user_id, name)
);

CREATE TABLE categories (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  name        text NOT NULL,
  kind        text NOT NULL CHECK (kind IN ('expense','income')),
  parent_id   bigint,
  is_archived boolean NOT NULL DEFAULT false,
  UNIQUE (user_id, id),
  FOREIGN KEY (user_id, parent_id) REFERENCES categories (user_id, id)
);
CREATE UNIQUE INDEX ux_categories
  ON categories (user_id, lower(name), kind, coalesce(parent_id, 0));

CREATE TABLE transactions (
  id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id             uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  type                text NOT NULL CHECK (type IN ('expense','income','transfer')),
  amount_minor        bigint NOT NULL CHECK (amount_minor > 0),
  txn_date            date NOT NULL,
  account_id          bigint NOT NULL,
  transfer_account_id bigint,
  category_id         bigint,
  payee               text,
  note                text,
  source              text NOT NULL DEFAULT 'chat' CHECK (source IN ('chat','card_action','import')),
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  deleted_at          timestamptz,
  UNIQUE (user_id, id),
  FOREIGN KEY (user_id, account_id)          REFERENCES accounts (user_id, id),
  FOREIGN KEY (user_id, transfer_account_id) REFERENCES accounts (user_id, id),
  FOREIGN KEY (user_id, category_id)         REFERENCES categories (user_id, id),
  CHECK ((type = 'transfer') = (transfer_account_id IS NOT NULL)),
  CHECK (type <> 'transfer' OR category_id IS NULL),
  CHECK (type = 'transfer' OR category_id IS NOT NULL),
  CHECK (transfer_account_id IS NULL OR transfer_account_id <> account_id)
);
CREATE INDEX ix_txn_user_date     ON transactions (user_id, txn_date)              WHERE deleted_at IS NULL;
CREATE INDEX ix_txn_user_cat_date ON transactions (user_id, category_id, txn_date) WHERE deleted_at IS NULL;

CREATE TABLE budgets (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id         uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  category_id     bigint NOT NULL,
  amount_minor    bigint NOT NULL CHECK (amount_minor >= 0),
  effective_month date NOT NULL CHECK (extract(day FROM effective_month) = 1),
  created_at      timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (user_id, category_id) REFERENCES categories (user_id, id),
  UNIQUE (user_id, category_id, effective_month)
);

-- ---------------------------------------------------------------------------
-- Goals and rewards
-- ---------------------------------------------------------------------------
CREATE TABLE goals (
  id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id              uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  name                 text NOT NULL,
  target_minor         bigint NOT NULL CHECK (target_minor > 0),
  target_date          date,
  planned_weekly_minor bigint CHECK (planned_weekly_minor > 0),
  status               text NOT NULL DEFAULT 'active' CHECK (status IN ('active','achieved','archived')),
  achieved_at          timestamptz,
  created_at           timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, id)
);

CREATE TABLE goal_contributions (
  id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id                 uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  goal_id                 bigint NOT NULL,
  amount_minor            bigint NOT NULL CHECK (amount_minor <> 0),
  contributed_on          date NOT NULL,
  note                    text,
  transfer_transaction_id bigint,
  created_at              timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (user_id, goal_id) REFERENCES goals (user_id, id),
  FOREIGN KEY (user_id, transfer_transaction_id) REFERENCES transactions (user_id, id)
);

CREATE TABLE reward_events (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id    uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  kind       text NOT NULL CHECK (kind IN ('contribution_points','goal_milestone','goal_achieved',
                                           'weekly_saver','streak_bonus','budget_keeper')),
  ref_key    text NOT NULL,
  points     integer NOT NULL CHECK (points >= 0),
  badge      text,
  goal_id    bigint,
  seen_at    timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (user_id, goal_id) REFERENCES goals (user_id, id),
  UNIQUE (user_id, kind, ref_key)
);

-- ---------------------------------------------------------------------------
-- Chat, safety, cost
-- ---------------------------------------------------------------------------
CREATE TABLE chat_messages (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id    uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  role       text NOT NULL CHECK (role IN ('user','assistant','tool')),
  content    text,
  ui_blocks  jsonb,
  tool_name  text,
  tool_calls jsonb,
  unhandled  boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_chat_user_time ON chat_messages (user_id, created_at DESC, id DESC);

CREATE TABLE pending_actions (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  action      text NOT NULL,
  args        jsonb NOT NULL,
  status      text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','confirmed','rejected','expired')),
  resolved_by text CHECK (resolved_by IN ('user','rule','worker')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  expires_at  timestamptz NOT NULL DEFAULT now() + interval '1 day',
  resolved_at timestamptz
);

CREATE TABLE audit_log (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id   uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  entity    text NOT NULL,
  entity_id bigint NOT NULL,
  action    text NOT NULL CHECK (action IN ('create','update','delete','restore')),
  before    jsonb,
  after     jsonb,
  source    text NOT NULL,
  at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE usage_ledger (
  user_id       uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  day           date NOT NULL,
  model         text NOT NULL,
  requests      integer NOT NULL DEFAULT 0,
  input_tokens  bigint NOT NULL DEFAULT 0,
  output_tokens bigint NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, day, model)
);

-- ---------------------------------------------------------------------------
-- Indexes for the access patterns
-- ---------------------------------------------------------------------------
CREATE INDEX ix_contrib_user_goal   ON goal_contributions (user_id, goal_id);
CREATE INDEX ix_reward_user_time    ON reward_events (user_id, created_at DESC);
CREATE INDEX ix_audit_user_time     ON audit_log (user_id, at DESC);
CREATE INDEX ix_pending_user_status ON pending_actions (user_id, status);

-- ---------------------------------------------------------------------------
-- Row-level security
-- ---------------------------------------------------------------------------
GRANT USAGE ON SCHEMA public TO munim_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO munim_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO munim_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO munim_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO munim_app;
REVOKE ALL ON auth_identities FROM munim_app;

ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE profiles FORCE ROW LEVEL SECURITY;
CREATE POLICY user_isolation ON profiles
  USING (id = current_setting('app.user_id')::uuid)
  WITH CHECK (id = current_setting('app.user_id')::uuid);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['consents','accounts','categories','transactions','budgets','goals',
                           'goal_contributions','reward_events','chat_messages','pending_actions',
                           'audit_log','usage_ledger'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY user_isolation ON %I
                    USING (user_id = current_setting(''app.user_id'')::uuid)
                    WITH CHECK (user_id = current_setting(''app.user_id'')::uuid)', t);
  END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- Identity resolution: the one trust boundary.
-- The API role cannot read auth_identities or look across users; this function
-- can, because it is owned by munim_auth. Callers pass an email only when the
-- token says it is verified.
-- ---------------------------------------------------------------------------
GRANT SELECT, INSERT, DELETE ON auth_identities TO munim_auth;
GRANT SELECT, INSERT ON profiles TO munim_auth;

CREATE FUNCTION resolve_user(p_issuer text, p_subject text, p_email text, p_name text)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE v_user uuid;
BEGIN
  SELECT ai.user_id INTO v_user
    FROM auth_identities ai
    JOIN profiles p ON p.id = ai.user_id
   WHERE ai.issuer = p_issuer AND ai.subject = p_subject
     AND p.deleted_at IS NULL;
  IF v_user IS NOT NULL THEN
    RETURN v_user;
  END IF;

  -- a soft-deleted account frees its identity, so a later sign-up starts clean
  DELETE FROM auth_identities
   WHERE issuer = p_issuer AND subject = p_subject;

  -- one live account per verified email
  SELECT id INTO v_user FROM profiles
   WHERE lower(email) = lower(p_email) AND deleted_at IS NULL;

  IF v_user IS NULL THEN
    v_user := gen_random_uuid();
    BEGIN
      INSERT INTO profiles (id, email, display_name) VALUES (v_user, p_email, p_name);
    EXCEPTION WHEN unique_violation THEN
      SELECT id INTO v_user FROM profiles
       WHERE lower(email) = lower(p_email) AND deleted_at IS NULL;
    END;
  END IF;

  INSERT INTO auth_identities (issuer, subject, user_id)
  VALUES (p_issuer, p_subject, v_user)
  ON CONFLICT (issuer, subject) DO NOTHING;

  SELECT user_id INTO v_user FROM auth_identities
   WHERE issuer = p_issuer AND subject = p_subject;
  RETURN v_user;
END $$;

ALTER FUNCTION resolve_user(text, text, text, text) OWNER TO munim_auth;
REVOKE ALL ON FUNCTION resolve_user(text, text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION resolve_user(text, text, text, text) TO munim_app;

-- ---------------------------------------------------------------------------
-- Derived balances (never stored)
-- ---------------------------------------------------------------------------
CREATE VIEW account_balances WITH (security_invoker = true) AS
SELECT a.user_id, a.id AS account_id, a.name, a.type, a.is_archived,
       a.opening_minor + COALESCE(SUM(CASE
         WHEN t.account_id = a.id AND t.type = 'income'   THEN  t.amount_minor
         WHEN t.account_id = a.id AND t.type = 'expense'  THEN -t.amount_minor
         WHEN t.account_id = a.id AND t.type = 'transfer' THEN -t.amount_minor
         WHEN t.transfer_account_id = a.id                THEN  t.amount_minor
       END), 0) AS balance_minor
FROM accounts a
LEFT JOIN transactions t
  ON t.user_id = a.user_id AND t.deleted_at IS NULL
 AND (t.account_id = a.id OR t.transfer_account_id = a.id)
GROUP BY a.user_id, a.id;

GRANT SELECT ON account_balances TO munim_app;
