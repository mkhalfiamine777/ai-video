package db

import (
    "context"
    "fmt"
    "github.com/jackc/pgx/v5/pgxpool"
)

type DB struct{ pool *pgxpool.Pool }

// Connect initializes the connection to PostgreSQL
func Connect(url string) *DB {
    if url == "" {
        return &DB{} // Return empty in local dev if no DB is needed yet
    }
    pool, err := pgxpool.New(context.Background(), url)
    if err != nil {
        panic("فشل الاتصال بـ PostgreSQL: " + err.Error())
    }
    return &DB{pool: pool}
}

// Migrate creates necessary tables and indexes
func Migrate(d *DB) {
    if d.pool == nil { return }
    ctx := context.Background()

    // ENUM للـ status (آمن من القيم العشوائية)
    d.pool.Exec(ctx, `
        DO $$ BEGIN
            CREATE TYPE job_status AS ENUM ('queued','running','done','failed','cancelled');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    `)

    d.pool.Exec(ctx, `
        CREATE TABLE IF NOT EXISTS users (
            id              TEXT PRIMARY KEY,
            email           TEXT UNIQUE NOT NULL,
            password_hash   TEXT NOT NULL DEFAULT '',
            plan            TEXT DEFAULT 'free',
            is_active       BOOLEAN DEFAULT true,
            last_login_at   TIMESTAMPTZ,
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            updated_at      TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id             TEXT PRIMARY KEY,
            user_id        TEXT REFERENCES users(id) ON DELETE CASCADE,
            prompt         TEXT NOT NULL,
            quality_preset TEXT DEFAULT 'ultra_safe',
            status         TEXT DEFAULT 'queued',
            progress       INT  DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
            message        TEXT DEFAULT '',
            output_path    TEXT DEFAULT '',
            error_code     TEXT,
            created_at     TIMESTAMPTZ DEFAULT NOW(),
            updated_at     TIMESTAMPTZ DEFAULT NOW(),
            completed_at   TIMESTAMPTZ
        );

        -- فهارس محسَّنة
        CREATE INDEX IF NOT EXISTS idx_jobs_user_created
            ON jobs(user_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_jobs_active
            ON jobs(status) WHERE status IN ('queued','running');
        CREATE INDEX IF NOT EXISTS idx_users_email_lower
            ON users(LOWER(email));
    `)
}

func (d *DB) CreateJob(id, userID, prompt, quality string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `INSERT INTO jobs(id,user_id,prompt,quality_preset) VALUES($1,$2,$3,$4)`,
        id, userID, prompt, quality)
}

func (d *DB) UpdateJobProgress(id string, pct int, msg string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE jobs SET progress=$1,message=$2,status='running',updated_at=NOW() WHERE id=$3`,
        pct, msg, id)
}

func (d *DB) UpdateJobDone(id string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE jobs SET status='done',progress=100,updated_at=NOW() WHERE id=$1`, id)
}

func (d *DB) UpdateJobError(id, errMsg string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE jobs SET status='failed',message=$1,updated_at=NOW() WHERE id=$2`, errMsg, id)
}

func (d *DB) GetJob(id, userID string) map[string]any {
    if d.pool == nil { return nil }
    row := d.pool.QueryRow(context.Background(),
        `SELECT id,prompt,status,progress,message FROM jobs WHERE id=$1 AND user_id=$2`, id, userID)
    var j struct{ ID, Prompt, Status, Message string; Progress int }
    if err := row.Scan(&j.ID, &j.Prompt, &j.Status, &j.Progress, &j.Message); err != nil {
        return nil
    }
    return map[string]any{
        "id": j.ID, "prompt": j.Prompt, "status": j.Status,
        "progress": j.Progress, "message": j.Message,
    }
}

func (d *DB) ListJobs(userID string) []map[string]any {
    if d.pool == nil { return nil }
    rows, _ := d.pool.Query(context.Background(),
        `SELECT id,prompt,status,progress,created_at FROM jobs WHERE user_id=$1 ORDER BY created_at DESC LIMIT 50`, userID)
    var jobs []map[string]any
    for rows.Next() {
        var id, prompt, status string
        var progress int
        var created string
        rows.Scan(&id, &prompt, &status, &progress, &created)
        jobs = append(jobs, map[string]any{
            "id": id, "prompt": prompt, "status": status,
            "progress": progress, "created_at": created,
        })
    }
    return jobs
}

func (d *DB) CancelJob(id, userID string) error {
    if d.pool == nil { return nil }
    tag, err := d.pool.Exec(context.Background(),
        `UPDATE jobs SET status='cancelled',updated_at=NOW() WHERE id=$1 AND user_id=$2`, id, userID)
    if err != nil { return err }
    if tag.RowsAffected() == 0 {
        return fmt.Errorf("job not found or access denied")
    }
    return nil
}

type User struct {
    ID           string
    Email        string
    PasswordHash string
    Plan         string
    IsActive     bool
}

func (d *DB) GetUserByEmail(email string) (*User, error) {
    if d.pool == nil { return nil, fmt.Errorf("db unavailable") }
    row := d.pool.QueryRow(context.Background(),
        `SELECT id, email, password_hash, plan, is_active
         FROM users WHERE LOWER(email)=LOWER($1)`, email)
    var u User
    err := row.Scan(&u.ID, &u.Email, &u.PasswordHash, &u.Plan, &u.IsActive)
    if err != nil {
        return nil, err
    }
    return &u, nil
}

func (d *DB) CreateUser(id, email, passwordHash string) error {
    if d.pool == nil { return fmt.Errorf("db unavailable") }
    _, err := d.pool.Exec(context.Background(),
        `INSERT INTO users(id, email, password_hash) VALUES($1, $2, $3)`,
        id, email, passwordHash)
    return err
}

func (d *DB) UpdateLastLogin(userID string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE users SET last_login_at=NOW() WHERE id=$1`, userID)
}

func (d *DB) Close() {
    if d.pool != nil { d.pool.Close() }
}
