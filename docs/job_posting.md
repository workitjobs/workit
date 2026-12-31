# Job Posting — Schema Design

Tables:
- `job_postings`: one row per job, holding the posting's own information —
  title, description, type/experience/work style, salary, status and dates.
  A scraped row (company_id NULL) fills the same fact columns when the posting
  states them -- job_type, salary*, min_years_experience -- plus `start_term`
  ("Summer 2027"), an internship's start. With no pay stated, salary_currency
  and salary_period keep their defaults beside empty amounts, and GET /jobs
  reports neither (`backend/app/queries/jobs/listings.py`, `to_listing`).
  A posting can carry any number of role tags (see `job_role_tags`).
- `job_roles` and `job_role_tags`: a short flat list of roles keyed by
  slug, and the posting <-> role join table. Aliases live in
  `backend/app/services/role_resolver.py`; `search.md` has the design.
- `job_locations`: one row of ISO codes per place a job is offered
  (`4138dcee44b1`; `backend/app/models/CLAUDE.md` has why). The
  `location_city` and `location_country` columns in the SQL below are the
  original plan, superseded by it.

## Enumerated types
```sql
-- KAN-233: an internship is a job type; levels are who the job is for.
CREATE TYPE job_type         AS ENUM ('full_time', 'part_time', 'contract', 'internship');
CREATE TYPE experience_level AS ENUM ('student', 'new_grad', 'experienced');
CREATE TYPE work_style       AS ENUM ('remote', 'hybrid', 'onsite');
CREATE TYPE salary_period    AS ENUM ('year', 'hour', 'week', 'month');
-- week and month (7c2e9a41d5b3): scraped internships often pay that way, and the
-- scraper keeps the stated period rather than annualising a 12-week stipend.
-- A company's own job still offers only year and hour in the composer.
CREATE TYPE job_post_status       AS ENUM ('draft', 'published', 'paused', 'closed', 'unlisted');
-- paused from 1ea834081a48; unlisted from c2e4a6b8d051 (KAN-542), unused:
-- an added job is job_postings.added_by_student (ADR 0008).
```

## Tables

```sql
CREATE TABLE job_postings (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id  uuid NOT NULL REFERENCES companies (id) ON DELETE CASCADE,
    posted_by_user uuid,                    -- auth.users.id; see note below

    title       text NOT NULL,
    description text NOT NULL,              -- markdown

    job_type            job_type         NOT NULL,
    experience_level    experience_level NOT NULL,
    min_years_experience smallint,          -- the "custom year number"

    work_style      work_style NOT NULL,
    location_city   text,                   -- NULL when fully remote
    location_country char(2),               

    salary          integer, 
    salary_min      integer,                
    salary_max      integer,
    salary_currency char(3) NOT NULL DEFAULT 'USD',
    salary_period   salary_period NOT NULL DEFAULT 'year',
    status       job_post_status  NOT NULL DEFAULT 'draft',
    uploaded_at timestamptz NOT NULL,              
    closes_at    timestamptz,
    updated_at   timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT salary_range_ordered CHECK (
        salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max
    ),
    CONSTRAINT salary_non_negative CHECK (
        (salary_min IS NULL OR salary_min >= 0) AND (salary_max IS NULL OR salary_max >= 0)
    ),
    CONSTRAINT salary_exist CHECK (
        salary IS NOT NULL OR (salary_min IS NOT NULL AND salary_max IS NOT NULL)
    )
);
-- sort by status and publish date newest first 
CREATE INDEX job_postings_board_idx    ON job_postings (status, uploaded_at DESC);

-- index the company_id, so every delete company efficiently deletes every job posting under that company without sequentially scanning 
CREATE INDEX job_postings_company_idx  ON job_postings (company_id);
```
