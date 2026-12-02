# Deploying Kiola Messenger

This guide takes you from nothing to a running public application:

- the **frontend** on Vercel (HTTPS, from the `frontend` folder of the repository);
- the **backend** on one AWS EC2 instance (Ubuntu, x86_64, 2 vCPU, 8 GB) with Docker Compose;
- **Caddy** in front of the backend, with a free HTTPS certificate for a **DuckDNS** name.

```text
Browser ──HTTPS──> Vercel (Next.js) ──server routes──┐
   │                                                  │  https://<API host>/api/v1
   └────────────── CORS calls (sign in) ──────────────┤
                                                      v
                       EC2 instance  80/443 ──> caddy ──> backend ──> db, redis, minio
                                                       workers (ai, rag, default), beat
                       (only caddy is public; everything else is inside the Docker network)
```

Do the steps in order. Where a step needs a value from an earlier one, the guide says so.

Words used below: **API host** is your DuckDNS name (for example `kiola-messenger.duckdns.org`),
**VM IP** is the public (Elastic) IP of the EC2 instance, **Vercel origin** is the production address
of your Vercel project (for example `https://kiola-messenger.vercel.app`).

## 0. What you need

| Account | For | Cost |
| --- | --- | --- |
| AWS (free plan) | the instance | paid from the account credits, see below |
| DuckDNS (sign in with GitHub or Google) | the free `*.duckdns.org` name | free |
| Vercel (sign in with GitHub) | the frontend | free (Hobby) |
| GitHub | the repository | free |
| An LLM API key | the AI answers | your plan |

On your own computer: `git`, `ssh` and a terminal.

### The AWS credits decide how long it stays online

The application must stay online, for free for the judges, until the end of the judging period
(29 January 2027). On the AWS free plan the instance is paid from your **credits**: $100 when the
account is created, and up to $100 more at $20 for each of five activities (see **Explore AWS** in
the console).

| Item | Approximate cost |
| --- | --- |
| `m7i-flex.large` (2 vCPU, 8 GB), about $0.10 per hour (check the price on the launch screen), 24 hours a day for 8 weeks | $130 |
| 40 GB disk (gp3), public IPv4 address, data out | $10 to $15 |

That is about **$145**, so the first $100 are **not enough**. Do these before you rely on it:

1. **AWS Budgets** (create a monthly cost budget with an email alert): $20.
2. **Amazon EC2**: launch a throw-away `t3.micro` and terminate it: $20.
3. **AWS Lambda** (a function with a function URL): $20. Amazon RDS and Amazon Bedrock are the other two.

Check **Billing and Cost Management → Credits** (it can take 10 minutes to show). Aim for $160 or
more. If the credits run low (the console emails you at 50, 25 and 10 percent), **upgrade to the
paid plan** with a card: unused credits are kept for 12 months, and the instance keeps running.
If the free plan ends with the credits used up, the account must be upgraded to the paid plan to keep working (AWS gives 90 days to do it), so upgrade before that happens.

## 1. Create the instance (AWS)

1. Open the console in the region **Europe (Stockholm) `eu-north-1`**. On the free plan the project is
   tied to one region (the console says so: "Your project is assigned to Europe (Stockholm)"), and
   other regions need an upgrade of the plan. Open
   `https://eu-north-1.console.aws.amazon.com/ec2/home?region=eu-north-1` directly, or use the region
   name at the top right of the console. Keep the same region for every step below. If your project
   is assigned to another region, use that one: the steps are the same.
2. **EC2 → Launch instance**.
   - **Name**: `kiola`.
   - **Image (AMI)**: **Ubuntu Server 24.04 LTS**, architecture **64-bit (x86)**.
   - **Instance type**: **`m7i-flex.large`** (marked *Free plan eligible*). Do not choose a smaller
     one: the AI models need the memory.
   - **Key pair**: **Create new key pair**, name `kiola-key`, type **ED25519**, format **.pem**. The
     file is downloaded once. Keep it safe, and move it to `~/.ssh/kiola-key.pem`.
   - **Network settings → Edit**: keep the default VPC and subnet, **Auto-assign public IP: Enable**,
     and **Create security group** named `kiola-sg` with these inbound rules:

     | Type | Port | Source | For |
     | --- | --- | --- | --- |
     | SSH | 22 | **My IP** | SSH |
     | HTTP | 80 | Anywhere (`0.0.0.0/0`) | the certificate challenge and the redirect to HTTPS |
     | HTTPS | 443 | Anywhere (`0.0.0.0/0`) | HTTPS |

   - **Storage**: **40 GiB**, gp3. PyTorch, the images and the models need the room.
   - **Advanced details → Termination protection: Enable**, so the instance cannot be deleted by
     a wrong click.
