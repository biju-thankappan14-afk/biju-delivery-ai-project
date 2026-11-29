variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Short lowercase resource prefix"
  type        = string
  default     = "deliverypilot"
  validation {
    condition     = can(regex("^[a-z0-9-]{3,20}$", var.project_name))
    error_message = "Use 3-20 lowercase letters, numbers, or hyphens."
  }
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "container_port" {
  type    = number
  default = 8501
}

variable "desired_count" {
  type    = number
  default = 1
}

variable "cpu" {
  description = "Fargate task CPU units"
  type        = number
  default     = 512
}

variable "memory" {
  description = "Fargate task memory in MiB"
  type        = number
  default     = 1024
}

variable "openai_api_key" {
  description = "Optional OpenAI API key; leave empty for demo mode"
  type        = string
  sensitive   = true
  default     = ""
}

variable "openai_model" {
  type    = string
  default = "gpt-4.1-mini"
}

variable "github_repository" {
  description = "GitHub repository in OWNER/REPO format allowed to deploy from main"
  type        = string
  default     = "YOUR_GITHUB_USERNAME/deliverypilot-ai"
}
