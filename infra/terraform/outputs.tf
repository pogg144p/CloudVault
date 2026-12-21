output "cloudfront_url" {
  description = "Primary HTTPS URL for CloudVault (Frontend + /api/* via CloudFront)"
  value       = "https://${aws_cloudfront_distribution.app.domain_name}"
}

output "cloudfront_distribution_id" {
  description = "CloudFront distribution ID for cache invalidation"
  value       = aws_cloudfront_distribution.app.id
}

output "frontend_s3_bucket" {
  description = "S3 bucket name for uploading frontend dist/ assets"
  value       = aws_s3_bucket.frontend.id
}

output "storage_s3_bucket" {
  description = "S3 bucket name for CloudVault encrypted user file storage"
  value       = aws_s3_bucket.vault.id
}

output "ec2_instance_id" {
  description = "EC2 instance ID for SSM deployment commands"
  value       = aws_instance.backend.id
}

output "ec2_public_ip" {
  description = "Elastic IP assigned to CloudVault backend EC2"
  value       = aws_eip.backend.public_ip
}

output "vpc_id" {
  description = "ID of the CloudVault Virtual Private Cloud"
  value       = aws_vpc.main.id
}

output "rds_endpoint" {
  description = "Database connection endpoint for Amazon RDS PostgreSQL"
  value       = aws_db_instance.postgres.endpoint
}

output "rds_database_name" {
  description = "Target database name"
  value       = aws_db_instance.postgres.db_name
}

output "eks_cluster_name" {
  description = "Name of Amazon EKS cluster (when enable_eks = true)"
  value       = var.enable_eks ? aws_eks_cluster.main[0].name : "disabled-freetier-ec2-mode"
}

output "sns_alert_topic_arn" {
  description = "Amazon SNS topic ARN for CloudVault security & infrastructure alerts"
  value       = aws_sns_topic.security_alerts.arn
}

output "lambda_processor_name" {
  description = "AWS Lambda S3 event processor function name"
  value       = aws_lambda_function.s3_processor.function_name
}
