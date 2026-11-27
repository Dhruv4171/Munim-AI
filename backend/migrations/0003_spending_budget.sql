-- 0003: Add spending_budget_minor column to profiles table
ALTER TABLE profiles
  ADD COLUMN IF NOT EXISTS spending_budget_minor bigint CHECK (spending_budget_minor >= 0);


ex