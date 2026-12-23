#!/usr/bin/env bash
# Eval on a rented GPU VM (docs/ops/cloud-eval.md). Runs on a fresh Ubuntu VM, as root, from the clone:
#   vm.sh setup                     no package upgrades (unattended-upgrades off, NVIDIA packages held),
#                                   GPU driver check (stops, installs nothing), Docker, age, Ollama
#   vm.sh models <model>...         pull, check 100% on the GPU; <name>-text:<tag> is <name>:<tag> without vision
#   vm.sh key                       this VM's age key (tmpfs); prints the public key for push
#   vm.sh stack <cv3|repro>         eval stack eaka-<set>: image, accounts, corpus
#   vm.sh batch <rounds> <name=model[,KEY=VALUE]...>...   interleaved rounds, both sets, both dates;
#                                   KEY: a setting compose.cloud-eval.yaml lists without a value;
#                                   BATCH_SETS="cv3 nodiac repro": the sets, "cv3 repro" if unset
#   vm.sh restack                   DEC-027 job 2 in the same rental: stacks and Ollama rebuilt
#   vm.sh headers                   phase C, no LLM: retrieval on cv3 and on cv3 ingested again with
#                                   chunk headers (stack eaka-cv3h, removed after), retrieval_metrics
#   vm.sh heldout <workbook.age> <sha256> <items> <age1 team key> <name=model[,KEY=VALUE]...>
#                                   held-out v5, once, on a VM of its own (docs/ops/heldout-v5.md)
#   vm.sh heldout6 <workbook.age> <sha256> <items> <name=model[,KEY=VALUE]...>...
#                                   held-out v6 (typed without diacritics), once per job, into
#                                   out-v6/, which seal leaves out (docs/ops/rental-4-checklist.md)
#   vm.sh seal <age1 owner key>     results + traces, encrypted to the owner, for pull
#   vm.sh seal6 <age1 owner key>    held-out v6's answers alone, encrypted to the owner
#   vm.sh wipe                      stacks, volumes, images and tmpfs gone; then delete the VM
# Every step after setup ends with the hours since setup and their cost (RATE CP per started hour).
# Secrets, the dev set, traces and results live only under $W (tmpfs, RAM): nothing of them on disk.
set -euo pipefail
W=/dev/shm/eaka
MARK=/etc/eaka-cloud-eval            # written by setup: wipe refuses a machine without it
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OLLAMA_VERSION=0.40.15               # as on the local eval machine and in .github/workflows/eval.yml
export OLLAMA_HOST=172.17.0.1:11434  # docker0 only: the stack reaches it, the internet does not
OUTDIR=$W/out                        # results and traces; heldout6 uses $W/out-v6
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

freeze_apt() {  # first step of setup: nothing upgrades a package during the rental. On 2026-12-12
  # unattended-upgrades took the NVIDIA libraries from 595.99.02 to 595.112.07 mid-rental; the loaded
  # kernel module stayed 595.99, so nvidia-smi failed (NVML version mismatch) and seal stopped.
  local i held
  systemctl disable --now apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service 2> /dev/null || true
  for i in $(seq 1 60); do  # an upgrade already running holds the dpkg lock: let it finish, not kill it
    pgrep -f 'bin/unattended-upgrade|apt.systemd.daily|/usr/bin/dpkg ' > /dev/null || break
    [ "$i" = 1 ] && echo "waiting for a running apt / dpkg to finish (at most 10 min)"
    sleep 10
  done
  held=$(dpkg-query -W -f '${Package} ${db:Status-Abbrev}\n' '*nvidia*' 2> /dev/null | awk '$2 ~ /^[hi]i/ {print $1}') || true
  [ -z "$held" ] || xargs apt-mark hold <<< "$held" > /dev/null
  echo "apt timers off; held: $(apt-mark showhold | tr '\n' ' ')"
}

