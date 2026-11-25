import json
import os

import boto3
from sqlalchemy import make_url, text

from alsgit_api.db import make_engine


def test_password_comes_from_the_secret(aws):
    url = make_url(os.environ["TEST_DATABASE_URL"])
    secret = boto3.client("secretsmanager").create_secret(
        Name="db", SecretString=json.dumps({"username": url.username, "password": url.password})
    )
    engine = make_engine(url.set(password=None), secret["ARN"])
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1
    engine.dispose()
