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