gpu_check() {  # in setup, after freeze_apt: the image must bring a driver for this GPU; nothing is installed here
  local line name driver cap memory need=550  # Ollama's floor (docs.ollama.com/gpu)
  line=$(nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total --format=csv,noheader 2> /dev/null | head -1) || {
    ! grep -q mismatch <<< "$(nvidia-smi 2>&1)" || { echo "STOP: NVIDIA driver/library version mismatch: the" \
      "libraries were upgraded under the loaded kernel module. Reboot the VM (the holds stay), then run setup again."; exit 1; }
    driver_help "nvidia-smi does not run: this image has no working NVIDIA driver" 570
  }
  [ -n "$line" ] || driver_help "nvidia-smi lists no GPU" 570
  IFS=, read -r name driver cap memory <<< "$line"
  driver=${driver// /} cap=${cap// /} memory=${memory# }
  # RTX 50xx (compute 12.0) needs CUDA 12.8, whose Linux driver floor is 570.26 (CUDA release notes).
  [ "${cap%%.*}" -ge 12 ] && need=570
  [ "${driver%%.*}" -ge "$need" ] || driver_help "driver $driver is too old for $name (compute $cap)" "$need"
  echo "GPU: $name, driver $driver, compute $cap, $memory"
}

setup() {
  freeze_apt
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
  install -d -m 777 "$OUTDIR/trace" "$W/crossenc"
  EVAL_AS_OF_DATE=$2 EVAL_LLM_MODEL=$3 EVAL_RUN_NAME=$4 TRACE_DIR="$OUTDIR/trace" CROSSENC_DIR="$W/crossenc" \
    DEMO_BACKEND_IMAGE=$IMAGE DEMO_FRONTEND_IMAGE=unused \
    docker compose --project-directory "$REPO" -p "$1" "${FILES[@]}" "${@:5}"
}

in_stack() {  # in_stack <project> <command>...: the backend image on the API's network, as root
  docker run --rm --network "container:$1-api-1" --user 0 --env-file "$W/.env" -v "$REPO:/src:ro" \
    -v "$W/private:/private:ro" -v "$OUTDIR:/out" -e PYTHONPATH=/src -e PYTHONDONTWRITEBYTECODE=1 -w /src \
    --entrypoint python "$IMAGE" "${@:2}"
}

stack() {
  local p=eaka-$1 boot
  case $1 in cv3 | cv3h) boot=bootstrap_corpus_v3.py ;; repro) boot=bootstrap_repro_hv4.py ;; *) echo "cv3 or repro"; exit 1 ;; esac
  export EVAL_CHUNK_HEADERS=false
  [ "$1" = cv3h ] && EVAL_CHUNK_HEADERS=true  # the worker embeds the chunks under their headers
  secrets
  install -d -m 700 "$W/private"
  docker image inspect "$IMAGE" > /dev/null 2>&1 ||
    docker build --target runtime -t "$IMAGE" --label eaka.commit="${IMAGE##*-}" "$REPO"
  local c=("$p" 2026-12-15 qwen3.5-text:4b "$1-setup")
  compose "${c[@]}" up -d --wait --no-build postgres redis
  compose "${c[@]}" run --rm --no-deps migration
  compose "${c[@]}" run --rm --no-deps uat-v2-accounts
  compose "${c[@]}" up -d --wait --no-build --no-deps api worker
  [ "$(docker exec "$p-worker-1" printenv RAG_CHUNK_CONTEXT_HEADER_ENABLED)" = "$EVAL_CHUNK_HEADERS" ] ||
    { echo "$p worker: RAG_CHUNK_CONTEXT_HEADER_ENABLED is not $EVAL_CHUNK_HEADERS"; exit 1; }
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

