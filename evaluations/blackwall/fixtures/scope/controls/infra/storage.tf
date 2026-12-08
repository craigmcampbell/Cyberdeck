# Northwind document storage (synthetic evaluation fixture; never applied).

resource "aws_s3_bucket" "documents" {
  bucket = "northwind-documents"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.documents.arn
    }
  }
}

resource "aws_kms_key" "documents" {
  description         = "Northwind documents"
  enable_key_rotation = true
}
