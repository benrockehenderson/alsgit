output "instance_id" {
  value = aws_instance.app.id
}

output "app_url" {
  value = "http://${aws_instance.app.public_ip}"
}

output "https_url" {
  value = aws_apigatewayv2_api.app.api_endpoint
}

output "db_address" {
  value = aws_db_instance.main.address
}

output "db_secret_arn" {
  value = aws_db_instance.main.master_user_secret[0].secret_arn
}

output "blobs_bucket" {
  value = aws_s3_bucket.blobs.bucket
}