3. **Launch instance** and wait until **Instance state** is *Running* and the status checks pass.

Nothing else is opened: PostgreSQL, Redis and MinIO are not published by the stack.

**Keep the IP.** **EC2 → Elastic IPs → Allocate Elastic IP address → Allocate**, then **Actions →
Associate Elastic IP address** and choose the `kiola` instance. This is the **VM IP**. An address
that is attached to a running instance costs the same as the automatic one.

If your own IP changes and SSH stops answering, edit the SSH rule of `kiola-sg` (**EC2 → Security
Groups**) and choose **My IP** again.

## 2. First login, updates and swap

On your computer (Windows PowerShell also works), make the key file private and log in:

```bash
# Linux and macOS
chmod 600 ~/.ssh/kiola-key.pem
ssh -i ~/.ssh/kiola-key.pem ubuntu@<VM IP>
```

```powershell
# Windows PowerShell: the key must be readable only by you, or ssh refuses it
icacls $HOME\.ssh\kiola-key.pem /inheritance:r /grant:r "$($env:USERNAME):R"
ssh -i $HOME\.ssh\kiola-key.pem ubuntu@<VM IP>
```

On the instance:

```bash
sudo apt-get update && sudo apt-get -y upgrade
sudo timedatectl set-timezone UTC

# A 4 GB swap file: it absorbs the peaks of the AI models.
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf
sudo sysctl --system

free -h        # Swap: 4.0Gi
```

## 3. Firewall of the instance

The firewall is the **security group** `kiola-sg` of Section 1. Ubuntu on AWS has no firewall rule
of its own that drops 80 or 443, so there is nothing more to open on the instance. Do not enable
`ufw` unless you also allow 22, 80 and 443.

## 4. Install Docker

```bash
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Log out and log in again (`exit`, then `ssh` again), then check:

```bash
docker --version
docker compose version
uname -m          # x86_64
```
## 5. The DuckDNS name

1. Go to <https://www.duckdns.org>, sign in, and create a **subdomain** (for example
   `kiola-demo`). Your **API host** is `kiola-messenger.duckdns.org`.
2. Set its **current ip** to the **VM IP** and press *update ip*. Copy your **token**.
3. Keep the address fresh with a small script on the VM. Replace `YOUR-SUBDOMAIN` (only the name,
   without `.duckdns.org`) and `YOUR-TOKEN`:

```bash
mkdir -p ~/duckdns && chmod 700 ~/duckdns
cat > ~/duckdns/duck.sh <<'EOF'
#!/usr/bin/env bash
curl -s "https://www.duckdns.org/update?domains=YOUR-SUBDOMAIN&token=YOUR-TOKEN&ip=" > ~/duckdns/duck.log
EOF
chmod 700 ~/duckdns/duck.sh
~/duckdns/duck.sh && cat ~/duckdns/duck.log        # OK
(crontab -l 2>/dev/null; echo '*/5 * * * * ~/duckdns/duck.sh >/dev/null 2>&1') | crontab -
```

4. Check that the name points to the VM (wait a minute if it does not yet):

```bash
sudo apt-get install -y dnsutils
dig +short kiola-messenger.duckdns.org        # the VM IP
```

## 6. Get the code on the VM

If the repository is **public**, clone it:

```bash
git clone https://github.com/ferraotarcizio/kiola-messenger.git ~/kiola
```

If it is **private**, give the VM a read-only key:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/kiola_deploy -N "" -C "kiola-deploy"
cat ~/.ssh/kiola_deploy.pub
```

Copy that line to GitHub: repository **Settings → Deploy keys → Add deploy key** (leave *Allow write
access* **unticked**). Then:

