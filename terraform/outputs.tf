output "alb_url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "ecr_image" {
  value = "${var.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com/task-manager:latest"
}

output "rds_endpoint" {
  value = aws_db_instance.main.endpoint
}