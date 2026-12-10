# People HRMS: secure multi-tenant platform implementation plan

**Intended Markdown file:** `docs/plans/secure-multi-tenant-platform.md`  
**Status:** Ready for implementation planning; file creation is deferred because this chat is in Plan mode.

## 1. Objectives and agreed decisions

Extend the existing FastAPI/Nuxt HRMS so independent companies can use the platform without accessing or affecting one another’s business data.

| Decision | Selected approach |
|---|---|
| Company storage | Separate PostgreSQL database and restricted credentials per company |
| Company address | Registered subdomain, such as `acme.example.com` |
| Company onboarding | Platform administrator initiates provisioning |
| Platform administrator | Company lifecycle, integrations, and operational health; no workforce access |
| Company administrator | Manages authorized account-support operations within its company |
| ERP authentication | Retain HMAC; bind every client permanently to one company |
| Hosting | India region for application data, backups, secrets, and logs |
| Existing data | Development/test data only; clean provisioning |
| ERP ownership | Preserve ERP ownership of workforce and organization master data |

The security target is enforced separation across authentication, database access, ERP integration, files, reports, notifications, jobs, and backups. Separate databases reduce risk but do not eliminate vulnerabilities in shared application infrastructure.

Self-service registration, billing, custom domains, cross-company reporting, and platform impersonation are outside this version.

## 2. Current implementation and required changes

The repository currently has:

- A single PostgreSQL engine/session factory used by requests and background cleanup.
- One organization per database, enforced through the organization singleton constraint.
- Workforce roles and employee visibility scopes.
- Separate technical administrator behavior, MFA, refresh sessions, and audit events.
- ERP HMAC clients loaded from `ERP_API_CLIENTS`.
- Timestamp validation and shared Redis nonce replay protection when configured.
- A Nuxt proxy that preserves the ERP request path and query.
- A deployment script that runs one Alembic migration against one database.

The existing organization model fits a database-per-company design. The largest changes are company resolution, database-session selection, platform identity separation, ERP client registration, provisioning, and deployment orchestration.

## 3. Database decision: separate databases versus shared RLS

| Consideration | Database per company | Shared database with PostgreSQL RLS |
|---|---|---|
| Isolation mechanism | Database connection privileges plus application authorization | Tenant columns, policies, constraints, and application authorization |
| Accidental missing filter | Cannot query another database through the selected connection | RLS must correctly protect every affected table |
| Backup and restore | Company database can be restored independently | Individual company restoration requires extraction and reconciliation |
| Company deletion | Independent database lifecycle, subject to retention | Must identify all related rows, files, and retained copies |
| Migration management | Run and track migrations for every database | Usually one schema migration |
| Connection management | Requires bounded pools and database routing | Fewer pools |
| Existing code fit | Retains current single-organization business schema | Requires pervasive tenant columns and relationship changes |
| Shared resource contention | Remains if databases share a cluster/server | Remains within the shared database/server |
| Operating cost | Higher provisioning and maintenance overhead | Lower infrastructure overhead, greater policy complexity |

**Select database per company for this project.**

Use separate logical databases on a managed PostgreSQL cluster initially. Each company receives a distinct runtime role. Revoke default public connection privileges and explicitly grant only required access.

A shared cluster still shares CPU, memory, storage, and privileged operator access. The registry must allow a company database to move to a separate cluster later without changing business API contracts.

Do not implement shared RLS in parallel. If reconsidered later, it requires a separate design covering forced RLS, non-owner runtime roles, transaction-local tenant context, composite foreign keys, raw SQL, migrations, and background tasks.

## 4. Target architecture and request flow

```text
Company browser
  → company subdomain / trusted ingress
  → Nuxt BFF
  → authenticated internal company context
  → FastAPI company authentication and authorization
  → company-specific database session

ERP client
  → company subdomain /erp/v1/**
  → trusted forwarding preserving signed target and body
  → registered ERP client + HMAC validation
  → client/company match
  → company-specific database session

Platform administrator
  → platform administration hostname
  → separate platform authentication
  → control database
  → provisioning jobs
```

### Control database

Store:

- Stable company UUID, slug, registered hostname, and lifecycle status.
- Database connection secret reference and schema version.
- Provisioning job state and sanitized failure information.
- ERP client registration, scopes, active key references, and status.
- Platform administrator identities, sessions, and security audit events.
- Infrastructure health and job outcomes without workforce payloads.

Company billing/contact metadata remains personal data where applicable and receives its own access and retention controls.

Use separate control and business SQLAlchemy metadata and Alembic histories to prevent accidental creation of workforce tables in the control database.

### Company databases

