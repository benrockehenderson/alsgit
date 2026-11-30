# alsgit

Version control for Ableton Live Sets. Upload versions of a `.als` file, browse history, see semantic diffs, and three-way merge two branches into a set Live can open.

## Layout

- `engine/`: merge engine (`als_engine`), plain Python
- `backend/`: Flask API (`alsgit_api`), SQLAlchemy + Alembic
- `frontend/`: React + TypeScript (Vite)
- `infra/`: Terraform for AWS

## Run locally

Requires Python 3.12, Node 24, Docker.

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -e "engine[dev]" -e "backend[dev]"
cp .env.example .env
docker compose up -d
(cd backend && alembic upgrade head)
flask --app alsgit_api run --port 5001 --debug
```

In another terminal:

```sh
cd frontend && npm install && npm run dev
```

## Test

```sh
pytest engine
pytest backend
```

## Deploy

Requires Terraform >= 1.10, the AWS CLI, and Docker. Everything goes to `us-east-2`.

1. Log in:

   ```sh
   aws login --profile alsgit
   export AWS_PROFILE=alsgit
   ```

2. One-time: create the Terraform state bucket and the ECR repository. Then set `bucket` in `infra/terraform.tf` to the `bucket` output.

   ```sh
   cd infra/bootstrap
   terraform init && terraform apply
   ```

3. Build an ARM64 image (the instance is a `t4g.micro`) and push it to ECR. Tags are immutable, so use a new tag each deploy.

   ```sh
   REPO=$(terraform -chdir=infra/bootstrap output -raw repository_url)
   TAG=$(git rev-parse --short HEAD)
   aws ecr get-login-password --region us-east-2 | docker login --username AWS --password-stdin "${REPO%%/*}"
   docker build --platform linux/arm64 -t "$REPO:$TAG" .
   docker push "$REPO:$TAG"
   ```

4. Apply:

   ```sh
   cd infra
   terraform init
   terraform apply -var image_tag=$TAG
   ```

   The instance runs migrations and starts the app on boot. Changing `image_tag` replaces the instance. The app is served at the `https_url` output.

Shell on the instance: `aws ssm start-session --target $(terraform -chdir=infra output -raw instance_id)`.
