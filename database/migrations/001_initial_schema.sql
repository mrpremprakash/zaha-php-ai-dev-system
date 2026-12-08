PRAGMA foreign_keys = ON;

CREATE TABLE features (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'NEW'
        CHECK (status IN (
            'NEW',
            'REQUIREMENTS_CLARIFICATION',
            'AWAITING_APPROVAL',
            'READY_FOR_PLANNING',
            'PLANNING',
            'PLAN_READY',
            'READY_FOR_DEVELOPMENT',
            'IN_DEVELOPMENT',
            'IN_REVIEW',
            'READY_FOR_RELEASE',
            'RELEASED',
            'BLOCKED',
            'CANCELLED'
        )),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE requirements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_id INTEGER NOT NULL,
    requirement_key TEXT NOT NULL,
    requirement_type TEXT NOT NULL
        CHECK (requirement_type IN ('FUNCTIONAL', 'NON_FUNCTIONAL')),
    classification TEXT NOT NULL
        CHECK (classification IN ('CONFIRMED', 'SUGGESTED', 'OUT_OF_SCOPE')),
    description TEXT NOT NULL,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'SUPERSEDED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (feature_id) REFERENCES features(id),
    UNIQUE (feature_id, requirement_key)
);

CREATE TABLE open_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_id INTEGER NOT NULL,
    question_key TEXT NOT NULL,
    question TEXT NOT NULL,
    importance TEXT NOT NULL DEFAULT 'ESSENTIAL'
        CHECK (importance IN ('ESSENTIAL', 'OPTIONAL')),
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'ANSWERED', 'DEFERRED', 'CANCELLED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (feature_id) REFERENCES features(id),
    UNIQUE (feature_id, question_key)
);

CREATE TABLE question_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    answer TEXT NOT NULL,
    answered_by TEXT NOT NULL,
    answered_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (question_id) REFERENCES open_questions(id)
);

CREATE TABLE documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_id INTEGER NOT NULL,
    document_type TEXT NOT NULL
        CHECK (document_type IN (
            'SRS',
            'CODEBASE_REPORT',
            'IMPLEMENTATION_PLAN'
        )),
    version INTEGER NOT NULL CHECK (version > 0),
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'APPROVED', 'REJECTED', 'SUPERSEDED')),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (feature_id) REFERENCES features(id),
    UNIQUE (feature_id, document_type, version)
);

CREATE TABLE approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    decision TEXT NOT NULL
        CHECK (decision IN ('APPROVED', 'REJECTED')),
    actor_type TEXT NOT NULL
        CHECK (actor_type = 'HUMAN'),
    approved_by TEXT NOT NULL,
    comments TEXT,
    decided_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (document_id) REFERENCES documents(id)
);

CREATE TABLE agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_id INTEGER NOT NULL,
    agent_name TEXT NOT NULL,
    input_summary TEXT,
    output_content TEXT,
    status TEXT NOT NULL DEFAULT 'STARTED'
        CHECK (status IN ('STARTED', 'COMPLETED', 'FAILED', 'CANCELLED')),
    error_message TEXT,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    completed_at TEXT,
    FOREIGN KEY (feature_id) REFERENCES features(id)
);

CREATE TABLE workflow_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    actor_type TEXT NOT NULL
        CHECK (actor_type IN ('HUMAN', 'AGENT', 'SYSTEM')),
    actor_name TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (feature_id) REFERENCES features(id)
);

CREATE INDEX idx_requirements_feature
    ON requirements(feature_id);

CREATE INDEX idx_open_questions_feature_status
    ON open_questions(feature_id, status);

CREATE INDEX idx_question_answers_question
    ON question_answers(question_id);

CREATE INDEX idx_documents_feature_type
    ON documents(feature_id, document_type);

CREATE INDEX idx_approvals_document
    ON approvals(document_id);

CREATE INDEX idx_agent_runs_feature
    ON agent_runs(feature_id);

CREATE INDEX idx_workflow_events_feature_created
    ON workflow_events(feature_id, created_at);

PRAGMA user_version = 1;
