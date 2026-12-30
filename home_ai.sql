CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_name TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    session_name TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    pending_plan JSON
);

CREATE TABLE conversations (
    prompt_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES sessions(session_id),
    agent_type TEXT,
    user_prompt TEXT,
    agent_response TEXT,
    response_efficacy BOOLEAN,
    created_at TIMESTAMPTZ DEFAULT now()
);