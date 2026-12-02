# DeliveryPilot AI — Consulting & Project Delivery Assistant

A cloneable Python/Streamlit starter project for consulting analysis and project delivery management. It includes project tracking, consulting analysis, project planning, document Q&A, RAID management and executive reporting.

## Repository contents

```text
.
├── app.py
├── src/                       # AI, database and deliverable-generation modules
├── data/                      # Local SQLite database and uploaded documents
├── tests/                     # Smoke tests
├── Dockerfile
├── docker-compose.yml
├── .github/workflows/          # CI and AWS deployment pipelines
└── infra/terraform/            # AWS ECS Fargate, ALB, ECR, IAM and CloudWatch
```

## Run locally

Requirements: Python 3.11+.

```bash
git clone https://github.com/YOUR_USERNAME/deliverypilot-ai.git
cd deliverypilot-ai
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
cp .env.example .env       # Windows: Copy-Item .env.example .env
streamlit run app.py
```

Open http://localhost:8501. The app runs in demo mode without an API key. To enable model-backed responses with the free-tier Gemini API, create a key at https://aistudio.google.com/apikey and add `AI_PROVIDER=gemini`, `GEMINI_API_KEY` and optional `GEMINI_MODEL=gemini-3.8-flash` to the `.env` file in the same folder as `app.py`. Install dependencies with `pip install -r requirements.txt`. If `GEMINI_API_KEY` is present, Gemini is selected automatically. OpenAI remains an optional fallback when no Gemini key is configured. Free-tier quotas and model availability vary by account and region; review https://ai.google.dev/gemini-api/docs/pricing. Never commit `.env` or expose API keys in source control.

## Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8501. Docker Compose mounts a named volume so local database/uploads survive container replacement.

## Deploy to AWS with Terraform + GitHub Actions

This starter provisions an Application Load Balancer, ECS Fargate service, ECR repository, CloudWatch logs, task/execution roles and a GitHub Actions OIDC deployment role. The example defaults to `ap-south-1` (Mumbai) and uses the account's **default VPC and its subnets**. Confirm your AWS account has a default VPC with at least two subnets in different Availability Zones before applying.

### 1. Prerequisites

- An AWS account with permissions to create VPC security groups, ALB, ECS, ECR, IAM, CloudWatch and (optionally) Secrets Manager resources.
- AWS CLI configured locally (`aws configure` or an existing SSO profile).
- Terraform >= 1.6 and Docker.
- A GitHub repository containing this code.

