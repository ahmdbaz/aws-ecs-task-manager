# Task Manager API — ECS Fargate + Terraform

A containerized REST API for managing tasks, deployed on AWS ECS Fargate
with infrastructure fully provisioned using Terraform. No servers to manage —
just a Docker container running on Fargate behind a Load Balancer.

## Architecture
<img width="983" height="1601" alt="225e9ca2-75cf-4cea-8bc2-0519b7ed9949" src="https://github.com/user-attachments/assets/903e6817-1180-4aa6-8044-f623d5b03fc6" />

## Services Used
- ECR — stores the Docker image
- ECS Fargate — runs the container, no EC2 to manage
- ALB — Application Load Balancer, single entry point
- RDS PostgreSQL — database in private subnet
- VPC — custom network with public and private subnets
- CloudWatch — container logs
- IAM — ECS task execution role
- Terraform — all infrastructure as code

## Live API
http://task-manager-alb-1330995536.eu-central-1.elb.amazonaws.com

## API Endpoints
POST /register        → create account
POST /login           → returns JWT token
GET  /tasks           → get all your tasks
GET  /tasks?status=pending → filter by status
POST /tasks           → create a task
PUT  /tasks/:id       → update a task
DELETE /tasks/:id     → delete a task
GET  /health          → health check

## How to Deploy

### Prerequisites
- AWS CLI configured
- Docker installed
- Terraform installed

### 1. Build and push Docker image
```bash
docker build -t task-manager ./app
aws ecr get-login-password --region eu-central-1 | docker login --username AWS --password-stdin 025557560412.dkr.ecr.eu-central-1.amazonaws.com
docker tag task-manager:latest 025557560412.dkr.ecr.eu-central-1.amazonaws.com/task-manager:latest
docker push 025557560412.dkr.ecr.eu-central-1.amazonaws.com/task-manager:latest
```

### 2. Provision infrastructure
```bash
cd terraform
terraform init
terraform apply
```

Terraform will prompt for:
- `db_password` — RDS master password
- `jwt_secret` — JWT signing secret

After apply, the ALB URL is printed automatically.

### 3. Destroy everything
```bash
terraform destroy
```

## How It Works
1. Flask app is packaged into a Docker container
2. Container image is pushed to ECR
3. Terraform creates the full infrastructure — VPC, subnets, security groups, RDS, ECS cluster, task definition, ALB
4. ECS Fargate pulls the image from ECR and runs it
5. ALB routes traffic to the running container
6. Container connects to RDS PostgreSQL in the private subnet
7. CloudWatch collects all container logs automatically

## Security
- RDS in private subnet — no direct internet access
- ECS only accepts traffic from ALB security group
- RDS only accepts traffic from ECS security group
- JWT tokens expire in 24 hours
- Passwords hashed with bcrypt
- Sensitive variables marked as sensitive in Terraform — never appear in logs

## What I Learned
- How Docker containers work and how to write a Dockerfile
- How ECR stores and serves Docker images to ECS
- How ECS Fargate runs containers without managing servers
- How task definitions specify what container to run, with what resources and env vars
- How ALB health checks determine if a container is ready to receive traffic
- How Terraform provisions container infrastructure in the correct dependency order
- The difference between running an app directly on EC2 vs running it in a container

## Repo Structure
aws-ecs-task-manager/
├── app/
│   ├── app.py            ← Flask API
│   ├── requirements.txt
│   └── Dockerfile
└── terraform/
├── main.tf           ← all 22 AWS resources
├── variables.tf
└── outputs.tf

## Author
Made by Ahmed Mohammed Baz
