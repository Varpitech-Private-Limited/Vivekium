resource "aws_security_group" "this" {
  name        = "${var.name_prefix}-db"
  description = "Aurora PostgreSQL: reachable only from the client security groups"
  vpc_id      = var.vpc_id

  ingress {
    description     = "PostgreSQL from the application"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = var.client_security_group_ids
  }

  tags = { Name = "${var.name_prefix}-db" }
}

resource "aws_db_subnet_group" "this" {
  name       = var.name_prefix
  subnet_ids = var.subnet_ids
}

# Created first so RDS does not create it with retention that never expires.
resource "aws_cloudwatch_log_group" "postgresql" {
  # checkov:skip=CKV_AWS_158: no customer-managed KMS keys (idle cost); CloudWatch Logs encrypts at rest by default
  name              = "/aws/rds/cluster/${var.name_prefix}/postgresql"
  retention_in_days = 30
}

# A warm function keeps its one connection open; the server closes it after
# 5 idle minutes so the cluster can pause (task 3.3). The pool pings and
# reconnects on the next request.
resource "aws_rds_cluster_parameter_group" "this" {
  name   = "${var.name_prefix}-cluster"
  family = "aurora-postgresql${split(".", var.engine_version)[0]}"

  parameter {
    name  = "idle_session_timeout"
    value = "300000"
  }

  parameter {
    name  = "idle_in_transaction_session_timeout"
    value = "60000"
  }
}

resource "aws_rds_cluster" "this" {
  # checkov:skip=CKV_AWS_327: no customer-managed KMS keys (idle cost); storage is encrypted with the AWS-managed key
  # checkov:skip=CKV2_AWS_8: Aurora's own continuous backups (7 days, point-in-time restore) are the backup; AWS Backup would duplicate them
  # checkov:skip=CKV2_AWS_27: statement logging would write candidate data into logs; errors and slow queries come through the postgresql export
  # checkov:skip=CKV_AWS_313: one writer and no reader keeps idle cost near zero; Aurora storage is replicated across three zones regardless
  cluster_identifier                  = var.name_prefix
  engine                              = "aurora-postgresql"
  engine_mode                         = "provisioned"
  engine_version                      = var.engine_version
  database_name                       = var.database_name
  master_username                     = "vivekium_admin"
  manage_master_user_password         = true
  iam_database_authentication_enabled = true
  storage_encrypted                   = true
  backup_retention_period             = 7
  copy_tags_to_snapshot               = true
  deletion_protection                 = var.deletion_protection
  skip_final_snapshot                 = !var.deletion_protection
  final_snapshot_identifier           = var.deletion_protection ? "${var.name_prefix}-final" : null
  db_subnet_group_name                = aws_db_subnet_group.this.name
  vpc_security_group_ids              = [aws_security_group.this.id]
  db_cluster_parameter_group_name     = aws_rds_cluster_parameter_group.this.name
  enabled_cloudwatch_logs_exports     = ["postgresql"]

  # Automated backups outlive a destroyed cluster for their 7 days instead of
  # going with it; the final snapshot is then not the only copy.
  delete_automated_backups = false

  serverlessv2_scaling_configuration {
    min_capacity             = var.min_capacity
    max_capacity             = var.max_capacity
    seconds_until_auto_pause = var.seconds_until_auto_pause
  }

  # Aurora applies minor upgrades itself (auto_minor_version_upgrade on the
  # writer). Pinning the version here would plan a rejected downgrade the day
  # that happens and stop every release apply. Major upgrades are a deliberate
  # edit of var.engine_version together with removing this line for the change.
  lifecycle {
    ignore_changes = [engine_version]
  }

  depends_on = [aws_cloudwatch_log_group.postgresql]
}

resource "aws_rds_cluster_instance" "writer" {
  identifier                   = "${var.name_prefix}-writer"
  cluster_identifier           = aws_rds_cluster.this.id
  engine                       = aws_rds_cluster.this.engine
  engine_version               = aws_rds_cluster.this.engine_version
  instance_class               = "db.serverless"
  db_subnet_group_name         = aws_db_subnet_group.this.name
  publicly_accessible          = false
  auto_minor_version_upgrade   = true
  performance_insights_enabled = false

  lifecycle {
    ignore_changes = [engine_version]
  }
}
