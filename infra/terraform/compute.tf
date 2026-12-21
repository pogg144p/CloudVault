# ─── Free-Tier Backend Compute (EC2 + IAM Role) & CloudFront Edge CDN ───

resource "random_password" "jwt_secret" {
  length  = 48
  special = false
}

# Latest Amazon Linux 2023 AMI
data "aws_ssm_parameter" "al2023_ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# Official AWS CloudFront Origin-Facing IP Prefix List (restricts EC2 HTTP ingress to CloudFront only)
data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

# ─── IAM Role for EC2 Backend (S3 Vault Access + SSM Zero-SSH Management) ───

resource "aws_iam_role" "backend_ec2" {
  name = "cloudvault-${var.environment}-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.backend_ec2.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "vault_s3_access" {
  name = "cloudvault-${var.environment}-s3-vault-policy"
  role = aws_iam_role.backend_ec2.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket",
          "s3:ListBucketVersions",
          "s3:GetBucketLocation",
          "s3:GetBucketVersioning",
          "s3:GetLifecycleConfiguration"
        ]
        Resource = aws_s3_bucket.vault.arn
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:GetObjectTagging",
          "s3:PutObject",
          "s3:DeleteObject"
        ]
        Resource = "${aws_s3_bucket.vault.arn}/*"
      },
      {
        Effect = "Allow"
        Action = [
          "cloudwatch:GetMetricData",
          "cloudwatch:GetMetricStatistics",
          "cloudwatch:DescribeAlarms",
          "cloudwatch:PutMetricData"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "sns:Publish",
          "sns:Subscribe",
          "sns:ListSubscriptionsByTopic"
        ]
        Resource = aws_sns_topic.security_alerts.arn
      },
      {
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction"]
        Resource = aws_lambda_function.s3_processor.arn
      },
      {
        Effect = "Allow"
        Action = [
          "cloudfront:CreateInvalidation",
          "cloudfront:GetDistribution"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_instance_profile" "backend_ec2" {
  name = "cloudvault-${var.environment}-ec2-profile"
  role = aws_iam_role.backend_ec2.name
}

# ─── Security Group for Backend EC2 ───

resource "aws_security_group" "backend" {
  name        = "cloudvault-${var.environment}-backend-sg"
  description = "Allow HTTP from AWS CloudFront only (plus optional SSH)"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "HTTP from CloudFront Edge Servers"
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront.id]
  }

  dynamic "ingress" {
    for_each = var.allowed_ssh_cidr != "" ? [1] : []
    content {
      description = "Optional SSH Access"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [var.allowed_ssh_cidr]
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "cloudvault-${var.environment}-backend-sg"
  }
}

# ─── EC2 Backend Instance (Free-Tier Eligible) ───