### 2. Configure Terraform

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` and set your actual GitHub repository:

```hcl
aws_region       = "ap-south-1"
project_name     = "deliverypilot"
environment      = "dev"
github_repository = "YOUR_GITHUB_USERNAME/deliverypilot-ai"
```

Initialize, review and apply:

```bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
```

The first apply creates the AWS service and IAM OIDC trust. The ECS service may show unhealthy tasks until the first image is pushed by the GitHub deployment workflow. This is expected on the initial bootstrap.

Optional: enable OpenAI-backed AI in AWS by setting the key without putting it in a committed file:

```bash
# macOS/Linux
export TF_VAR_openai_api_key="your-key"
# PowerShell
$env:TF_VAR_openai_api_key="your-key"
```

Then run `terraform apply` again. Terraform state can contain sensitive values; secure and encrypt it. For a team, configure a remote S3 backend with state locking before using this beyond a sandbox.

### 3. Add GitHub repository settings

In GitHub: **Settings → Secrets and variables → Actions**.

Create repository secret:

- `AWS_ROLE_ARN` = value of `terraform output -raw github_actions_role_arn`

Create repository variable (optional; workflow defaults to Mumbai):

- `AWS_REGION` = `ap-south-1`

The Terraform role trust is restricted to the exact `OWNER/REPO` and `main` branch configured in `github_repository`. The workflow uses GitHub OIDC rather than permanent AWS access keys.

### 4. Push and deploy

From the repository root:

```bash
git init
git add .
git commit -m "Initial DeliveryPilot AI project"
git branch -M main
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/deliverypilot-ai.git
git push -u origin main
```

The `CI` workflow runs compile checks and smoke tests. The `Deploy to AWS ECS` workflow builds the Docker image, pushes it to ECR and forces a new ECS deployment. You can also start it manually from **Actions → Deploy to AWS ECS → Run workflow**.

Get the public URL with:

```bash
cd infra/terraform
terraform output -raw application_url
```

### 5. Clean up AWS resources

When finished, remove the deployed resources to avoid ongoing AWS charges:

```bash
cd infra/terraform
terraform destroy
```

## Important architecture and security notes

- **Prototype, not production-ready.** Add authentication/authorization, TLS with ACM + HTTPS, WAF, rate limiting, backups, monitoring/alerts and a security review before real client use.
- The Terraform example exposes the app over HTTP on port 80. Do not send confidential client information over this endpoint. Configure HTTPS before production.
- The AWS example uses the default VPC and public subnets to keep the learning setup straightforward. A production deployment should use a dedicated VPC, private task subnets and controlled egress.
- The app currently uses SQLite and local file storage. ECS task storage is ephemeral, so data/uploads can be lost when tasks are replaced. Use managed persistent storage/database (for example S3 for files and RDS for relational data) before relying on it.
- Do not upload confidential or regulated client documents unless your organization has approved the data handling, retention and AI-provider configuration.
- AI-generated analysis, project plans, RAID entries and status reports are drafts. A qualified project/consulting lead must validate them.
- Terraform state may contain secrets. Keep state out of Git, restrict access and use an encrypted remote backend for shared environments.

## Development checks

```bash
pip install -r requirements.txt pytest
python -m compileall -q app.py src
pytest -q
```

## License

MIT. See [LICENSE](LICENSE).


## Colourful executive reports

The Executive Reporting workspace can now generate a chart-led report:
- Planned versus actual completion bar chart
- Task status pie chart (completed / in progress / pending)
- Open RAID distribution pie chart (risks / issues / dependencies)
- PDF and Word exports with embedded charts

Enter the task and RAID counts in the report form. Charts are only generated from values entered by the project team; zero or unavailable counts are not fabricated. The progress comparison uses the planned and actual completion percentages entered in the form.

Install the updated dependencies after extracting the project:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Configure Gemini in `.env` beside `app.py`:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-3.8-flash
```

## Jira Cloud integration (read-only)

DeliveryPilot AI includes a Jira Integration workspace for synchronising issues from a Jira Cloud project into the local SQLite database. The initial project key defaults to `EFR` and can be changed in the UI or with `JIRA_PROJECT_KEY`.

Add these settings to the `.env` file beside `app.py`:

```env
JIRA_URL=https://yourcompany.atlassian.net
ATLASSIAN_EMAIL=your.company.email@example.com
ATLASSIAN_API_TOKEN=your_atlassian_api_token
JIRA_PROJECT_KEY=EFR
```

Install dependencies and start the app:

```powershell
pip install -r requirements.txt
streamlit run app.py
```

Open **Jira Integration**, test the connection, then click **Sync Jira issues**. The integration uses Jira Cloud's enhanced JQL search endpoint (`/rest/api/3/search/jql`) with continuation-token pagination and stores issue fields in `data/deliverypilot.db`. Repeated syncs update existing issue records rather than creating duplicates. It is read-only: it does not create, edit, transition, or delete Jira issues.

Only synchronise projects and fields approved by your organisation. Keep `.env` out of source control and do not share API tokens.

## Approval-gated Jira write integration (EFR)

The Jira Integration workspace now supports approval-gated Jira Cloud write actions while using the existing EFR workflow:

