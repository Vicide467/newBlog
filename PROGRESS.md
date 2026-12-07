# Blog Project Progress

## Project goal

Build a professional public blog with a reliable foundation that can be extended with comments and other features later.

## Decisions so far

- The site is intended to become public.
- Anyone can read published posts.
- Registered members can submit posts.
- Initially, every member-submitted post should wait for admin approval. Whether trusted members can publish automatically can be decided later.
- Every account should have a unique email address. Email ownership is verified once with a one-time code, not at every login.
- During the transition, existing accounts stay usable and can add an email after logging in. Unverified users may browse, but should not create or edit posts.
- A local-only terminal code is being used to test verification. Choose and integrate an email delivery provider before using the flow with real users.
- Prefer a free-friendly email verification option where practical.
- Use SQLite for local development and evaluate PostgreSQL before public deployment.
- Comments and other optional features come after the foundation is working.

## Completed

- Removed the `Product` model and active store/product routes and templates.
- Removed store-specific CSS.
- Removed the address field from the active user model, registration form, route, and template.
- Configured Flask-Login, Flask-SQLAlchemy, and Flask-Migrate with an app factory named `create_app()` and a root `app.py` launcher.
- Configured `SECRET_KEY` to load from the environment, and confirmed it is present in the user's VS Code terminal. Never record or paste the secret value.
- Configured SQLite at `blog.db`; initialized Flask-Migrate and applied migrations for the initial `User`/`Post` schema and post status.
- Implemented registration, login, logout, public listing, search, pagination, post detail, profiles, and post create/edit/delete.
- Added post moderation: new posts default to `pending`; public listing and detail routes show only `published` posts; admins can review pending posts and approve or reject them using CSRF-protected POST forms.
- Added an admin-required route decorator and a `make-admin` Flask CLI command.
- Manually verified local startup, account registration, post creation, approval publishing a post to the homepage, rejection keeping a post unpublished, deletion of an owner's post, and a regular user's denial when directly visiting the admin queue.
- Manually verified profile visibility: a pending post appeared on its author's profile, was hidden from a different regular account viewing that profile, and remained visible in the admin moderation queue.
- Added five focused `unittest` cases covering registration/login, ownership, admin access, moderation and CSRF, public visibility, and profile visibility. All five pass using an in-memory SQLite database.
- Fixed the test app setup so its in-memory SQLite URL is configured before SQLAlchemy initializes; tests also assert that their database is in-memory before creating or dropping tables. All five existing tests passed after this isolation fix, and a follow-up check confirmed the real database still had 3 users and 2 posts at that time.
- Manually verified the blog's moderation flow again after rebuilding the local database: a regular user created two pending posts, the admin approved one, the approved post became public, and the still-pending post stayed hidden from another regular user.
- Updated profile post titles so published posts link to their detail pages while pending/rejected posts remain plain text. Added “Pending review” and “Not approved” labels on the author's own profile; manually checked these labels and confirmed other regular users only see published posts.
- Added a nullable, unique `User.email` field and `User.email_verified` status, plus hashed-code, expiration, and failed-attempt fields. Generated and applied the corresponding Flask-Migrate migrations without deleting/recreating the database. After these migrations, confirmed the database had 3 users and 4 posts and the verification-code columns existed.
- Added an email form with email-format validation and a signed-in account-email page. Users can save/update their email; changing it marks it unverified. A profile-only link takes the account owner to email settings.
- Added local verification-code generation and entry: six-digit code, 10-minute expiry, up to five incorrect attempts, hashed code storage, and a terminal-only code display guarded by Flask debug mode. Manually tested the flow successfully: the user entered the locally printed code and the email became verified.
- Added `email-validator` and its dependency to `requirements.txt`.
- Made email required on new registrations in the form and template. The registration route strips whitespace, lowercases the address, rejects an address already in use, and saves it to the new user; new users remain unverified until they complete verification.
- Extended route tests to check that registration saves the email and leaves it unverified, and rejects duplicate addresses, including a differently capitalized duplicate.
- Blocked unverified users from creating or editing posts while leaving public browsing available. Tests cover GET and POST attempts, confirm an unverified user's edit leaves the post unchanged, and preserve the verified author's successful edit path.
- Added a test that existing signed-in users cannot add an email already assigned to another account. The duplicate is rejected before verification-code generation.
- The latest reported route-test run passed all 14 tests using the guarded in-memory SQLite setup. The suite covers registration, duplicate emails, account-email updates, verification success/failure/expiry/attempt limits, posting restrictions, moderation, ownership, public visibility, and profiles. The real `blog.db` must remain untouched by tests.
- Added automated coverage for valid account-email updates, normalized email storage, verification-code creation, successful verification, incorrect codes, expired codes, and the five-attempt limit. These tests use guarded in-memory SQLite and must not change `blog.db`.

## Current state

