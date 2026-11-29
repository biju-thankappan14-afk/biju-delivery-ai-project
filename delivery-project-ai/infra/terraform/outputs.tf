output "application_url" {
  description = "HTTP URL of the deployed Streamlit application"
  value       = "http://${aws_lb.app.dns_name}"
}
output "ecr_repository_url" { value = aws_ecr_repository.app.repository_url }
output "ecs_cluster_name" { value = aws_ecs_cluster.app.name }
output "ecs_service_name" { value = aws_ecs_service.app.name }
output "aws_account_id" { value = data.aws_caller_identity.current.account_id }
output "github_actions_role_arn" {
  description = "Add this value as the GitHub repository Actions secret AWS_ROLE_ARN"
  value       = aws_iam_role.github_deploy.arn
}
