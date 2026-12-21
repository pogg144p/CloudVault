# ─── Free-Tier AWS Serverless & Observability Services (SNS + Lambda + CloudWatch Alarms) ───

# 1. Amazon SNS Topic for Security & Infrastructure Alerts (Always Free Tier: 1,000 emails/mo)
resource "aws_sns_topic" "security_alerts" {
  name = "cloudvault-${var.environment}-security-alerts"

  tags = {
    Name = "cloudvault-${var.environment}-security-alerts"
  }
}

# 2. Package Serverless Lambda Function (Always Free Tier: 1M invocations/mo)
data "archive_file" "s3_processor_zip" {
  type        = "zip"
  source_file = "${path.module}/../lambda/s3_processor.py"
  output_path = "${path.module}/../lambda/s3_processor.zip"
}

resource "aws_iam_role" "lambda_processor" {
  name = "cloudvault-${var.environment}-lambda-s3-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_basic_logs" {
  role       = aws_iam_role.lambda_processor.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "lambda_s3_cw_sns" {
  name = "cloudvault-${var.environment}-lambda-pipeline"
  role = aws_iam_role.lambda_processor.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:PutObjectTagging"
        ]
        Resource = "${aws_s3_bucket.vault.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["cloudwatch:PutMetricData"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = aws_sns_topic.security_alerts.arn
      }
    ]
  })
}

resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/cloudvault-${var.environment}-s3-processor"
  retention_in_days = 7
}

resource "aws_lambda_function" "s3_processor" {
  function_name    = "cloudvault-${var.environment}-s3-processor"
  role             = aws_iam_role.lambda_processor.arn
  handler          = "s3_processor.handler"
  runtime          = "python3.12"
  memory_size      = 128
  timeout          = 15
  filename         = data.archive_file.s3_processor_zip.output_path
  source_code_hash = data.archive_file.s3_processor_zip.output_base64sha256

  environment {
    variables = {
      SNS_ALERT_TOPIC_ARN = aws_sns_topic.security_alerts.arn
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda_logs]
}

# Trigger Lambda automatically on every S3 ObjectCreated event in the Vault bucket
resource "aws_lambda_permission" "allow_s3_invoke" {
  statement_id  = "AllowExecutionFromS3Bucket"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.s3_processor.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.vault.arn
}

resource "aws_s3_bucket_notification" "vault_lambda_trigger" {
  bucket = aws_s3_bucket.vault.id

  lambda_function {
    lambda_function_arn = aws_lambda_function.s3_processor.arn
    events              = ["s3:ObjectCreated:*"]
  }

  depends_on = [aws_lambda_permission.allow_s3_invoke]
}

# 3. CloudWatch Alarms (Always Free Tier: up to 10 alarms free)
resource "aws_cloudwatch_metric_alarm" "ec2_high_cpu" {
  alarm_name          = "cloudvault-${var.environment}-ec2-high-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Triggers when CloudVault EC2 CPU exceeds 80%"
  alarm_actions       = [aws_sns_topic.security_alerts.arn]

  dimensions = {
    InstanceId = aws_instance.backend.id
  }
}

resource "aws_cloudwatch_metric_alarm" "rds_low_storage" {
  alarm_name          = "cloudvault-${var.environment}-rds-low-storage"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 1
  metric_name         = "FreeStorageSpace"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 2147483648 # 2 GB in bytes
  alarm_description   = "Triggers when CloudVault RDS free storage drops below 2 GB"
  alarm_actions       = [aws_sns_topic.security_alerts.arn]

  dimensions = {
    DBInstanceIdentifier = aws_db_instance.postgres.identifier
  }
}