- The app runs locally with debug mode enabled. Keep the development server local and disable debug mode before deployment.
- `config.py` loads `SECRET_KEY` from the environment and points SQLAlchemy to the local SQLite database. The old hard-coded assignment was removed. Because a hard-coded secret had existed in source, ensure the environment secret is a fresh value before deployment; never put it in this file or source control.
- `User` has username, nullable unique email, email verification status/code fields, password hash, and admin flag; `Post` has `pending`, `published`, or `rejected` status. Email remains nullable in the schema to support existing accounts adding it after login, while the registration form requires it for new accounts.
- The profile route is implemented so the owner and admins can see all of that user's posts, while other signed-in users see only published posts. Manual checks confirmed the author, other-user, and admin-queue cases.
- An earlier test-isolation bug accidentally removed the original `user` and `post` tables; the old account/post rows were lost when the tables were recreated. The user chose to proceed with fresh local data. The current database was confirmed to have 3 users and 4 posts after the email migrations. A fresh backup was created before the verification-code-field migration. Preserve the current data; do not delete, recreate, stamp, or reset the database.
- The account email and verification-code flow works locally, but the code is printed in the Flask terminal; no email is sent. This is for local development only.
- New registrations require a unique email, and existing accounts can add one after login. Unverified users may browse but are blocked from creating or editing posts.
- Fourteen automated route tests currently pass. They cover registration, duplicate emails, account-email updates, verification success/failure/expiry/attempt limits, posting restrictions, moderation, ownership, public visibility, and profiles. They use `sqlite://` configured before SQLAlchemy initialization and assert the database is truly in-memory before creating or dropping tables. Never remove this guard or point test setup at `blog.db`.
- The app is currently run with debug mode for local development only. Disable debug mode before deployment; never expose or commit `SECRET_KEY`, email-provider credentials, or verification codes.
- SQLAlchemy emits a non-blocking `LegacyAPIWarning` from a legacy query API. Resolve it when convenient without broadening the current email-verification work.

## Next steps

### Immediate: Integrate real email delivery

1. Choose an email delivery provider suitable for free or low-cost testing and public use.
2. Add provider configuration through environment variables only; never store credentials in source control.
3. Replace or supplement the development-only terminal code path with actual verification email delivery.
4. Keep terminal code output restricted to Flask debug/development mode and disable it before deployment.
5. Keep provider and delivery tests on guarded in-memory SQLite and confirm `blog.db` remains unchanged.

### Phase 3: Email provider integration

The local code flow is implemented, manually tested, and covered by automated tests for email updates, success, incorrect codes, expiry, and attempt limits. Mandatory registration email and verified-posting rules are implemented. This phase is complete after real provider delivery is implemented and verified.

### Phase 4: Public launch and optional features

1. Review form validation, CSRF protection, accessibility, and responsive design.
2. Resolve the non-blocking import-order warning in `app/routes.py` when convenient.
3. Choose hosting and configure production settings; evaluate switching to PostgreSQL.
4. Prepare fresh production secrets, HTTPS, backups, logging, and secure cookie settings; never deploy with Flask debug mode enabled.
5. Add comments and other optional features after the core publishing and moderation flows are stable.

## Working notes

- Make one small change at a time and verify it before moving on.
- Do not delete or recreate a database unless it is confirmed to contain only disposable data.
- Update this file when decisions or implementation status change.

## Prompt for next session

```text
Please continue helping me with my Flask blog project as a patient tutor. Explain one small step at a time and tell me exactly which file I should edit and why. Do not edit files unless I specifically ask you to. Read PROGRESS.md and inspect relevant current files before advising me.

Current foundation: Flask app factory `create_app()` and root `app.py`; `SECRET_KEY` comes from the environment; SQLite and Flask-Migrate are configured. Never ask for or reveal the secret. Debug mode is for local development only and must be disabled before deployment.

Posts default to pending; public pages show published posts only; admins have a CSRF-protected moderation queue. Unverified users can browse but are blocked from creating or editing posts. The author/admin profile visibility and other-user privacy behavior were manually checked. The author's profile shows pending/rejected statuses as plain text with labels; published titles link to details. The account owner has a profile-only link to account email settings.

Automated tests are in tests/test_routes.py. Fourteen tests are reported passing. They use in-memory SQLite configured before SQLAlchemy initialization, and assert the database is truly in-memory before creating/dropping tables. Never remove the in-memory database guard or point test setup at blog.db. The real database was accidentally damaged by an earlier test setup and had to be rebuilt; do not delete, recreate, stamp, or reset the current database. The last confirmed database state was 3 users and 4 posts, with a fresh backup made before the verification-code-field migration. Preserve the current data and use migrations for schema changes.

Email verification status: User.email is nullable and unique for the existing-account transition; email_verified and hashed-code/expiry/attempt fields were added through applied migrations. Existing users can save/update an email at /account/email. A six-digit code expires after 10 minutes, permits at most five incorrect attempts, is stored hashed, and in local debug mode is printed in the Flask server terminal. The user manually completed verification successfully. The verification form and account-email page work, including a link to enter the code. No actual email is sent.

Important unfinished work:
1. Choose and integrate a real email provider before public use. Keep credentials out of source control and terminal code output development-only.
2. Keep all tests on guarded in-memory SQLite; preserve `blog.db` and verify its known state remains unchanged after test runs.
3. Review production configuration, accessibility/responsiveness, CSRF, secure cookies, backups, HTTPS, and hosting.
4. Resolve the non-blocking SQLAlchemy legacy warning and import-order warning when convenient.

Start with one small step: inspect the account-email route and environment/config setup, then guide me through choosing a provider and storing only provider credentials in environment variables. Do not change any files unless I explicitly ask.
```
