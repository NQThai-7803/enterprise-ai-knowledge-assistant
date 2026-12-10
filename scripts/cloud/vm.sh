#!/usr/bin/env bash
# Eval on a rented GPU VM (docs/ops/cloud-eval.md). Runs on a fresh Ubuntu VM, as root, from the clone:
#   vm.sh setup                     GPU driver check first (stops, installs nothing), Docker, age, Ollama
#   vm.sh models <model>...         pull, check 100% on the GPU; <name>-text:<tag> is <name>:<tag> without vision
#   vm.sh key                       this VM's age key (tmpfs); prints the public key for push
#   vm.sh stack <cv3|repro>         eval stack eaka-<set>: image, accounts, corpus
#   vm.sh batch <rounds> <name=model[,KEY=VALUE]...>...   interleaved rounds, both sets, both dates;
#                                   KEY: a setting compose.cloud-eval.yaml lists without a value
#   vm.sh restack                   DEC-027 job 2 in the same rental: stacks and Ollama rebuilt
#   vm.sh seal <age1 owner key>     results + traces, encrypted to the owner, for pull
#   vm.sh wipe                      stacks, volumes, images and tmpfs gone; then delete the VM
# Every step after setup ends with the hours since setup and their cost (RATE CP per started hour).
# Secrets, the dev set, traces and results live only under $W (tmpfs, RAM): nothing of them on disk.
set -euo pipefail
W=/dev/shm/eaka
MARK=/etc/eaka-cloud-eval            # written by setup: wipe refuses a machine without it
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OLLAMA_VERSION=0.40.15               # as on the local eval machine and in .github/workflows/eval.yml
export OLLAMA_HOST=172.17.0.1:11434  # docker0 only: the stack reaches it, the internet does not
IMAGE=eaka-backend:cloud-$(git -C "$REPO" rev-parse --short HEAD)
FILES=(-f "$REPO/compose.yaml" -f "$REPO/compose.uat-corpus-v2.yaml" -f "$REPO/deploy/demo/compose.demo.yaml"
       -f "$REPO/scripts/cloud/compose.cloud-eval.yaml")
ROLES=(HR MANAGER STAFF OTHER LEGAL CEO PAYROLL HIRING INVESTIGATOR CHRO)  # bootstrap_corpus_v3.ACCOUNTS
RATE=${RATE:-16000}                  # EzyCloudX "DEV – AI", CP per started hour
OVERLAY=$REPO/scripts/cloud/compose.cloud-eval.yaml
FLAGS=$(sed -n 's/^      \([A-Z_]*\):$/\1/p' "$OVERLAY")  # the settings a configuration may set
[ "$(id -u)" = 0 ] || { echo "run as root (sudo -i)"; exit 1; }

elapsed() {  # after every step: hours since the first setup, so the owner knows when to delete the VM
  [ -s "$MARK" ] || return 0  # a rented machine may have booted long before the rental: no boot clock
  local start now
  start=$(cat "$MARK") now=$(date +%s)
  awk -v s=$((now - start)) -v r="$RATE" -v t="$(date -d "@$start" '+%F %H:%M')" 'BEGIN {
    h = int(s / 3600) + (s % 3600 > 0)
    printf "== %.2f h since setup (%s): %d started hours, %d CP at %d CP/h\n", s / 3600, t, h, h * r, r }'
}
trap elapsed EXIT

driver_help() {
  cat << EOF
STOP: $1. Nothing was installed or changed.
- Best: delete this VM and rent one whose image has the NVIDIA driver $2 or newer (ask EzyCloudX support).
- Or install it yourself, knowing it needs a reboot: 'ubuntu-drivers list --gpgpu', install the newest
  nvidia-driver-<version>-server-open it lists (>= $2), reboot, then run 'vm.sh setup' again.
EOF
  exit 1
}