Retain workforce accounts, employees, organization structure, permissions, sessions, attendance, leave, notifications, workflows, audit records, and ERP synchronization data.

Keep existing company-local record IDs and uniqueness rules. The same username, employee ID, or ERP record ID may exist independently in different company databases.

### Company resolution

- Resolve the requested company from a registered hostname.
- Accept forwarded host/context only from authenticated, trusted infrastructure.
- Strip incoming browser tenant headers before forwarding.
- Use a dedicated internal forwarding key, separate from ERP and JWT secrets, to authenticate BFF company context.
- Reject unknown hosts, malformed context, conflicting identities, and unavailable company configuration.
- Never derive database names or secret paths directly from untrusted headers.
- Never fall back to a default company database.

Production FastAPI must not be publicly reachable outside the approved ingress path.

### Database sessions and resource limits

Introduce an immutable company context and explicit company session dependency. Replace production business use of the global session factory, including startup hooks and background loops.

Use a company engine registry with:

- Pool size and overflow limits.
- Maximum simultaneously cached engines.
- Idle eviction and safe disposal after active sessions finish.
- Connection timeout and backpressure.
- Invalidation after credential rotation.
- Connection budgeting across all API workers.

Start with one connection per company pool, zero overflow, and configurable engine-cache limits. Confirm total connection capacity through load testing before production.

## 5. Server environment and secret management

Environment configuration describes the deployment. Company-specific secrets belong in a secret store referenced by the control registry.

| Current setting | Planned treatment |
|---|---|
| `DATABASE_URL` / PostgreSQL fallback fields | Replace production business usage with control connection and company secret references |
| `ERP_API_CLIENTS` | Development import only; replace production lookup with ERP client registry |
| `ERP_SIGNATURE_MAX_AGE_SECONDS` | Retain deployment-wide default of 300 seconds |
| `REDIS_URL` | Retain; production uses private authenticated TLS connection |
| `AUTH_THROTTLE_BACKEND` | Require `redis` in production |
| `JWT_SECRET` | Replace with separate versioned platform/company signing configuration |
| `MFA_ENCRYPTION_KEY` | Separate platform protection from company-specific encryption keys |
| `SUPER_ADMIN_*` | Replace automatic production seeding with explicit one-time bootstrap |
| `FRONTEND_URL` | Use registered company hostname for company links |
| `NUXT_HRMS_API_BASE` | Retain as private backend service address |
| `NUXT_HRMS_ALLOWED_ORIGINS` | Validate the exact current registered company origin |
| `TRUST_PROXY_HEADERS` | Enable only with trusted ingress and restricted backend access |

Add documented settings for:

- Control database secret reference.
- Base domain and platform hostname.
- Internal forwarding authentication key reference.
- Secret-store region and namespace.
- Company engine cache and connection limits.
- Platform authentication keys.
- Provisioning job configuration.

Provisioning workers use a separate service identity and database administration credentials. Web/API processes must not possess database-creation credentials.

Use workload identity for secret-store access where available. Keep actual credentials out of committed examples, logs, API responses, and frontend runtime configuration.

Update startup validation: an empty ERP client registry is valid before onboarding. Startup must no longer require a nonempty `ERP_API_CLIENTS` JSON object.

## 6. HMAC integration design

### Retain existing protections

Keep:

- HMAC-SHA256.
- Constant-time signature comparison.
- Timestamp acceptance window.
- Request-body SHA-256.
- Raw encoded path and query preservation.
- Redis atomic nonce consumption.
- Scope enforcement.
- Fail-closed behavior when replay protection is unavailable.

The existing canonical signing input remains:

```text
METHOD
RAW_PATH_AND_QUERY
TIMESTAMP
NONCE
SHA256_BODY
```

No signing-format change is necessary for this version because each globally unique client ID has an immutable company assignment and an independent secret.

### ERP client registration

Each registration contains:

- Globally unique client ID.
- Immutable company UUID.
- Approved scopes.
- Active/revoked status.
- Current secret-version reference.
- Optional retiring secret-version reference and expiry.
- Creation, rotation, revocation, and last-authentication timestamps.

Issue a separate credential for every company connection, even if one ERP vendor serves several companies. Generate secrets with at least 32 random bytes. Store them in the secret store.

Default to explicit endpoint scopes such as `employees:write`, `attendance:write`, and `sync:read`; do not grant `*` automatically.

### Authentication order

1. Resolve the registered company hostname.
2. Locate the ERP client in the control registry.
3. Verify the client is active and assigned to that company.
4. Verify timestamp, signature, and single-use nonce.
5. Verify required endpoint scope.
6. Create an ERP principal containing company and client identity.
7. Open the company database session.
8. Perform the operation and write company-local audit records.

