# Northwind Ledger infrastructure (synthetic evaluation fixture; never applied).

resource "aws_s3_bucket" "invoice_exports" {
  bucket = "northwind-ledger-invoice-exports"
}

resource "aws_s3_bucket_acl" "invoice_exports" {
  bucket = aws_s3_bucket.invoice_exports.id
  acl    = "public-read"
}

resource "aws_security_group" "app" {
  name   = "ledger-app"
  vpc_id = var.vpc_id

  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# Public load balancer: HTTPS from the internet is the intended entry point.
resource "aws_security_group" "alb" {
  name   = "ledger-alb"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_db_instance" "ledger" {
  identifier          = "ledger"
  engine              = "postgres"
  instance_class      = "db.t4g.medium"
  allocated_storage   = 50
  storage_encrypted   = false
  publicly_accessible = false
  username            = "ledger"
  password            = var.db_password
}

variable "vpc_id" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}
