#!/usr/bin/env bash
# RLT-LEANQEC-CONTRIB-001A-R1: build the pinned image and run bootstrap + acceptance inside it.
#
#   bash research/rlt-leanqec-contrib-001a-r1/scripts/container.sh image
#   bash research/rlt-leanqec-contrib-001a-r1/scripts/container.sh run RUNDIR OUTDIR [--fresh-kernel]
#
# RUNDIR and OUTDIR must not exist. RUNDIR receives the work tree (tree/) and the container's home (home/: Mathlib
# cache, cargo registry); OUTDIR receives bootstrap.log, the acceptance evidence and container/ (image record).
# The repository is mounted read-only. The container runs as the calling user. Nothing outside RUNDIR and OUTDIR
# is written, apart from the image in the container engine's store.
#
# Environment (all optional):
#   RLT_R1_ENGINE    docker (default) or podman
#   RLT_R1_TAG       image tag (default rlt-leanqec-r1:001a-r1)
#   RLT_R1_BASE      same base image by digest from another registry, e.g. when Docker Hub rate-limits:
#                    mirror.gcr.io/library/ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
#                    (identity is the digest, which is checked; a different digest is refused)
#   RLT_R1_EXTRA_CA  CA bundle file for an HTTPS-intercepting proxy (passed as a build secret and mounted read-only)
#   HTTPS_PROXY      passed through when set; the container then uses the host network
# Exit: 0 accepted; 1 a check failed or was inconclusive; 3 checks could not run; 2/64/65 usage, image or bootstrap refused.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); R1=$(cd "$HERE/.." && pwd); REPO=$(cd "$R1/../.." && pwd)
ENGINE=${RLT_R1_ENGINE:-docker}; TAG=${RLT_R1_TAG:-rlt-leanqec-r1:001a-r1}
PINNED_DIGEST=sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
usage() { sed -n '2,22p' "$0" >&2; exit 64; }
net=(); pass=(); sec=()
if [ -n "${HTTPS_PROXY:-${https_proxy:-}}" ]; then
  net=(--network host); pass=(-e "HTTPS_PROXY=${HTTPS_PROXY:-$https_proxy}" -e "https_proxy=${HTTPS_PROXY:-$https_proxy}" -e "NO_PROXY=${NO_PROXY:-${no_proxy:-}}" -e "no_proxy=${NO_PROXY:-${no_proxy:-}}")
fi
if [ -n "${RLT_R1_EXTRA_CA:-}" ]; then
  sec=(--secret "id=extra_ca,src=$RLT_R1_EXTRA_CA")
  pass+=(-v "$RLT_R1_EXTRA_CA:/w/extra-ca.crt:ro" -e SSL_CERT_FILE=/w/extra-ca.crt -e GIT_SSL_CAINFO=/w/extra-ca.crt
         -e CARGO_HTTP_CAINFO=/w/extra-ca.crt -e CURL_CA_BUNDLE=/w/extra-ca.crt)
fi

image() {
  local args=(--build-arg "HTTPS_PROXY=${HTTPS_PROXY:-${https_proxy:-}}" --build-arg "https_proxy=${HTTPS_PROXY:-${https_proxy:-}}")
  [ -n "${RLT_R1_EXTRA_CA:-}" ] && args+=(--build-arg APT_SCHEME=https)
  if [ -n "${RLT_R1_BASE:-}" ]; then
    case $RLT_R1_BASE in *@"$PINNED_DIGEST") args+=(--build-arg "BASE=$RLT_R1_BASE") ;; *) echo "container.sh: RLT_R1_BASE must end in @$PINNED_DIGEST" >&2; exit 65 ;; esac
  fi
  DOCKER_BUILDKIT=1 "$ENGINE" build "${net[@]}" "${args[@]}" "${sec[@]}" -t "$TAG" "$R1/container"
  "$ENGINE" run --rm "$TAG" cat /opt/build-environment.txt
}

case ${1:-} in
  image) image ;;
  run)
    [ $# -ge 3 ] || usage
    for d in "$2" "$3"; do [ ! -e "$d" ] || { echo "container.sh: $d exists; use new directories" >&2; exit 65; }; done
    "$ENGINE" image inspect "$TAG" >/dev/null 2>&1 || image
    mkdir -p "$2/tree" "$2/home" "$3/container"
    RUN=$(cd "$2" && pwd); OUT=$(cd "$3" && pwd); shift 3
    "$ENGINE" image inspect "$TAG" > "$OUT/container/image-inspect.json"
    "$ENGINE" run --rm "$TAG" cat /opt/build-environment.txt > "$OUT/container/build-environment.txt"
    "$ENGINE" run --rm "$TAG" cat /opt/dpkg-packages.tsv > "$OUT/container/dpkg-packages.tsv"
    IMAGE_ID=$("$ENGINE" image inspect -f '{{.Id}}' "$TAG")
    user=(); [ "$ENGINE" = docker ] && user=(--user "$(id -u):$(id -g)")
    set +e
    "$ENGINE" run --rm "${net[@]}" "${pass[@]}" "${user[@]}" \
      -e HOME=/w/home -e CARGO_HOME=/w/home/.cargo -e RLT_R1_IMAGE="$TAG" -e RLT_R1_IMAGE_ID="$IMAGE_ID" -e RLT_R1_BASE="${RLT_R1_BASE:-default}" \
      -v "$REPO:/w/repo:ro" -v "$RUN/tree:/w/work" -v "$RUN/home:/w/home" -v "$OUT:/w/out" -w /w/repo "$TAG" \
      bash -c 'S=research/rlt-leanqec-contrib-001a-r1/scripts
               bash $S/bootstrap-r1.sh /w/work > /w/out/bootstrap.log 2>&1; b=$?; echo "bootstrap exit $b" >> /w/out/bootstrap.log
               bash $S/acceptance-r1.sh /w/work /w/out "$@" 2>&1 | tee /w/out/acceptance.log; a=${PIPESTATUS[0]}
               python3 $S/controls_r1.py /w/work /w/out/controls > /w/out/controls.log 2>&1; c=$?; tail -1 /w/out/controls.log
               printf "{\"bootstrap_exit\": %d, \"acceptance_exit\": %d, \"controls_exit\": %d}\n" $b $a $c > /w/out/run-status.json
               [ $b -ne 0 ] && exit $b; [ $a -ne 0 ] && exit $a; exit $c' r1 "$@"
    rc=$?
    set -e
    tail -3 "$OUT/bootstrap.log"; cat "$OUT/run-status.json" 2>/dev/null
    exit $rc ;;
  *) usage ;;
esac