gpu_check() {  # first step of setup: the image must bring a driver for this GPU; nothing is installed here
  local line name driver cap memory need=550  # Ollama's floor (docs.ollama.com/gpu)
  line=$(nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total --format=csv,noheader 2> /dev/null | head -1) ||
    driver_help "nvidia-smi does not run: this image has no working NVIDIA driver" 570
  [ -n "$line" ] || driver_help "nvidia-smi lists no GPU" 570
  IFS=, read -r name driver cap memory <<< "$line"
  driver=${driver// /} cap=${cap// /} memory=${memory# }
  # RTX 50xx (compute 12.0) needs CUDA 12.8, whose Linux driver floor is 570.26 (CUDA release notes).
  [ "${cap%%.*}" -ge 12 ] && need=570
  [ "${driver%%.*}" -ge "$need" ] || driver_help "driver $driver is too old for $name (compute $cap)" "$need"
  echo "GPU: $name, driver $driver, compute $cap, $memory"
}

setup() {
  gpu_check
  [ -s "$MARK" ] || date +%s > "$MARK"  # the rental's clock starts at the first setup; wipe removes it
  command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh
  apt-get update -qq && apt-get install -y -qq age git python3 > /dev/null
  command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=$OLLAMA_VERSION sh
  systemctl disable --now ollama 2>/dev/null || true
  serve
  ollama --version
}

serve() {  # the same server settings as CI (eval.yml); bound to docker0, which exists once Docker runs
  OLLAMA_CONTEXT_LENGTH=8192 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 \
    nohup ollama serve > /var/log/ollama-eval.log 2>&1 &
  for _ in $(seq 1 30); do curl -sf "http://$OLLAMA_HOST/api/version" && break; sleep 2; done
}

on_gpu() {  # loaded as the pipeline loads it (/v1 ignores num_ctx: the server's 8192), all on the GPU
  curl -sf "http://$OLLAMA_HOST/api/generate" -d "{\"model\": \"$1\", \"prompt\": \"\"}" > /dev/null
  ollama ps | grep "^$1 " || true
  ollama ps | grep "^$1 " | grep -q "100% GPU" || {
    echo "$1 does not fit in VRAM with 8192 context: see docs/ops/cloud-eval.md (VRAM)"; exit 1; }
  ollama stop "$1"
}

models() {
  for model in "$@"; do
    if [[ "$model" == *-text:* ]]; then  # as in .github/workflows/eval.yml
      base="${model/-text:/:}"
      ollama pull "$base"
      manifest="$HOME/.ollama/models/manifests/registry.ollama.ai/library/${base%%:*}/${base#*:}"
      proj=$(python3 -c "import json, sys; print(''.join(l['digest'].replace(':', '-') for l in json.load(open(sys.argv[1]))['layers'] if l['mediaType'].endswith('.projector')))" "$manifest")
      [ -n "$proj" ] || { echo "$base has no projector layer"; exit 1; }
      ollama show --modelfile "$base" | grep -v "$proj" > /tmp/text.Modelfile
      [ "$(grep -c '^FROM ' /tmp/text.Modelfile)" = 1 ]
      ollama create "$model" -f /tmp/text.Modelfile
      ! ollama show "$model" | grep -qE '^[[:space:]]+vision[[:space:]]*$' || { echo "$model still has vision"; exit 1; }
    else
      ollama pull "$model"
    fi
    on_gpu "$model"
  done
  ollama list
}

key() {
  install -d -m 700 "$W"
  [ -f "$W/vm.key" ] || age-keygen -o "$W/vm.key" 2>/dev/null
  age-keygen -y "$W/vm.key"
}

set_env() { if grep -q "^$1=" "$W/.env"; then sed -i "s|^$1=.*|$1=$2|" "$W/.env"; else echo "$1=$2" >> "$W/.env"; fi; }
password() { echo "Ev$(openssl rand -hex 12)!Aa1"; }

secrets() {  # the .env of deploy\demo\demo.ps1 init (the local eval stack's), with throwaway secrets
  [ -f "$W/.env" ] && return
  key > /dev/null
  sed -e "s/replace-with-a-long-random-secret-key/$(openssl rand -hex 32)/" \
      -e "s/change-me-for-local-development/$(openssl rand -hex 16)/g" "$REPO/.env.example" > "$W/.env"
  chmod 600 "$W/.env"
  set_env LLM_ENABLED true; set_env LLM_PROVIDER ollama
  set_env LLM_OLLAMA_KEEP_ALIVE 30m; set_env LLM_MAX_OUTPUT_TOKENS 512
  for role in ADMIN MANAGER STAFF; do set_env "UAT_${role}_PASSWORD" "$(password)"; done
  for role in "${ROLES[@]}"; do set_env "V3_${role}_PASSWORD" "$(password)"; done
  ln -sf "$W/.env" "$REPO/.env"
}

compose() {  # compose <project> <as-of> <model> <run name> <docker compose args>...
  install -d -m 777 "$W/out/trace" "$W/crossenc"
  EVAL_AS_OF_DATE=$2 EVAL_LLM_MODEL=$3 EVAL_RUN_NAME=$4 TRACE_DIR="$W/out/trace" CROSSENC_DIR="$W/crossenc" \
    DEMO_BACKEND_IMAGE=$IMAGE DEMO_FRONTEND_IMAGE=unused \
    docker compose --project-directory "$REPO" -p "$1" "${FILES[@]}" "${@:5}"
}

in_stack() {  # in_stack <project> <command>...: the backend image on the API's network, as root
  docker run --rm --network "container:$1-api-1" --user 0 --env-file "$W/.env" -v "$REPO:/src:ro" \
    -v "$W/private:/private:ro" -v "$W/out:/out" -e PYTHONPATH=/src -e PYTHONDONTWRITEBYTECODE=1 -w /src \
    --entrypoint python "$IMAGE" "${@:2}"
}

stack() {
  local p=eaka-$1 boot
  case $1 in cv3) boot=bootstrap_corpus_v3.py ;; repro) boot=bootstrap_repro_hv4.py ;; *) echo "cv3 or repro"; exit 1 ;; esac
  secrets
  install -d -m 700 "$W/private"
  docker image inspect "$IMAGE" > /dev/null 2>&1 ||
    docker build --target runtime -t "$IMAGE" --label eaka.commit="${IMAGE##*-}" "$REPO"
  local c=("$p" 2026-12-15 qwen3.5-text:4b "$1-setup")
  compose "${c[@]}" up -d --wait --no-build postgres redis
  compose "${c[@]}" run --rm --no-deps migration
  compose "${c[@]}" run --rm --no-deps uat-v2-accounts
  compose "${c[@]}" up -d --wait --no-build --no-deps api worker
  docker exec "$p-api-1" python -c "import urllib.request as u; print(u.urlopen('http://host.docker.internal:11434/api/version').read().decode())"
  in_stack "$p" "/src/scripts/eval/$boot"
}