```bash
cat >> ~/.ssh/config <<'EOF'
Host github.com
  IdentityFile ~/.ssh/kiola_deploy
  IdentitiesOnly yes
EOF
chmod 600 ~/.ssh/config
ssh -T git@github.com            # "Hi ...! You've successfully authenticated" (type yes once)
git clone git@github.com:ferraotarcizio/kiola-messenger.git ~/kiola
```

A short name for the long command, used in the rest of this guide:

```bash
cd ~/kiola
echo "alias kc='docker compose --env-file ~/kiola/backend/.env -f ~/kiola/docker-compose.prod.yml'" >> ~/.bashrc
source ~/.bashrc
```

## 7. The frontend on Vercel (do this before the backend `.env`)

The backend needs the Vercel address for CORS, and the frontend needs the API host, so deploy the
frontend first.

1. In Vercel: **Add New → Project**, import the GitHub repository.
2. **Root Directory**: `frontend`. Framework: **Next.js** (detected). Leave the build command.
3. **Environment Variables** (Production):

   | Name | Value |
   | --- | --- |
   | `NEXT_PUBLIC_API_BASE_URL` | `https://kiola-messenger.duckdns.org/api/v1` (your API host) |
   | `NEXT_PUBLIC_TURNSTILE_SITE_KEY` | `1x00000000000000000000AA` (the public test key) or your own |

   These are read when the app is built: if you change one later, **redeploy**.
4. Press **Deploy**. When it ends, note the **production domain** (the Vercel origin).
5. **Settings → Deployment Protection**: set **Vercel Authentication** to **Disabled** for the
   production deployment, so the judges can open the link without a Vercel account.

## 8. The environment file

```bash
cd ~/kiola
cp backend/.env.production.example backend/.env
chmod 600 backend/.env
nano backend/.env
```

Fill in every value marked `set`, with these commands on the VM:

```bash
openssl rand -hex 24      # POSTGRES_PASSWORD, MINIO_ROOT_PASSWORD (one each)
openssl rand -hex 8       # MINIO_ROOT_USER
openssl rand -hex 32      # JWT_SECRET_KEY, SMS_WEBHOOK_SIGNING_SECRET (one each)
docker run --rm python:3.12-slim sh -c "pip install -q cryptography && python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
                          # PROVIDER_ENCRYPTION_KEY
```

Then set:

| Variable | Value |
| --- | --- |
| `API_HOST` | `kiola-messenger.duckdns.org` (no `https://`) |
| `PUBLIC_BASE_URL` | `https://kiola-messenger.duckdns.org` |
| `CORS_ALLOWED_ORIGINS` | the Vercel origin, for example `https://kiola-messenger.vercel.app` (no `/` at the end) |
| `OPERATOR_INVITATION_URL` | the Vercel origin followed by `/register/operator` |
| `DEMO_PLATFORM_ADMIN_*` | name, email and password of the platform administrator |
| `DEMO_HEALTH_PASSWORD`, `DEMO_AGRICULTURE_PASSWORD`, `DEMO_EDUCATION_PASSWORD` | one password for each demo institution (6 to 20 characters, at least one special character). Its administrator and two operators share it |

**Back up this file** (copy it to a safe place, not to Git). `PROVIDER_ENCRYPTION_KEY` encrypts
the LLM keys in the database: if you lose it, those keys cannot be read again.

## 9. First start

```bash
cd ~/kiola
kc config --quiet && echo "compose file OK"
kc up -d --build
```

The first build downloads and installs PyTorch and the other libraries. Expect
**10 to 25 minutes**. Watch it with `kc logs -f migrate backend` in another terminal.

(To try this stack on a development computer, first run `docker compose stop` for the development
stack: both files give the containers the same names. The two stacks never share data, because the
production project is called `kiola-prod`.)

When it ends:

```bash
kc ps
```

Expected: `kiola-database`, `kiola-redis`, `kiola-minio` and `kiola-backend` are **healthy**;
`kiola-migrate` is **exited (0)**; the workers, beat and `kiola-caddy` are **running**.

Caddy asks for the certificate on the first request. Check it:

```bash
curl -i https://kiola-messenger.duckdns.org/health        # HTTP/2 200  {"status":"ok"}
kc logs caddy | grep -i -E "certificate|obtained"     # a line saying the certificate was obtained
```

