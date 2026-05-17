variable "aws_region" {
  default = "eu-central-1"
}

variable "account_id" {
  default = "025557560412"
}

variable "db_password" {
  description = "RDS master password"
  sensitive   = true
}

variable "jwt_secret" {
  description = "JWT secret key"
  sensitive   = true
}