unpack() {  # the dev set that push sent, encrypted to this VM's key
  [ -f "$W/private/corpus_v3_dev.yaml" ] && return
  age -d -i "$W/vm.key" "$W/private.tar.age" | tar -x -C "$W/private"
  rm -f "$W/private.tar.age"
}

crossenc() {  # crossenc <model>: the cross-encoder of RERANKER_PROVIDER=sentence_transformers, as eval.yml
  [ -n "$1" ] || { echo "a sentence_transformers configuration needs RERANKER_MODEL=<model>"; exit 1; }
  install -d "$W/crossenc"
  docker run --rm --user 0 -v "$W/crossenc:/crossenc" --entrypoint python "$IMAGE" -c '
import sys
from huggingface_hub import snapshot_download
skip = ["onnx/*", "openvino/*", "*.h5", "*.msgpack", "*.ot", "tf_model*", "flax_model*", "*.bin"]
print(snapshot_download(sys.argv[1], cache_dir="/crossenc", ignore_patterns=skip))' "$1"
  chmod -R a+rwX "$W/crossenc"
  du -sh "$W/crossenc"
}

run_one() {  # run_one <cv3|repro> <as-of> <run name> <model> [KEY=VALUE...]
  local p=eaka-$1 set=/private/corpus_v3_dev.yaml kv
  [ "$1" = repro ] && set=/src/tests/acceptance/repro_hv4_dev_v1.yaml
  (  # the configuration's settings reach only this compose call
    for kv in "${@:5}"; do export "$kv"; done
    compose "$p" "$2" "$4" "$1-$3" up -d --wait --no-build --no-deps --force-recreate api
  )
  for _ in 1 2 3 4 5 6; do  # a reset connection is retried with --resume, as locally
    if in_stack "$p" /src/scripts/eval/corpus_v3_dev.py run "$set" --as-of "$2" \
      --out "/out/$1-$3-$2.json" --config "$3" --resume; then
      # a reranker that timed out or failed ranked those questions lexically: count them
      [[ " ${*:5} " != *" RAG_SIMPLE_RERANK_ENABLED=true "* ]] || echo "$1-$3-$2: reranker fallbacks:" \
        "$(docker logs "$p-api-1" 2>&1 | grep -cE 'RERANKER_TIMEOUT|RERANKER_PREDICT_FAILED|reranker unavailable|Simple-mode reranking failed')"
      return
    fi
    echo RETRY; sleep 30
  done
  return 1
}