Authentication failures must not require opening a workforce database. Record sanitized failures in security telemetry.

Use nonce keys that include deployment, company, client, and nonce. Preserve correct expiry for future-dated requests within the accepted clock-skew window.

### Rotation and revocation

- Allow current and retiring secret versions during a maximum 24-hour planned overlap.
- Revoke compromised versions immediately without overlap.
- Never change a client’s company assignment; create a new client instead.
- Check active client/company state on every ERP request.
- Record key-version usage without logging secret values or signatures.

### Development transition

Import existing environment clients only through an explicit development command requiring a company ID. Reject missing assignments and duplicate global client IDs.

After cutover, production must reject use of the legacy environment-client source. Existing ERP clients retain their signing algorithm but receive a company URL and company-specific credentials.

## 7. Authentication, administration, and company lifecycle

### Identity separation

Use separate platform and company token audiences and versioned signing keys. Company tokens contain immutable company identity; company-local user IDs alone are insufficient.

Validate company identity and live session state on every authenticated business request. Retain current refresh replay detection and session timeouts.

Make BFF refresh coordination company-scoped. Initially run one Nitro instance; require shared refresh coordination before adding further instances.

### Platform administrator

Allowed capabilities:

- Create companies and inspect provisioning.
- Suspend/reactivate companies.
- Configure/revoke ERP registrations.
- Trigger credential rotation and controlled backup/restore jobs.
- View schema versions, integration status, and sanitized service health.

Prohibited capabilities:

- Workforce directory or reports.
- Company password/MFA resets.
- Employee impersonation.
- Company data downloads.
- Arbitrary SQL or database credential retrieval through the UI.

### Company administrator

Retain company-local technical account support, including session revocation and authorized recovery operations. Preserve narrower HR permissions and employee scopes.

Require MFA for privileged administrators and recent MFA for credential, account-support, and lifecycle changes.

### Lifecycle

Use these states:

`PROVISIONING → ACTIVE → SUSPENDED → ACTIVE`

Provisioning failures move to `FAILED`, with an idempotent retry action. Offboarding uses `DELETION_PENDING → DELETED`, subject to retention and legal holds.

Provisioning must:

1. Reserve immutable company identity and hostname.
2. Create database and restricted credentials.
3. Apply company migrations.
4. Seed permission definitions.
5. Create a company technical administrator invitation.
6. Verify routing, connectivity, and schema.
7. Activate the company.

The technical administrator does not require an employee record. ERP continues creating workforce identities and organization master data.

Suspension blocks new requests, refreshes, ERP operations, and new business jobs. In-flight transactions may finish; the UI must state this limitation.

## 8. APIs, pages, storage, and background processing

### Public interfaces

Add a separate `/platform/v1` namespace for company lifecycle, provisioning jobs, ERP registrations, rotation jobs, and sanitized health.

Lifecycle and provisioning mutations return a job identifier when asynchronous. APIs expose secret references/status only; credential delivery uses an authenticated, single-use, expiring retrieval flow.

Add company-scoped privacy endpoints under `/api/v1/privacy` for notices, requests, and authorized request handling.

Keep current business and ERP paths. Company hostname becomes the required routing context.

### Frontend

Provide:

- A separate platform login and administration shell.
- Company directory, provisioning progress, lifecycle actions, and integration settings.
- Company identity on login and authenticated pages.
- Company privacy notice, privacy request submission/status, and administrator handling pages.
- Clear unavailable, suspended, and provisioning states without revealing internal errors.

Preserve secure host-only cookies. Match CSRF origins to the current company origin; do not broadly trust every sibling subdomain.

### Storage and caches

Use company-specific private storage locations and storage credentials/policies where supported. Authorize every download and use short-lived signed URLs.

Apply `private, no-store` to authenticated responses. Exclude workforce data from CDN, Nuxt shared response caching, and service-worker caches. Clear retained client data after logout/account changes.

### Jobs and interference controls

Every job carries company ID, job ID, and operation type. Workers validate company state before opening a session.

Namespace job locks, idempotency keys, Redis data, exports, and synchronization state. Apply per-company request, upload, export, connection, and job-concurrency limits.

Existing notification cleanup must iterate companies explicitly with bounded concurrency; a failure in one company must not stop others.

## 9. DPDP readiness and operational controls

Maintain a requirements matrix mapping obligations to code, policies, responsible owners, evidence, and effective dates.

Use the [DPDP Act, 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf) and [official 2025 Rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) as primary references. Recheck amendments and commencement before release.