### Download the models once (so the first answer is not slow)

```bash
kc exec backend python -c "import os; from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer(os.environ['EMBEDDING_MODEL']); CrossEncoder(os.environ['RAG_RERANKER_MODEL']); print('models ready')"
```

They are stored in the `hf_cache` volume and survive restarts. The download is about 1.5 GB.

## 10. Create the demo accounts

```bash
kc exec backend python -m scripts.seed_demo
```

It creates the platform administrator and three demo institutions, each with an administrator and
two operators, a group with five contacts, and its test kit. The emails are fixed:

| Institution | Accounts (all `@kiola.demo`) | Use |
| --- | --- | --- |
| Demo Ministry of Health | `health.admin`, `health.operator1`, `health.operator2` | **give to the judges** |
| Demo Department of Agriculture | `agriculture.admin`, `agriculture.operator1`, `agriculture.operator2` | your own tests |
| Demo Education Office | `education.admin`, `education.operator1`, `education.operator2` | your own tests |

Expected: lines starting with `created` for each of them, and `existing test kit of ... (ensured)`.
Running it again prints `existing` lines and creates nothing. No password is printed.

To create your own platform administrator as well, pass the values for that one command (they are
not written to any file):

```bash
kc exec -e SUPER_ADMIN_NAME="Your Name" -e SUPER_ADMIN_EMAIL="you@example.org" \
        -e SUPER_ADMIN_PASSWORD='a strong password' backend python -m scripts.seed_super_admin
```

### Add the LLM key (once, for the three institutions)

1. Sign in on the Vercel address as the **platform administrator** (the one in `DEMO_PLATFORM_ADMIN_*`).
2. **AI models → Add**: name, the model, the API key and the **https** base URL of the provider.
   Mark it as **preferred**. The key is stored encrypted. Every institution without a model of its
   own uses this platform model, so one key serves the three demo institutions. An institution
   administrator sees only the models of their own institution, never this one.

### Upload a document (once, for each institution you want to demonstrate)

Sign in as the institution administrator (for the judges: `health.admin@kiola.demo`), open
**Documents → Add**, choose the group **Group Test 1** and upload a PDF. Wait for the status `ready`.
The virtual phones of the SMS simulator (Messages → Test) belong to *Group Test 1* and *Group Test 2*,
so the document must be in one of them. The other group of the institution (for health, *Community
Health Alerts*) only holds example contacts for the lists and the dashboard. Without a document,
every question is escalated to a person.

## 11. Check everything from outside

From your own computer, in the repository folder:

```bash
API_URL=https://kiola-messenger.duckdns.org \
FRONTEND_ORIGIN=https://kiola-messenger.vercel.app \
DEMO_EMAIL=health.admin@kiola.demo DEMO_PASSWORD='the health password' \
bash deploy/smoke_test.sh
```

Every line must start with `PASS` and the last line must say `All checks passed.` It checks the
health, the redirect to HTTPS, CORS for the Vercel origin and for another one, that the internal
ports are closed, and that a demo account signs in and opens the dashboard.

Then open the Vercel address and:

1. Sign in with the platform administrator and with the health administrator and one operator. Each
   role sees its own menu and dashboard. Sign in with the agriculture administrator and check that
   it sees none of the health data.
2. As the institution administrator, open **Messages → Test**: the SMS simulator (three virtual
   phones) is ready. Send a question from a phone and read the AI answer.

## 12. Operate it

All commands run in `~/kiola` on the VM.

| Task | Command |
| --- | --- |
| Status | `kc ps` and `docker stats --no-stream` |
| Logs of one service | `kc logs -f --tail 100 backend` (also `worker-ai`, `worker-rag`, `caddy`, `migrate`) |
| Restart one service | `kc restart worker-ai` |
| Apply a change of `backend/.env` | `kc up -d --force-recreate backend worker worker-ai worker-rag beat` |
| Update to the latest code | `git pull && kc up -d --build` |
| Stop everything (data stays) | `kc down` |
| Start again | `kc up -d` |

### Back up and restore