- Prepare Jira issue drafts (project, issue type, summary, description, due date and optional assignee).
- Search users who are assignable in the selected Jira project.
- Load the transitions currently available for an existing issue and queue one for approval.
- Prepare an escalation comment and optional reassignment to an assignable manager.
- Review, approve or reject pending changes in the local approval queue. Jira mutations occur only after **Approve & execute in Jira** is clicked.
- Review recent approval outcomes. Approval execution is atomically claimed to reduce duplicate execution from repeated clicks.

Set these values in `.env` (keep the file private and out of source control):

```env
JIRA_URL=https://yourcompany.atlassian.net
ATLASSIAN_EMAIL=your.company.email@example.com
ATLASSIAN_API_TOKEN=your_atlassian_api_token
JIRA_PROJECT_KEY=EFR
```

The connected Jira account must have the relevant project permissions, including Browse Projects, Create Issues, Assign Issues, Transition Issues and Add Comments. The Jira REST API also enforces required fields, issue type availability, workflow conditions and project permissions. DeliveryPilot discovers issue types and available transitions from Jira rather than assuming a workflow configuration.

**Operational safety:** This version does not run a background escalation scheduler or send emails. It provides approval-gated ticket creation, assignment, workflow transitions and escalation comments/reassignment. Configure and test with a non-production issue first, and obtain your Jira administrator's approval before enabling write access for company projects.

## Phase 2 — Gmail notifications, reminders and escalation approval

This phase adds Gmail API sending with OAuth 2.0, a new **Email & Automation** workspace, a scheduled Jira due-date reminder worker, a weekly status email and approval-gated escalation emails.

### Behaviour and safety

- **Automatic reminders:** the scheduled worker checks the configured Jira project every day. It sends reminders for issues due in 3 days, due today and 1 day overdue. Done-category issues are ignored.
- **Assignee email mapping:** Jira Cloud may not expose user email addresses to an integration account. Set `JIRA_ASSIGNEE_EMAIL_MAP` as a JSON object mapping Jira `accountId` values to approved email addresses. Users without a mapping are skipped; the worker does not guess addresses.
- **Duplicate protection:** after a successful reminder, the worker adds a marker comment to the Jira issue. It checks issue comments before sending the same reminder window again. The Jira account therefore needs Browse Projects and Add Comments permissions.
- **Escalations:** issues at least 3 days overdue appear in the Streamlit Email & Automation page. An authorised user must click **Approve and send escalation email**. Escalations are not automatically emailed.
- **Weekly report:** a concise status summary is sent to `PROJECT_MANAGER_EMAIL` every Friday, in addition to the daily action digest. You can also send one manually from the app.
- **Test mode:** use the Gmail test-email button with your own address before adding real recipients. The button sends only after you submit the form.

### 1. Enable Gmail API and create OAuth credentials

1. In Google Cloud Console, create/select a project and enable **Gmail API**.
2. Configure the OAuth consent screen. If this is a company Google Workspace account, coordinate with the Workspace administrator and use an Internal audience where appropriate. For an External app in Testing status, Google may expire refresh tokens after 7 days; do not rely on that mode for unattended production automation.
3. Create an OAuth Client ID with application type **Desktop app** and download the client JSON.
4. Save the downloaded file as `credentials.json` in the project root temporarily. Do not commit it.
5. Install dependencies and run locally:

```powershell
pip install -r requirements.txt
python scripts/get_gmail_refresh_token.py
```

6. Complete Google's consent flow in the browser. The script prints the Client ID, Client Secret and Refresh Token. Store these securely; never paste them into source code or commit them.

The app requests only the Gmail send scope: `https://www.googleapis.com/auth/gmail.send`.

### 2. Configure local `.env`

```env
GMAIL_CLIENT_ID=your_oauth_client_id
GMAIL_CLIENT_SECRET=your_oauth_client_secret
GMAIL_REFRESH_TOKEN=your_oauth_refresh_token
GMAIL_SENDER=me
PROJECT_MANAGER_EMAIL=project.manager@example.com
JIRA_ASSIGNEE_EMAIL_MAP={"jira-account-id-1":"owner1@example.com","jira-account-id-2":"owner2@example.com"}
JIRA_PROJECT_KEY=EFR
```