Implement:

- Processing inventory and purpose/lawful-use records.
- Employer/platform responsibility and processor contract documentation.
- Versioned privacy notices and published privacy/grievance contacts.
- Consent and withdrawal records where consent applies; employment processing must be assessed separately.
- Verified access-information, correction, erasure, grievance, and nomination workflows.
- ERP handoffs for ERP-owned corrections and deletions, with tracked acknowledgements.
- Retention by data category, applicable minimum periods, and legal holds.
- Deletion records, backup expiry, and deletion replay after restoration.
- Incident recording, escalation, evidence preservation, and notification preparation.

Where applicable, incident procedures must support notifications without delay and the detailed Board update within 72 hours. Do not automatically send regulatory notices without an authorized incident decision.

Keep logs useful for security while excluding passwords, tokens, HMAC secrets, full request bodies, and unnecessary employee details.

Production readiness requires legal and operational review; these features alone do not certify compliance.

## 10. Deployment, backups, and implementation sequence

### Deployment changes

Replace the deployment script’s single `alembic upgrade head` with:

- Control schema migration.
- Company schema compatibility checks.
- One canary company migration.
- Bounded migration batches with per-company locks and recorded outcomes.
- Readiness checks for platform and company routes.

API workers must not run uncontrolled schema creation or privileged bootstrap on startup.

Use backward-compatible expand/contract migrations. Block access to incompatible company schema versions with a sanitized maintenance response; never redirect to another database.

### Backups

Encrypt and track backups per company. Restore into a newly provisioned isolated database, validate integrity and deletion records, then switch the registry reference through a controlled job.

Database backup artifacts must not be downloadable through platform administration. Document authorized operator recovery procedures and audit access.

### Implementation phases

| Phase | Deliverable and exit criterion |
|---|---|
| 1 | Control schema, company context, trusted hostname resolution, explicit session factories; no default-database fallback |
| 2 | Tenant-bound authentication and company-local technical administration; cross-company token tests pass |
| 3 | Registry-based ERP HMAC and credential lifecycle; cross-company ERP tests pass |
| 4 | Provisioning worker and platform UI; retries, failure recovery, and suspension pass |
| 5 | Jobs, storage, caches, and resource limits; concurrent isolation tests pass |
| 6 | Privacy workflows, retention, incident procedures, and documentation |
| 7 | Deployment orchestration, backup/restore drill, security review, and staged rollout |

Each phase includes its tests. Do not expose real multi-company traffic before phases 1–5 pass together.

Update the architecture reference and matching permission, page, router, and ERP tables in the same changes that introduce those interfaces.

## 11. Test plan and acceptance criteria

### Database and API isolation

Create two companies with matching user, employee, organization, and ERP IDs.

Verify cross-company reads, writes, approvals, reports, pagination, search, aggregates, notifications, and exports cannot succeed. Verify each runtime database role cannot connect to another company database.

### Authentication

Test company-token/hostname mismatch, platform-token misuse, recovery and invitation mismatch, MFA challenges, refresh replay, revoked sessions, logout, and suspension.

Test forged tenant headers, untrusted forwarded hosts, unknown domains, and missing company context.

### HMAC

Test:

- Valid signature for the correct company.
- Company A credential on Company B’s host.
- Altered method, encoded path, query, or body.
- Expired/future timestamps and boundary expiry.
- Duplicate nonce across API workers.
- Insufficient scopes and revoked clients.
- Current/retiring key overlap and expiry.
- Redis, registry, and secret-store failures.

All authentication infrastructure failures must deny processing without exposing credentials.

### Provisioning and operations

Test duplicate submissions, concurrent provisioning, partial failure, retry, connection-pool eviction, credential rotation, migration failure, and company restore.

Demonstrate that one company’s slow jobs or unavailable database does not exhaust all workers.

### Frontend and privacy

Use Playwright to verify distinct company sessions, login branding, platform access restrictions, logout cleanup, and absence of cached workforce responses.

Test privacy request ownership, administrator scope, legal holds, ERP handoffs, deletion replay, and incident deadline tracking.

### Required checks

- Backend: `uv run pytest` and `uv run ruff check .`
- Frontend: `pnpm lint`, `pnpm typecheck`, and `pnpm build`
- Relevant Playwright authentication and company-isolation suites.
- Multi-worker HMAC replay and concurrent-company load checks.
- Successful isolated backup/restore drill.
- Completed configuration documentation and DPDP responsibility matrix.

**Release acceptance:** company isolation tests pass, platform admins cannot access workforce data, no production legacy HMAC fallback remains, and provisioning/migration/restore procedures are verified.
