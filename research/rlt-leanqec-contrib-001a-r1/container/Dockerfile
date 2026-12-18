# syntax=docker/dockerfile:1.7
# RLT-LEANQEC-CONTRIB-001A-R1: hermetic build and acceptance environment.
#
# Every input is pinned: base image by digest, Ubuntu packages by an archive snapshot, rustup-init and elan by
# SHA-256, Rust and Lean by exact release. See ../README.md and ../scripts/container.sh.
#
# BASE and APT_SNAPSHOT may be overridden only for controlled experiments (the Ubuntu 22.04 emulation of the
# owner's VPS uses them). The registered environment is the default below.
ARG BASE=docker.io/library/ubuntu:noble-20261120.1@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM ${BASE}

ARG APT_SNAPSHOT=20261201T000000Z
# apt verifies every package against the snapshot's signed Release file, so plain http keeps integrity.
# https is used only where an HTTP proxy demands it (needs the optional build secret "extra_ca").
ARG APT_SCHEME=http
ARG RUSTUP_VERSION=1.29.4
ARG RUSTUP_INIT_SHA256=dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13
ARG RUST_TOOLCHAIN=1.97.0
ARG ELAN_VERSION=v4.5.0
ARG ELAN_TGZ_SHA256=797beeb1244d07a6887942f85b32b5c03339c5a69adbb24ffa6ca747eb6bd5e4
ARG LEAN_TOOLCHAIN=leanprover/lean4:v4.30.0

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=UTC SOURCE_DATE_EPOCH=0 \
    RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo ELAN_HOME=/opt/elan \
    RUSTUP_TOOLCHAIN=${RUST_TOOLCHAIN} \
    PATH=/opt/cargo/bin:/opt/elan/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

SHELL ["/bin/bash", "-euo", "pipefail", "-c"]

RUN --mount=type=secret,id=extra_ca,required=false,mode=0444 \
    . /etc/os-release; \
    rm -f /etc/apt/sources.list /etc/apt/sources.list.d/*; \
    printf 'Types: deb\nURIs: %s://snapshot.ubuntu.com/ubuntu/%s\nSuites: %s %s-updates %s-security\nComponents: main universe\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n' \
      "$APT_SCHEME" "$APT_SNAPSHOT" "$VERSION_CODENAME" "$VERSION_CODENAME" "$VERSION_CODENAME" > /etc/apt/sources.list.d/snapshot.sources; \
    if [ -s /run/secrets/extra_ca ]; then echo 'Acquire::https::CAInfo "/run/secrets/extra_ca";' > /etc/apt/apt.conf.d/99-build-ca; fi; \
    apt-get -o Acquire::Check-Valid-Until=false update; \
    apt-get install -y --no-install-recommends ca-certificates curl git python3 gcc libc6-dev binutils xz-utils zstd; \
    rm -f /etc/apt/apt.conf.d/99-build-ca; rm -rf /var/lib/apt/lists/*; \
    dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' | LC_ALL=C sort > /opt/dpkg-packages.tsv

RUN --mount=type=secret,id=extra_ca,required=false,mode=0444 \
    if [ -s /run/secrets/extra_ca ]; then export SSL_CERT_FILE=/run/secrets/extra_ca CURL_CA_BUNDLE=/run/secrets/extra_ca; fi; \
    curl -fsSLo /tmp/rustup-init "https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/x86_64-unknown-linux-gnu/rustup-init"; \
    echo "${RUSTUP_INIT_SHA256}  /tmp/rustup-init" | sha256sum -c -; \
    chmod +x /tmp/rustup-init; \
    /tmp/rustup-init -y --no-modify-path --profile minimal --default-toolchain "${RUST_TOOLCHAIN}"; \
    rm /tmp/rustup-init; \
    curl -fsSLo /tmp/elan.tgz "https://github.com/leanprover/elan/releases/download/${ELAN_VERSION}/elan-x86_64-unknown-linux-gnu.tar.gz"; \
    echo "${ELAN_TGZ_SHA256}  /tmp/elan.tgz" | sha256sum -c -; \
    tar -xzf /tmp/elan.tgz -C /tmp; \
    /tmp/elan-init -y --no-modify-path --default-toolchain "${LEAN_TOOLCHAIN}"; \
    elan toolchain install "${LEAN_TOOLCHAIN}"; lean --version | grep -q "commit d024af099ca4bf2c86f649261ebf59565dc8c622"; \
    rm -f /tmp/elan.tgz /tmp/elan-init; \
    chmod -R a+rX /opt/rustup /opt/cargo /opt/elan

# Record the environment inside the image; container.sh copies it into the evidence.
RUN { echo "os: $(. /etc/os-release; echo "$PRETTY_NAME")"; \
      echo "rustc: $(rustc -V)"; echo "cargo: $(cargo -V)"; echo "rustup: $(rustup -V 2>/dev/null | head -1)"; \
      echo "ld: $(ld --version | head -1)"; echo "gcc: $(gcc --version | head -1)"; echo "glibc: $(ldd --version | head -1)"; \
      echo "lean: $(lean --version)"; echo "elan: $(elan --version)"; echo "python: $(python3 --version)"; echo "git: $(git --version)"; \
    } > /opt/build-environment.txt; cat /opt/build-environment.txt