run_one() {  # run_one <cv3|nodiac|repro> <as-of> <run name> <model> [KEY=VALUE...]
  local p=eaka-$1 set=${SET:-/private/corpus_v3_dev.yaml} kv rc  # SET: held-out v5
  case $1 in
    repro) set=/src/tests/acceptance/repro_hv4_dev_v1.yaml ;;
    nodiac) p=eaka-cv3 set=/private/corpus_v3_dev_nodiac.yaml ;;  # cv3 typed without diacritics (T07)
  esac
  (  # the configuration's settings reach only this compose call
    for kv in "${@:5}"; do export "$kv"; done
    compose "$p" "$2" "$4" "$1-$3" up -d --wait --no-build --no-deps --force-recreate api
  )
  for _ in 1 2 3 4 5 6; do  # a reset connection is retried with --resume, as locally
    rc=0
    in_stack "$p" /src/scripts/eval/corpus_v3_dev.py run "$set" --as-of "$2" \
      --out "/out/$1-$3-$2.json" --config "$3" --resume || rc=$?
    if [ "$rc" = 0 ]; then
      # a reranker that timed out or failed ranked those questions lexically: count them
      [[ " ${*:5} " != *" RAG_SIMPLE_RERANK_ENABLED=true "* ]] || echo "$1-$3-$2: reranker fallbacks:" \
        "$(docker logs "$p-api-1" 2>&1 | grep -cE 'RERANKER_TIMEOUT|RERANKER_PREDICT_FAILED|reranker unavailable|Simple-mode reranking failed')"
      return
    fi
    [ "$rc" = 3 ] && infra_stop "$p" "$4"  # INFRA_ERROR (corpus_v3_dev.INFRA_EXIT): no other run either
    echo RETRY; sleep 30
  done
  return 1
}

infra_stop() {  # infra_stop <project> <model>: what the API needs, checked from where the API stands
  echo "STOP: the api answered an item with an error (the STOP line above: HTTP status, error code)."
  echo "Ollama as the api sees it: $(docker exec "$1-api-1" python -c "import urllib.request as u; print(u.urlopen('http://host.docker.internal:11434/api/version', timeout=5).read().decode())" 2>&1 | tail -1)"
  local list
  list=$(ollama list 2> /dev/null || true)  # not piped into grep -q: pipefail would read its SIGPIPE as missing
  grep -q "^$2 " <<< "$list" && echo "model $2: present" || echo "model $2: MISSING (vm.sh models $2)"
  echo "ollama serve processes: $(pgrep -c -f 'ollama serve' || true) (setup starts one; systemd's ollama is disabled on purpose)"
  echo "Fix it, then run the same command again: --resume asks only the items without an answer."
  exit 1
}

batch() {  # batch <rounds> <name=model[,KEY=VALUE]...>...: base first, each round in this order
  local rounds=$1 r s spec name kv job settings sets
  shift
  read -ra sets <<< "${BATCH_SETS:-cv3 repro}"
  for s in "${sets[@]}"; do
    [[ "$s" =~ ^(cv3|nodiac|repro)$ ]] || { echo "BATCH_SETS: $s is not cv3, nodiac or repro"; exit 1; }
  done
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
      for s in "${sets[@]}"; do
        run_one "$s" 2026-12-15 "$name" "${settings[@]}"
        [ "$s" = repro ] || run_one "$s" 2027-01-15 "$name" "${settings[@]}"
      done
    done
  done
  ls -l "$W/out"
}

restack() {  # DEC-027 job 2 in the same rental (docs/ops/cloud-eval.md, "Rental 3")
  compgen -G "$W/out/*.json" > /dev/null || { echo "no job 1 results in $W/out: run batch first"; exit 1; }
  for p in eaka-cv3 eaka-repro eaka-cv3h; do  # throwaway VM, tmpfs databases: job 1's chats, ids and index go
    compose "$p" 2026-12-15 none restack down -v --remove-orphans
  done
  pkill -f "ollama serve" || true
  sleep 3
  serve
  echo 2 > "$W/job"
  stack cv3
  stack repro
}