```bash
mkdir -p ~/backups

# Back up the database, the documents and the environment file.
kc exec -T db pg_dump -U kiola -d kiola --format=custom > ~/backups/kiola-$(date +%F).dump
docker run --rm -v kiola-prod_minio_data:/data -v ~/backups:/backup alpine \
  tar czf /backup/minio-$(date +%F).tgz -C /data .
cp ~/kiola/backend/.env ~/backups/env-$(date +%F) && chmod 600 ~/backups/env-$(date +%F)

# Restore the database from a dump (it replaces the current data).
kc exec -T db pg_restore -U kiola -d kiola --clean --if-exists < ~/backups/kiola-YYYY-MM-DD.dump
```

Copy the `~/backups` files off the VM (`scp`) now and then.

### Roll back

```bash
git log --oneline -5                  # pick the commit to return to
git checkout <commit>
kc up -d --build
```

A rollback of the code does not undo database migrations. If a migration must be undone, restore
the dump taken before the update.

## 13. Expected failures

| Symptom | Cause | Fix |
| --- | --- | --- |
| `InsufficientInstanceCapacity` when launching the instance | AWS has no `m7i-flex.large` free in that availability zone right now | Launch again and, under **Network settings → Subnet**, choose another availability zone of `eu-north-1`; or try again in a few minutes |
| `curl https://<API host>/health` times out | Port 80 or 443 is not open in the security group, or the DuckDNS name points to an old IP | **EC2 → Security Groups → `kiola-sg` → Inbound rules**: 80 and 443 from `0.0.0.0/0`. Check that the Elastic IP is attached and that `dig +short <API host>` gives it |
| Certificate is not issued; Caddy logs show an ACME error | The DuckDNS name does not point to the VM, or port 80 is closed | `dig +short <API host>` must give the VM IP; open port 80; then `kc restart caddy`. Let's Encrypt blocks a name after 5 failed tries in an hour: wait and retry |
| Browser console: **CORS policy** error | `CORS_ALLOWED_ORIGINS` is not exactly the Vercel origin (an `http://`, a `/` at the end, a preview address) | Fix it in `backend/.env`, then `kc up -d --force-recreate backend` |
| The Vercel page opens but sign-in shows a network error | `NEXT_PUBLIC_API_BASE_URL` is wrong, or was changed without a new deploy | Fix it in Vercel and **redeploy** |
| Vercel asks visitors to sign in to Vercel | Deployment Protection is on | Section 7, step 5 |
| `kiola-migrate` is **exited (1)** and nothing else starts | The migration failed | `kc logs migrate`; fix the cause (usually a wrong `POSTGRES_PASSWORD`, or an old volume made with another one: `kc down -v` deletes the volumes and starts from empty) |
| `kc up` says `Set POSTGRES_PASSWORD in backend/.env` | A required value is empty | Fill it in `backend/.env` |
| A worker restarts again and again; `docker inspect -f '{{.State.OOMKilled}}' kiola-worker-ai` says `true` | The container reached its memory limit | Check `free -h` (swap on?), set `RAG_MODEL_RESIDENCY=single` in `backend/.env` (one model at a time), or raise the limit of that service in `docker-compose.prod.yml` |
| The build stops with `no space left on device` | The disk is too small for the images, PyTorch and the models | Increase the volume (**EC2 → Volumes → Modify volume**, for example 60 GiB), then `sudo growpart /dev/nvme0n1 1 && sudo resize2fs /dev/root`, and run `kc build` again |
| The first AI answer takes a minute | The models were not downloaded yet | Run the command of Section 9 ("Download the models once") |
| SMS from the provider does not arrive | Webhook URL | Use the webhook URL shown on the provider screen; it starts with `PUBLIC_BASE_URL` |

## 14. Security checklist

- [ ] `backend/.env` is only on the VM, with mode `600`, and in your private backup.
- [ ] No secret is in the repository: run the project's `scan-secrets` hook, or
      `git grep -I -n -E "sk-[A-Za-z0-9]{20,}|BEGIN .*PRIVATE KEY"` before you make it public.
- [ ] The security group `kiola-sg` allows only 22 (from your IP), 80 and 443.
- [ ] `kc ps` shows ports only on `kiola-caddy`.
- [ ] The demo passwords are not used anywhere else.
- [ ] The LLM key was entered in the dashboard, not in a file.