resource "aws_instance" "backend" {
  ami                         = data.aws_ssm_parameter.al2023_ami.value
  instance_type               = var.ec2_instance_type
  subnet_id                   = aws_subnet.public[0].id
  vpc_security_group_ids      = [aws_security_group.backend.id]
  iam_instance_profile        = aws_iam_instance_profile.backend_ec2.name
  key_name                    = var.ssh_key_name != "" ? var.ssh_key_name : null
  associate_public_ip_address = true

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = base64encode(<<-EOF
    #!/bin/bash
    set -euxo pipefail

    # Configure 2GB swap so 1GB Free-Tier instances build Docker images smoothly
    if [ ! -f /swapfile ]; then
      fallocate -l 2G /swapfile
      chmod 600 /swapfile
      mkswap /swapfile
      swapon /swapfile
      echo '/swapfile none swap sw 0 0' >> /etc/fstab
    fi

    dnf update -y
    dnf install -y docker git
    systemctl enable --now docker

    # Install Docker Compose v2 plugin
    mkdir -p /usr/local/lib/docker/cli-plugins
    curl -SL "https://github.com/docker/compose/releases/download/v2.27.0/docker-compose-linux-x86_64" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

    mkdir -p /opt/cloudvault
    git clone "${var.github_repo_url}" /opt/cloudvault || (cd /opt/cloudvault && git pull origin main)
    cd /opt/cloudvault

    IMDS_TOKEN=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60" || true)
    INSTANCE_ID=$(curl -s -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" http://169.254.169.254/latest/meta-data/instance-id || true)

    cat <<ENVEOF > /opt/cloudvault/.env.aws
ENVIRONMENT=production
SECRET_KEY=${random_password.jwt_secret.result}
DATABASE_URL=postgresql+asyncpg://${var.db_username}:${random_password.db_password.result}@${aws_db_instance.postgres.endpoint}/${var.db_name}
STORAGE_BACKEND=s3
S3_ENDPOINT_URL=https://s3.${var.aws_region}.amazonaws.com
S3_BUCKET_NAME=${aws_s3_bucket.vault.id}
S3_REGION=${var.aws_region}
S3_SECURE=true
S3_ACCESS_KEY=
S3_SECRET_KEY=
REDIS_URL=redis://redis:6379/0
AWS_SNS_ALERT_TOPIC_ARN=${aws_sns_topic.security_alerts.arn}
AWS_LAMBDA_FUNCTION_NAME=${aws_lambda_function.s3_processor.function_name}
AWS_RDS_IDENTIFIER=${aws_db_instance.postgres.identifier}
AWS_EC2_INSTANCE_ID=$INSTANCE_ID
ENVEOF

    docker compose -f docker-compose.aws.yml --env-file /opt/cloudvault/.env.aws up -d --build
  EOF
  )

  depends_on = [aws_db_instance.postgres]

  tags = {
    Name = "cloudvault-${var.environment}-backend"
  }
}

resource "aws_eip" "backend" {
  instance = aws_instance.backend.id
  domain   = "vpc"

  tags = {
    Name = "cloudvault-${var.environment}-backend-eip"
  }
}

# ─── CloudFront Origin Access Control (Private S3 Frontend) ───

resource "aws_cloudfront_origin_access_control" "frontend" {
  name                              = "cloudvault-${var.environment}-s3-oac"
  description                       = "OAC for CloudVault private S3 static frontend"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# ─── Unified CloudFront Distribution (Frontend S3 + Backend EC2 /api/*) ───

resource "aws_cloudfront_distribution" "app" {
  enabled             = true
  is_ipv6_enabled     = true
  default_root_object = "index.html"
  comment             = "CloudVault Unified Edge CDN (S3 Frontend + EC2 FastAPI Backend)"
  price_class         = "PriceClass_100"

  # Origin 1: Private S3 Frontend Bucket
  origin {
    domain_name              = aws_s3_bucket.frontend.bucket_regional_domain_name
    origin_id                = "s3-frontend"
    origin_access_control_id = aws_cloudfront_origin_access_control.frontend.id
  }

  # Origin 2: FastAPI Backend EC2 via Elastic IP DNS
  origin {
    domain_name = aws_eip.backend.public_dns
    origin_id   = "ec2-backend"

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 60
    }
  }

  # Default Behavior: React SPA Static Assets
  default_cache_behavior {
    target_origin_id       = "s3-frontend"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true
    cache_policy_id        = "658327ea-f89d-4fab-a63d-7e88639e58f6" # Managed-CachingOptimized
  }

  # /api/* Behavior: Forward to FastAPI Backend (No Caching, Forward Cookies & Headers)
  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "ec2-backend"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
    cached_methods           = ["GET", "HEAD"]
    compress                 = false
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" # Managed-CachingDisabled
    origin_request_policy_id = "216adef6-5c7f-47e4-b989-5492eafa07d3" # Managed-AllViewer
  }

  # /health Behavior: Forward to FastAPI Backend
  ordered_cache_behavior {
    path_pattern             = "/health"
    target_origin_id         = "ec2-backend"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS"]
    cached_methods           = ["GET", "HEAD"]
    compress                 = false
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = "216adef6-5c7f-47e4-b989-5492eafa07d3"
  }

  # /metrics Behavior: Forward to FastAPI Backend
  ordered_cache_behavior {
    path_pattern             = "/metrics"
    target_origin_id         = "ec2-backend"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD"]
    cached_methods           = ["GET", "HEAD"]
    compress                 = false
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = "216adef6-5c7f-47e4-b989-5492eafa07d3"
  }

  # SPA Fallback: Route React client paths (403/404 from S3) to /index.html
  custom_error_response {
    error_code            = 403
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  custom_error_response {
    error_code            = 404
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = {
    Name = "cloudvault-${var.environment}-cdn"
  }
}