batch() {  # batch <rounds> <name=model[,KEY=VALUE]...>...: base first, each round in this order
  local rounds=$1 r spec name kv job settings
  shift
  job=$(cat "$W/job" 2> /dev/null || echo 1)
  for spec in "$@"; do  # every configuration checked before the first run
    IFS=, read -ra settings <<< "${spec#*=}"
    for kv in "${settings[@]:1}"; do
      grep -qx "${kv%%=*}" <<< "$FLAGS" || { echo "$spec: ${kv%%=*} is not a setting of $OVERLAY"; exit 1; }
    done
    if [[ ",${spec#*=}," == *",RERANKER_PROVIDER=sentence_transformers,"* ]]; then
      crossenc "$(sed -n 's/.*,RERANKER_MODEL=\([^,]*\).*/\1/p' <<< "$spec")"
    fi
  done
  unpack
  for r in $(seq 1 "$rounds"); do
    for spec in "$@"; do
      name=${spec%%=*}_j${job}_r$r
      IFS=, read -ra settings <<< "${spec#*=}"
      run_one cv3 2026-12-15 "$name" "${settings[@]}"
      run_one cv3 2027-01-15 "$name" "${settings[@]}"
      run_one repro 2026-12-15 "$name" "${settings[@]}"
    done
  done
  ls -l "$W/out"
}

restack() {  # DEC-027 job 2 in the same rental (docs/ops/cloud-eval.md, "Rental 3")
  compgen -G "$W/out/*.json" > /dev/null || { echo "no job 1 results in $W/out: run batch first"; exit 1; }
  for p in eaka-cv3 eaka-repro; do  # throwaway VM, tmpfs databases: job 1's chats, ids and index go
    compose "$p" 2026-12-15 none restack down -v --remove-orphans
  done
  pkill -f "ollama serve" || true
  sleep 3
  serve
  echo 2 > "$W/job"
  stack cv3
  stack repro
}

seal() {
  [[ "$1" =~ ^age1[0-9a-z]{58}$ ]] || { echo "give the owner's age public key"; exit 1; }
  compgen -G "$W/out/*.json" > /dev/null || { echo "no results in $W/out: run batch first"; exit 1; }
  { hostname; ollama --version; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; ollama list
    git -C "$REPO" rev-parse HEAD; docker image ls --digests --format '{{.Repository}}:{{.Tag}} {{.Digest}}'
  } > "$W/out/vm.txt"  # the digests: floating tags such as pgvector:pg17 move (2026-12-08: 0.8.7 -> 1.0.0)
  tar -czf - -C "$W" out | age -r "$1" -o "$W/results.tar.gz.age"
  sha256sum "$W/results.tar.gz.age"
}

wipe() {
  [ -f "$MARK" ] || { echo "not a cloud eval VM ($MARK missing): nothing done"; exit 1; }
  for p in eaka-cv3 eaka-repro; do  # down -v is the point here: a throwaway VM, its database holds the questions
    compose "$p" 2026-12-15 none wipe down -v --remove-orphans || true
  done
  docker system prune -af --volumes
  pkill -f "ollama serve" || true
  rm -rf "$W" "$REPO/.env"
  elapsed; rm -f "$MARK"  # the last hours line, then no trace of the clock for the machine's next renter
  echo "wiped. Now delete the VM and its disks at the provider: a deleted file can still be read from the disk."
}

case ${1:-} in
  setup | models | key | stack | batch | restack | seal | wipe) "$@" ;;
  *) sed -n '2,14p' "$0"; exit 1 ;;
esac