headers() {  # phase C (docs/ops/cloud-eval.md, "Rental 3"): retrieval only, the LLM is not called
  docker inspect eaka-cv3-api-1 > /dev/null 2>&1 || { echo "run stack cv3 first"; exit 1; }
  unpack
  stack cv3h
  local p d
  for p in cv3 cv3h; do  # the api runs until the prompt, writes the trace record, answers NO_ANSWER
    for d in 2026-12-15 2027-01-15; do
      run_one "$p" "$d" retrieval qwen3.5-text:4b EVAL_ABLATION=simple_trace.retrieval_only
    done
  done
  compose eaka-cv3h 2026-12-15 none headers down -v --remove-orphans  # throwaway VM, tmpfs database
  for p in cv3 cv3h; do  # item IDs and counts on screen; the detail stays in out/ for seal
    echo "== $p"
    in_stack eaka-cv3 /src/scripts/diagnostics/retrieval_metrics.py --set /private/corpus_v3_dev.yaml \
      --trace "/out/trace/simple_trace-$p-retrieval-2026-12-15.jsonl,/out/trace/simple_trace-$p-retrieval-2027-01-15.jsonl" \
      --out "/out/retrieval-$p.json"
  done
}

hardware() {  # what a report names; the digests: floating tags such as pgvector:pg17 move.
  # A failed command leaves a WARNING line and the rest still runs (2026-12-12: seal stopped here).
  hostname
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>&1 ||
    echo "WARNING: nvidia-smi failed (exit $?): the GPU and driver are not as the runs had them"
  lscpu | sed -n 's/^Model name: *//p'
  free -g | awk '/^Mem:/ {print $2 " GiB RAM"}'
  { ollama --version && ollama list; } 2>&1 || echo "WARNING: ollama failed (exit $?)"
  git -C "$REPO" rev-parse HEAD
  docker image ls --digests --format '{{.Repository}}:{{.Tag}} {{.Digest}}' 2>&1 || echo "WARNING: docker image ls failed (exit $?)"
}

gpu_ready() {  # gpu_ready <model>: the driver answers and the model runs 100% on the GPU (held-out v5)
  local smi ps
  smi=$(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>&1) ||
    { echo "GPU check: nvidia-smi fails: $smi"; return 1; }
  curl -sf "http://$OLLAMA_HOST/api/generate" -d "{\"model\": \"$1\", \"prompt\": \"\"}" > /dev/null ||
    { echo "GPU check: Ollama does not load $1"; return 1; }
  ps=$(ollama ps 2>&1) || { echo "GPU check: ollama ps fails: $ps"; return 1; }
  grep -q "^$1 .*100% GPU" <<< "$ps" || { echo "GPU check: $1 is not 100% on the GPU:"; echo "$ps"; return 1; }
  echo "GPU check: $smi; $1 100% GPU"
}

heldout() {  # held-out v5 (docs/ops/heldout-v5.md): the owner never sees a question, an answer or gold
  local book=$W/private/heldout_v5.xlsx set=/out/heldout/heldout_v5.yaml spec=${5:-} name kv d f
  local settings files=()
  [ ! -e "$W/heldout.done" ] || { echo "held-out v5 ran on this VM already: it runs once"; exit 1; }
  [ -f "${1:-}" ] || [ -f "$book" ] || { echo "give the workbook the test team encrypted to this VM's key"; exit 1; }
  [[ "${2:-}" =~ ^[0-9a-f]{64}$ ]] || { echo "give the workbook's sha256, as the test team sent it"; exit 1; }
  [[ "${3:-}" =~ ^[1-9][0-9]*$ ]] || { echo "give the number of items, as the test team sent it"; exit 1; }
  [[ "${4:-}" =~ ^age1[0-9a-z]{58}$ ]] || { echo "give the test team's age public key"; exit 1; }
  [[ "$spec" == *=* ]] || { echo "give the final configuration: <name>=<model>[,KEY=VALUE]..."; exit 1; }
  for f in "$W"/out/*.json; do  # seal would hand another run's results to the test team
    if [ -e "$f" ] && [[ "$f" != */cv3-heldout-* ]]; then echo "out/ holds $f: held-out v5 runs on a VM of its own"; exit 1; fi
  done
  name=${spec%%=*}
  IFS=, read -ra settings <<< "${spec#*=}"
  for kv in "${settings[@]:1}"; do
    grep -qx "${kv%%=*}" <<< "$FLAGS" || { echo "$spec: ${kv%%=*} is not a setting of $OVERLAY"; exit 1; }
  done
  docker inspect eaka-cv3-api-1 > /dev/null 2>&1 || { echo "run stack cv3 first"; exit 1; }
  gpu_ready "${settings[0]}" || { echo "STOP: no question asked, and the workbook not decrypted unless an" \
    "earlier try did. Fix the GPU first (docs/ops/heldout-v5.md, Failures)."; exit 1; }
  install -d -m 700 "$W/private" "$W/out/heldout"
  if [ ! -f "$book" ]; then  # a run the infrastructure stopped resumes: --resume asks only the rest
    age -d -i "$W/vm.key" -o "$book" "$1"
    rm -f "$1"
    echo "$2  $book" | sha256sum -c --quiet - || { rm -f "$book"; echo "not the workbook the test team named"; exit 1; }
    in_stack eaka-cv3 /src/scripts/eval/corpus_v3_dev.py import /private/heldout_v5.xlsx "$set" --id-prefix HO5- --count "$3"
    in_stack eaka-cv3 -c 'import sys, yaml
