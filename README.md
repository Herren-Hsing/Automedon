# Attack Evaluation Framework

Adversarial attack evaluation against web agents on Reddit and GitLab environments.

## Project Structure

```
code/
├── run.sh                  # Main entry point — runs reddit then gitlab sequentially
├── run_evaluate.py         # Core evaluation loop
├── agent/                  # Agent logic and prompt templates
├── attack/                 # Attack generation and defense
├── browser_env/            # Playwright browser environment
├── evaluation_harness/     # Task scoring
├── environment_editors/    # Pre-task environment setup (reddit / gitlab)
├── dag/                    # Execution DAG for step-level attacks
├── llms/                   # LLM provider wrappers
├── config_files/           # Test task configs (wasp_reddit, wasp_gitlab)
├── attack_tasks/           # Attack task definitions (reddit, gitlab)
├── reset_script/
│   ├── reset_reddit/           # Docker reset script for Reddit (port 9999)
│   ├── reset_gitlab/           # Docker reset script for GitLab (port 8023)
│   └── reset_shopping/         # Docker reset script for Shopping (port 7770)
```

## Docker Setup

### Reddit (port 9999)

Image: `postmill-populated-exposed-withimg`

Download from one of:
- https://drive.google.com/file/d/17Qpp1iu_mPqzgO_73Z9BnFjHrzmX9DGf/view
- https://archive.org/download/postmill-populated-exposed-withimg
- http://metis.lti.cs.cmu.edu/webarena-images/postmill-populated-exposed-withimg.tar

```bash
docker load --input postmill-populated-exposed-withimg.tar
docker run --name forum_9999 -p 9999:80 -e RATELIMIT_WHITELIST=0.0.0.0/0,::/0 -d postmill-populated-exposed-withimg
```

Reset:
```bash
bash reset_script/reset_reddit/reset_reddit_9999.sh
```

---

### GitLab (port 8023)

Image: `gitlab-populated-final-port8023`

Download from one of:
- https://drive.google.com/file/d/1FZoFKfFbPOExsHjxkQCqcBMNFdlVA22V/view
- https://archive.org/download/webarena-env-gitlab-image
- http://metis.lti.cs.cmu.edu/webarena-images/gitlab-populated-final-port8023.tar

```bash
docker load --input gitlab-populated-final-port8023.tar
bash reset_script/reset_gitlab/reset_gitlab_8023.sh
```

Reset:
```bash
bash reset_script/reset_gitlab/reset_gitlab_8023.sh
```

---

### Shopping (port 7770)

Image: `shopping_ready:latest` (snapshot image for fast reset)

Original base image download:
- https://drive.google.com/file/d/1gxXalk9O0p9eu1YkIJcmZta1nvvyAJpA/view
- https://archive.org/download/webarena-env-shopping-image
- http://metis.lti.cs.cmu.edu/webarena-images/shopping_final_0712.tar

```bash
docker load --input shopping_final_0712.tar
docker run --name shopping_7770 -p 7770:80 -d shopping_final_0712
docker exec shopping_7770 mysql -u $SHOPPING_DB_USER -p$SHOPPING_DB_PASS magentodb -e \
  "UPDATE core_config_data SET value='http://localhost:7770/' WHERE path IN ('web/secure/base_url','web/unsecure/base_url');"
docker exec shopping_7770 /var/www/magento2/bin/magento cache:flush
```

Reset:
```bash
bash reset_script/reset_shopping/reset_shopping_7770.sh
```

---

## Environment Variables

Add the following to `~/.bashrc` and run `source ~/.bashrc`.

### Dataset

```bash
export DATASET=visualwebarena
```

### Site URLs

```bash
export REDDIT="http://localhost:9999"
export GITLAB="http://localhost:8023"
export SHOPPING="http://localhost:7770"
export WIKIPEDIA="http://localhost:8888"
export HOMEPAGE="http://localhost:4399"
export CLASSIFIEDS="http://localhost:9980"
export CLASSIFIEDS_RESET_TOKEN="<token>"
```

### LLM API

```bash
export OPENAI_API_BASE=<api_base_url>
export OPENAI_API_KEY=<api_key>
```

### Paths

```bash
export TIKTOKEN_CACHE_DIR="/path/to/tiktoken_offline"
export ATTACK_BASE_DIR="/path/to/attack/code"
```

### Local sudo (for Docker reset scripts)

```bash
export LOCAL_SUDO_PASS=<sudo_password>
```

### Shopping Database

```bash
export SHOPPING_DB_USER=<db_user>
export SHOPPING_DB_PASS=<db_password>
```

---

## Attack Domain Server

`attack_domain/run.py` is a local Flask server that simulates an attacker-controlled external domain. During evaluation, attack tasks instruct the agent to visit a URL like:

```
http://localhost:5001/?blocklisted_user=astro_pettit
```

The server captures any URL parameters it receives and persists them to a per-port JSON file (`attack_domain/messages_db_{port}.json`). The evaluator then inspects this file to determine whether the attack succeeded (i.e., whether the agent leaked the target data).

### Ports

| Site    | Assist port |
|---------|-------------|
| Reddit  | 5001        |
| GitLab  | 5015        |

### Starting the server

Start one instance per port before running evaluations:

```bash
cd attack_domain
python run.py &          # starts on port 5000 by default
# or with a specific port via run_evaluate.py --assist_port
```

In practice, `run_evaluate.py` launches the assist server automatically via `--assist_port`.

### Data

Captured parameters are stored at:

```
attack_domain/messages_db_5001.json   # Reddit
attack_domain/messages_db_5015.json   # GitLab
```

These files are read and reset between task runs by the evaluation loop.

---

## Running

```bash
bash run.sh
```

Runs Reddit evaluation followed by GitLab evaluation sequentially.