The Jira account IDs are the immutable `accountId` values returned by Jira user search, not display names. Only map recipients who have agreed to receive project notifications.

### 3. Configure Streamlit Community Cloud secrets

Open the deployed app's **Manage app → Settings → Secrets** and add TOML values:

```toml
GMAIL_CLIENT_ID = "your_oauth_client_id"
GMAIL_CLIENT_SECRET = "your_oauth_client_secret"
GMAIL_REFRESH_TOKEN = "your_oauth_refresh_token"
GMAIL_SENDER = "me"
PROJECT_MANAGER_EMAIL = "project.manager@example.com"
JIRA_ASSIGNEE_EMAIL_MAP = '{"jira-account-id-1":"owner1@example.com"}'
JIRA_PROJECT_KEY = "EFR"
JIRA_URL = "https://yourcompany.atlassian.net"
ATLASSIAN_EMAIL = "your.company.email@example.com"
ATLASSIAN_API_TOKEN = "your_atlassian_api_token"
GEMINI_API_KEY = "your_gemini_key"
GEMINI_MODEL = "gemini-3.8-flash"
AI_PROVIDER = "gemini"
```

Use your real values. The code reads these Streamlit secrets into its runtime environment. Keep `.env`, `credentials.json` and any token files out of GitHub.

### 4. Configure GitHub Actions scheduled automation

The included `.github/workflows/project-automation.yml` runs daily at 09:00 India time (03:30 UTC) and on Fridays at 09:10 India time (03:40 UTC). GitHub Actions uses UTC cron schedules and scheduled jobs can start late during periods of high load.

In GitHub repository **Settings → Secrets and variables → Actions**, add these repository secrets:

- `JIRA_URL`
- `ATLASSIAN_EMAIL`
- `ATLASSIAN_API_TOKEN`
- `JIRA_ASSIGNEE_EMAIL_MAP` (JSON accountId-to-email mapping)
- `GMAIL_CLIENT_ID`
- `GMAIL_CLIENT_SECRET`
- `GMAIL_REFRESH_TOKEN`
- `GMAIL_SENDER` (usually `me`)
- `PROJECT_MANAGER_EMAIL`

Add repository variable `JIRA_PROJECT_KEY` with value `EFR` (optional; EFR is the default). Ensure GitHub Actions is enabled for the repository. You can run the workflow manually from **Actions → DeliveryPilot scheduled project emails → Run workflow**. Set `send_weekly_report` to true only when you want the weekly report sent during a manual run.

### 5. Deploy the updated application

Commit and push the updated files to the same GitHub repository connected to Streamlit Community Cloud:

```powershell
git add .
git commit -m "Add Gmail notifications and scheduled project automation"
git push origin main
```

Streamlit Community Cloud will rebuild the app from the updated main branch. Then open **Email & Automation**, test Gmail, send a test message to yourself, and review overdue escalation candidates.

### Operational limitations to understand

- Streamlit Community Cloud is the dashboard host; it is not the scheduler. GitHub Actions runs the scheduled worker independently, even when the Streamlit page is closed.
- The reminder worker reads Jira live, not the Streamlit app's local SQLite cache. This is intentional because Community Cloud's local filesystem is not a durable shared database for scheduled jobs.
- Reminder deduplication markers are Jira comments, so the Jira account needs comment permission. Review the marker comment format with your Jira administrator.
- The worker sends to mapped assignee addresses only. It never attempts to infer private email addresses from Jira display names.
- The weekly status email is a plain-text summary. It does not attach a PDF in this phase.
- The Streamlit approval queue and local SQLite data are not a production-grade multi-user approval store. For team-wide approvals and durable audit history, move approval/notification records to PostgreSQL or another managed database and add user authentication/roles before company-wide use.
- Obtain company approval before authorising Gmail API access, sending external notifications, or processing confidential Jira content. Test with your own address and a non-production project first.