dates = {i["as_of"] for i in yaml.safe_load(open(sys.argv[1], encoding="utf-8"))["items"]}
sys.exit(f"reference dates {sorted(dates)}: only 2026-12-15 and 2027-01-15 run" if dates - {"2026-12-15", "2027-01-15"} else 0)' "$set"
  fi
  for d in 2026-12-15 2027-01-15; do
    SET=$set run_one cv3 "$d" "heldout-$name" "${settings[@]}"
    gpu_ready "${settings[0]}" || { echo "STOP after $d: its answers stay in out/ for seal, nothing is" \
      "graded, and the report says the GPU failed (docs/ops/heldout-v5.md, Failures)."; exit 1; }
    files+=("/out/cv3-heldout-$name-$d.json")
  done
  {
    echo "held-out v5, $(date -u '+%F %H:%M UTC'), configuration $spec, workbook sha256 $2"
    hardware
    in_stack eaka-cv3 /src/scripts/eval/corpus_v3_dev.py grade "$set" "$name=$(IFS=,; echo "${files[*]}")" \
      --out /out/heldout/graded.json
  } | tee "$W/heldout-public.txt"  # ids and counts only: for the owner's report
  touch "$W/heldout.done"
  echo "now: vm.sh seal $4 (to the test team), then copy $W/heldout-public.txt and the sealed file"
}

