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
    d.pool.Exec(context.Background(), `
        CREATE TABLE IF NOT EXISTS users (
            id         TEXT PRIMARY KEY,
            email      TEXT UNIQUE NOT NULL,
            plan       TEXT DEFAULT 'free',
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        CREATE TABLE IF NOT EXISTS jobs (
            id             TEXT PRIMARY KEY,
            user_id        TEXT REFERENCES users(id),
            prompt         TEXT NOT NULL,
            quality_preset TEXT DEFAULT '4K_30fps',
            status         TEXT DEFAULT 'queued',
            progress       INT  DEFAULT 0,
            message        TEXT DEFAULT '',
            output_path    TEXT DEFAULT '',
            created_at     TIMESTAMPTZ DEFAULT NOW(),
            updated_at     TIMESTAMPTZ DEFAULT NOW()
        );
        -- إضافة الفهارس (Performance Boost)
        CREATE INDEX IF NOT EXISTS idx_jobs_user_id ON jobs(user_id);
        CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC);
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
        `UPDATE jobs SET status='error',message=$1,updated_at=NOW() WHERE id=$2`, errMsg, id)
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

func (d *DB) Close() {
    if d.pool != nil { d.pool.Close() }
}