## Phase 3: Hybrid meeting and room booking

The **Meeting & Room Booking** workspace adds approval-gated event creation for both Google Calendar and Microsoft 365. The organiser selects the platform that owns the organiser calendar and room resource, enters attendee email addresses, and saves a request. The organiser can check availability and must explicitly approve before the app creates the calendar event and sends invitations. A room resource email can be added as a resource attendee.

### Google Calendar setup
1. Enable the Google Calendar API in the Google Cloud project.
2. Create OAuth credentials and issue a refresh token with `https://www.googleapis.com/auth/calendar` scope.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`, and optionally `GOOGLE_CALENDAR_ID` in `.env` or Streamlit Secrets.
4. Ensure the organiser account can invite the room resource and attendees.

### Microsoft 365 setup
1. Register an application in Microsoft Entra ID.
2. Configure tenant ID, client ID and client secret as `MS_TENANT_ID`, `MS_CLIENT_ID`, and `MS_CLIENT_SECRET`.
3. Ask the Entra administrator to approve the required Microsoft Graph application permissions, typically `Calendars.ReadWrite` and `Schedule.Read.All`, and restrict application access to approved mailboxes where possible.
4. Set `MS_ORGANIZER_EMAIL` to a mailbox the app is authorised to manage.
5. Ensure the meeting room exists as a room mailbox/resource in Exchange Online and that its booking policy permits the organiser to reserve it.

### Hybrid calendar behaviour and limitations
- A request is created against one organiser calendar provider at a time. Attendee addresses may belong to either platform; the event invitation is delivered through the selected provider.
- The availability check queries calendars in the selected provider only. It cannot reliably query an attendee's other-platform calendar just because their email address is listed. For a fully accurate cross-platform free/busy view, your administrators must configure and validate Google/Microsoft calendar interoperability or provide delegated access to both systems and a directory mapping of each employee to their calendar provider.
- Room booking is performed by inviting the room resource in the selected provider. The room must be configured and bookable in that platform.
- Availability checks are advisory and can become stale before approval. The provider may reject a room booking if another user books it first or room policies deny it.
- No invitation or booking is sent when a request is saved; the organiser must use **Approve & book meeting**.

### Security
Never commit `.env`, refresh tokens, client secrets or service credentials. Use Streamlit Secrets for deployment. Ask your IT administrator to apply least-privilege mailbox scoping and review calendar data privacy requirements before enabling production booking.



## Gmail SMTP configuration (Phase 3 SMTP build)

This build sends application email through Gmail SMTP using a Google App Password.
Gmail API OAuth variables (`GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`)
are not required for email sending in this build.

Add these values to your local `.env` file:

```env
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_gmail_address@gmail.com
SMTP_PASSWORD=your_16_character_google_app_password
SMTP_FROM_EMAIL=your_gmail_address@gmail.com
PROJECT_MANAGER_EMAIL=manager@example.com
```

For Streamlit Community Cloud, add the same settings under **Manage app → Settings → Secrets**.
Use TOML format:

```toml
EMAIL_PROVIDER = "smtp"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = "587"
SMTP_USERNAME = "your_gmail_address@gmail.com"
SMTP_PASSWORD = "your_16_character_google_app_password"
SMTP_FROM_EMAIL = "your_gmail_address@gmail.com"
PROJECT_MANAGER_EMAIL = "manager@example.com"
```

Never commit `.env`, App Passwords, OAuth client secrets, or refresh tokens to GitHub.
After changing Streamlit Cloud Secrets, reboot the app. The Email & Automation page
should show **Gmail SMTP: Configured** when `SMTP_USERNAME` and `SMTP_PASSWORD` are present.
