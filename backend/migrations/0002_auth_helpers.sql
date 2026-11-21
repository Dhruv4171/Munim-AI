CREATE OR REPLACE FUNCTION user_exists(p_email text)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
BEGIN
  RETURN EXISTS (
    SELECT 1 FROM profiles
     WHERE lower(email) = lower(p_email) AND deleted_at IS NULL
  );
END $$;

ALTER FUNCTION user_exists(text) OWNER TO munim_auth;
REVOKE ALL ON FUNCTION user_exists(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION user_exists(text) TO munim_app;

CREATE OR REPLACE FUNCTION list_dev_users()
RETURNS TABLE (email text, display_name text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
BEGIN
  RETURN QUERY
  SELECT p.email, p.display_name
    FROM profiles p
   WHERE p.deleted_at IS NULL
   ORDER BY p.created_at DESC
   LIMIT 10;
END $$;

ALTER FUNCTION list_dev_users() OWNER TO munim_auth;
REVOKE ALL ON FUNCTION list_dev_users() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION list_dev_users() TO munim_app;
