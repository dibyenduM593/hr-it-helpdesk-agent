-- Runs once, when the Postgres container is created.
\getenv agent_password AGENT_DB_PASSWORD
\getenv mcp_password MCP_DB_PASSWORD

CREATE EXTENSION IF NOT EXISTS vector;

-- Policy documents, searched by the agent.
CREATE TABLE policy_chunks (
    id        serial PRIMARY KEY,
    source    text NOT NULL,          -- for example "leave-policy: Sick leave"
    content   text NOT NULL,
    embedding vector(384) NOT NULL
);

-- Employee records, reached only through the MCP server.
CREATE TABLE employees (
    employee_id  text PRIMARY KEY,
    full_name    text NOT NULL,
    role         text NOT NULL CHECK (role IN ('employee', 'hr')),
    department   text NOT NULL,
    manager_name text,
    joined_on    date NOT NULL,
    email        text NOT NULL,
    phone        text NOT NULL,
    pan          text NOT NULL,
    bank_account text NOT NULL
);
CREATE TABLE leave_balances (
    employee_id text REFERENCES employees,
    leave_type  text NOT NULL,
    total_days  int NOT NULL,
    used_days   int NOT NULL,
    PRIMARY KEY (employee_id, leave_type)
);
CREATE TABLE assets (
    asset_tag   text PRIMARY KEY,
    employee_id text REFERENCES employees,
    description text NOT NULL,
    issued_on   date NOT NULL
);
CREATE TABLE tickets (
    ticket_id   serial PRIMARY KEY,
    employee_id text NOT NULL REFERENCES employees,
    category    text NOT NULL CHECK (category IN ('HR', 'IT')),
    summary     text NOT NULL,
    status      text NOT NULL DEFAULT 'open',
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Every person and number below is invented.
INSERT INTO employees VALUES
('E101', 'Asha Menon',   'employee', 'Engineering', 'Vikram Rao',  '2023-04-10', 'asha.menon@nimbusworks.example',   '+91 98765 43210', 'ABCPM1234K', '123456789012'),
('E102', 'Rohan Gupta',  'employee', 'Sales',       'Neha Kapoor', '2024-07-01', 'rohan.gupta@nimbusworks.example',  '+91 91234 56789', 'BCDPG2345L', '234567890123'),
('E103', 'Fatima Shaikh','employee', 'Finance',     'Neha Kapoor', '2022-01-17', 'fatima.shaikh@nimbusworks.example','+91 99887 76655', 'CDEPS3456M', '345678901234'),
('E201', 'Priya Nair',   'hr',       'HR',          'Vikram Rao',  '2021-09-06', 'priya.nair@nimbusworks.example',   '+91 90000 11122', 'DEFPN4567N', '456789012345');
INSERT INTO leave_balances VALUES
('E101', 'annual', 24, 15), ('E101', 'sick', 12, 2),
('E102', 'annual', 24, 11), ('E102', 'sick', 12, 4),
('E103', 'annual', 24, 20), ('E103', 'sick', 12, 0),
('E201', 'annual', 24, 6),  ('E201', 'sick', 12, 1);
INSERT INTO assets VALUES
('LT-0417', 'E101', 'MacBook Pro 14-inch', '2023-04-10'),
('LT-0588', 'E102', 'Dell Latitude 7440', '2024-07-01'),
('PH-0091', 'E102', 'iPhone 15', '2024-07-01'),
('LT-0302', 'E103', 'ThinkPad T14', '2022-01-17'),
('LT-0251', 'E201', 'ThinkPad X1 Carbon', '2021-09-06');

-- Two logins, each with only what it needs.
-- The agent can touch policy documents and nothing about employees.
CREATE ROLE agent_app LOGIN PASSWORD :'agent_password';
GRANT SELECT, INSERT, DELETE ON policy_chunks TO agent_app;
GRANT USAGE ON SEQUENCE policy_chunks_id_seq TO agent_app;

-- The MCP server cannot read PAN or bank columns, even if its code has a bug.
CREATE ROLE mcp_server LOGIN PASSWORD :'mcp_password';
GRANT SELECT (employee_id, full_name, role, department, manager_name, joined_on, email, phone)
    ON employees TO mcp_server;
GRANT SELECT ON leave_balances, assets TO mcp_server;
GRANT SELECT, INSERT ON tickets TO mcp_server;
GRANT USAGE ON SEQUENCE tickets_ticket_id_seq TO mcp_server;
