ephemeral "aws_secretsmanager_random_password" "flask_secret_key" {
  password_length     = 64
  exclude_punctuation = true
}

resource "aws_secretsmanager_secret" "flask_secret_key" {
  name                    = "alsgit/flask-secret-key"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "flask_secret_key" {
  secret_id                = aws_secretsmanager_secret.flask_secret_key.id
  secret_string_wo         = ephemeral.aws_secretsmanager_random_password.flask_secret_key.random_password
  secret_string_wo_version = 1
}
