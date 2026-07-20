# Security Policy

## Reporting Vulnerabilities

Report security vulnerabilities privately to: security@logbench.dev

Please include:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

We will respond within 48 hours.

## Security Features

- JWT authentication with configurable secrets
- RBAC with 4 roles (Admin, ML Engineer, Reviewer, Viewer)
- API rate limiting (configurable per-IP)
- PII detection and anonymization
- Audit logging for all operations
- Input validation via Pydantic

## Dependency Security

We use automated dependency scanning. Report vulnerable dependencies via GitHub Issues.
