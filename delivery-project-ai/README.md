# DeliveryPilot AI — Consulting & Project Delivery Assistant - By Biju O Thankappan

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
git clone https://github.com/biju-thankappan14-afk/biju-delivery-ai-project.git
cd delivery-ai-project
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
cp .env.example .env       # Windows: Copy-Item .env.example .env
streamlit run app.py
```
# Windows
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start application
streamlit run app.py

# Powershell

cd biju-thankappan14-afk/biju-delivery-ai-project

python -m venv .venv

.venv\Scripts\Activate.ps1

pip install -r requirements.txt

Open http://localhost:8501. The app runs in demo mode without an API key. To enable model-backed responses with the free-tier Gemini API, create a key at https://aistudio.google.com/apikey and add `AI_PROVIDER=gemini`, `GEMINI_API_KEY` and optional `GEMINI_MODEL=gemini-3.8-flash` to the `.env` file in the same folder as `app.py`. Install dependencies with `pip install -r requirements.txt`. If `GEMINI_API_KEY` is present, Gemini is selected automatically. OpenAI remains an optional fallback when no Gemini key is configured. Free-tier quotas and model availability vary by account and region; review https://ai.google.dev/gemini-api/docs/pricing. Never commit `.env` or expose API keys in source control.

## Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8501. Docker Compose mounts a named volume so local database/uploads survive container replacement.

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` and set your actual GitHub repository:

```hcl
aws_region       = "us-east-1"
project_name     = "deliverypilot"
environment      = "dev"
github_repository = "biju-thankappan14-afk/biju-delivery-ai-project"
```

Initialize, review and apply:

```bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
```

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

- `AWS_REGION` = `us-east-1`

The Terraform role trust is restricted to the exact `OWNER/REPO` and `main` branch configured in `github_repository`. The workflow uses GitHub OIDC rather than permanent AWS access keys.

### 4. Push and deploy

From the repository root:

```bash
git init
git add .
git commit -m "AI project"
git branch -M main
git remote add origin https://github.com/biju-thankappan14-afk/biju-delivery-ai-project.git
git push -u origin main
```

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