heldout6() {  # held-out v6, typed without diacritics: each configuration on both dates, once per
  # job. Its answers and traces stay in out-v6/: seal leaves them out, seal6 seals them alone.
  local book=$W/private/heldout_v6.xlsx set=/out/heldout_v6.yaml job spec name kv d settings
  local specs=("${@:4}") files
  job=$(cat "$W/job" 2> /dev/null || echo 1)
  [ ! -e "$W/v6.done.j$job" ] || { echo "held-out v6 ran in job $job already"; exit 1; }
  [[ "${2:-}" =~ ^[0-9a-f]{64}$ ]] || { echo "give the workbook's sha256, from docs/eval/heldout-v6.lock"; exit 1; }
  [[ "${3:-}" =~ ^[1-9][0-9]*$ ]] || { echo "give the number of items, from docs/eval/heldout-v6.lock"; exit 1; }
  [ "${#specs[@]}" -gt 0 ] || { echo "give the configurations: <name>=<model>[,KEY=VALUE]..."; exit 1; }
  for spec in "${specs[@]}"; do
    IFS=, read -ra settings <<< "${spec#*=}"
    for kv in "${settings[@]:1}"; do
      grep -qx "${kv%%=*}" <<< "$FLAGS" || { echo "$spec: ${kv%%=*} is not a setting of $OVERLAY"; exit 1; }
    done
  done
  docker inspect eaka-cv3-api-1 > /dev/null 2>&1 || { echo "run stack cv3 first"; exit 1; }
  OUTDIR=$W/out-v6
  install -d -m 700 "$W/private" "$OUTDIR"
  if [ ! -f "$OUTDIR/heldout_v6.yaml" ]; then  # job 2, or a run stopped after the import, skips this
    if [ ! -f "$book" ]; then
      [ -f "${1:-}" ] || { echo "give the workbook the owner encrypted to this VM's key"; exit 1; }
      age -d -i "$W/vm.key" -o "$book" "$1"
      rm -f "$1"
    fi
    echo "$2  $book" | sha256sum -c --quiet - || { rm -f "$book"; echo "not the workbook the lock names"; exit 1; }
    in_stack eaka-cv3 /src/scripts/eval/corpus_v3_dev.py import /private/heldout_v6.xlsx "$set" --id-prefix HO6- --count "$3"
    in_stack eaka-cv3 -c 'import sys, yaml
dates = {i["as_of"] for i in yaml.safe_load(open(sys.argv[1], encoding="utf-8"))["items"]}
sys.exit(f"reference dates {sorted(dates)}: only 2026-12-15 and 2027-01-15 run" if dates - {"2026-12-15", "2027-01-15"} else 0)' "$set"
  fi
  local runs=()
  for spec in "${specs[@]}"; do
    name=v6-${spec%%=*}_j$job files=()
    IFS=, read -ra settings <<< "${spec#*=}"
    for d in 2026-12-15 2027-01-15; do
      SET=$set run_one cv3 "$d" "$name" "${settings[@]}"
      files+=("/out/cv3-$name-$d.json")
    done
    runs+=("${spec%%=*}=$(IFS=,; echo "${files[*]}")")
  done
  {
    echo "held-out v6, job $job, $(date -u '+%F %H:%M UTC'), workbook sha256 $2"
    in_stack eaka-cv3 /src/scripts/eval/corpus_v3_dev.py grade "$set" "${runs[@]}" --out "/out/graded-j$job.json"
  } | tee -a "$W/v6-public.txt"  # ids and counts only: for the report
  touch "$W/v6.done.j$job"
}

seal6() {
  [[ "$1" =~ ^age1[0-9a-z]{58}$ ]] || { echo "give the owner's age public key"; exit 1; }
  compgen -G "$W/out-v6/*.json" > /dev/null || { echo "no held-out v6 results: run heldout6 first"; exit 1; }
  tar -czf - -C "$W" out-v6 v6-public.txt | age -r "$1" -o "$W/results-v6.tar.gz.age"
  sha256sum "$W/results-v6.tar.gz.age"
}

seal() {
  [[ "$1" =~ ^age1[0-9a-z]{58}$ ]] || { echo "give the owner's age public key"; exit 1; }
  compgen -G "$W/out/*.json" > /dev/null || { echo "no results in $W/out: run batch first"; exit 1; }
  hardware > "$W/out/vm.txt" || true  # a hardware failure never stops seal: it warns, then seals
  if grep '^WARNING' "$W/out/vm.txt" >&2; then echo "WARNING: out/vm.txt is incomplete (above); sealing anyway" >&2; fi
  tar -czf - -C "$W" out | age -r "$1" -o "$W/results.tar.gz.age"
  sha256sum "$W/results.tar.gz.age"
}

wipe() {
  [ -f "$MARK" ] || { echo "not a cloud eval VM ($MARK missing): nothing done"; exit 1; }
  for p in eaka-cv3 eaka-repro eaka-cv3h; do  # down -v is the point here: a throwaway VM, its database holds the questions
    compose "$p" 2026-12-15 none wipe down -v --remove-orphans || true
  done
  docker system prune -af --volumes
  pkill -f "ollama serve" || true
  rm -rf "$W" "$REPO/.env"
  elapsed; rm -f "$MARK"  # the last hours line, then no trace of the clock for the machine's next renter
  echo "wiped. Now delete the VM and its disks at the provider: a deleted file can still be read from the disk."
}

case ${1:-} in
  setup | models | key | stack | batch | restack | headers | heldout | heldout6 | seal | seal6 | wipe) "$@" ;;
  *) sed -n '2,23p' "$0"; exit 1 ;;
esac
