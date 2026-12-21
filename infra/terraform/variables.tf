variable "aws_region" {
  description = "AWS region for all CloudVault cloud resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Target deployment environment (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "vpc_cidr" {
  description = "CIDR block for the CloudVault Virtual Private Cloud"
  type        = string
  default     = "10.0.0.0/16"
}

variable "enable_eks" {
  description = "Set true only if deploying full EKS Kubernetes cluster + NAT Gateway (incurs ~$175/mo AWS cost). Default false uses Free-Tier EC2 + CloudFront + S3."
  type        = bool
  default     = false
}

variable "ec2_instance_type" {
  description = "EC2 instance type for CloudVault backend compute (t3.micro or t2.micro are Free-Tier eligible)"
  type        = string
  default     = "t3.micro"
}

variable "allowed_ssh_cidr" {
  description = "Optional CIDR allowed for SSH port 22 (leave empty to manage solely via AWS SSM Session Manager)"
  type        = string
  default     = ""
}

variable "ssh_key_name" {
  description = "Optional EC2 key pair name for SSH access (empty uses SSM Session Manager)"
  type        = string
  default     = ""
}

variable "github_repo_url" {
  description = "Git repository URL cloned onto the EC2 instance during bootstrap"
  type        = string
  default     = "https://github.com/pogg144p/CloudVault.git"
}

variable "db_instance_class" {
  description = "RDS PostgreSQL compute instance tier (db.t3.micro / db.t4g.micro are Free-Tier eligible)"
  type        = string
  default     = "db.t3.micro"
}

variable "db_name" {
  description = "PostgreSQL default database name"
  type        = string
  default     = "cloudvault_db"
}

variable "db_username" {
  description = "PostgreSQL administrator username"
  type        = string
  default     = "cloudvault_admin"
}

variable "eks_cluster_version" {
  description = "Kubernetes control plane version for Amazon EKS (used when enable_eks = true)"
  type        = string
  default     = "1.29"
}

variable "eks_node_instance_types" {
  description = "EC2 instance types for EKS worker nodes (used when enable_eks = true)"
  type        = list(string)
  default     = ["t3.medium"]
}
