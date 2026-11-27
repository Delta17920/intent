# Supabase setup

DuckDB is the active ledger. Optional Supabase mirrors structured replay metadata and outcomes in the private `intent` schema. The conversion events stored remotely contain opaque identities and outcome fields.

The PowerShell examples use `C:\lastbyte\intent`. Substitute the path to your checkout when it lives elsewhere, including in the certificate setting.

1. From `C:\lastbyte\intent`, authenticate in your own PowerShell with `npm exec --offline --cache .npm-cache --package=supabase -- supabase login`. If the npm cache has not been populated, run the command once without `--offline`.
2. Create a project named **INTENT** in a **Free** organization from the [Supabase dashboard](https://supabase.com/dashboard). Save its database password. After the project is ready, copy the project ID from **Project Settings → General**, or from the part after `/project/` in the dashboard URL. Run these commands, replacing `YOUR_PROJECT_ID` with that ID.

   ```powershell
   cd C:\lastbyte\intent
   powershell -ExecutionPolicy Bypass -File scripts/setup_supabase.ps1 -ProjectRef YOUR_PROJECT_ID
   ```

   The script creates the private `intent` schema. To target an explicitly authorized shared project, pass its project ID and add `-AllowSharedProject`.
3. In the **INTENT** project's dashboard, click **Connect** at the top and choose **Session pooler**. Copy the PostgreSQL URI and replace `[YOUR-PASSWORD]` with the database password from step 2. Percent-encode reserved characters in the password, such as `@` as `%40`. Go to **Database → Settings → SSL Configuration → Download Certificate**. Save the certificate as `C:\lastbyte\intent\data\supabase-ca.crt`. Create or edit **`C:\lastbyte\intent\.env.local`** and save one line using the URI you copied.

   ```dotenv
   INTENT_SUPABASE_DSN="postgresql://postgres.PROJECT_ID:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=verify-full&sslrootcert=C:/lastbyte/intent/data/supabase-ca.crt"
   ```

   Copy the username and full pooler host exactly as shown in the dashboard. If the URI already includes query parameters, add the certificate setting with `&` and keep only one `sslmode=verify-full`.
4. From `C:\lastbyte\intent`, run:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/verify_supabase.ps1
   ```

   Look for **Supabase insert, read, and update verified inside the isolated INTENT schema.** The verification rolls back its test row.
5. Restart the backend to pick up the configuration. To mirror an existing checkpoint, run `.\.venv\Scripts\python.exe -m backend.cloud --run <run-uuid>`.

Keep credentials in the terminal and the private configuration file. The application backend reads the PostgreSQL connection string directly. [Supabase CLI](https://supabase.com/docs/reference/cli/introduction) · [Supabase Postgres connection settings](https://supabase.com/docs/guides/database/connecting-to-postgres)
postgresql://postgres.PROJECT_ID:ENCODED_PASSWORD@POOLER_HOST:5432/postgres
