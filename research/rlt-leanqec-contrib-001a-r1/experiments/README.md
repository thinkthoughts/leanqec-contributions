# Root-cause experiments (R2)

[`rca-experiments.json`](rca-experiments.json) holds every controlled build: environment, toolchain, command,
executable SHA-256, whether it equals the registered or the VPS digest, which ELF sections differ from the
registered executable, and the executable's `.comment` strings. One variable changes at a time.

## Environments

| Name | What it is |
|---|---|
| `host-noble` | the R1 machine itself, same image class as the 001A machine: Ubuntu 24.04.5, gcc-13 `13.3.0-6ubuntu2~24.04.1`, libc6-dev `2.39-0ubuntu8.12` |
| `noble-20261217` | container from `ubuntu:24.04@sha256:b70dd3c4…` with the 2026-12-17 Ubuntu archive snapshot: gcc-13 `…~24.04.2`, libc6-dev `…8.13` |
| `noble-20261201` | the registered R1 container (`../container/Dockerfile`, default arguments): same package versions as `host-noble` |
| `jammy-emulation` | the same Dockerfile with `BASE=ubuntu:22.04@sha256:f8094bc50f64…` and the 2026-12-17 snapshot: gcc-11 `11.4.0-1ubuntu1~22.04.5`, GNU ld 2.38, glibc 2.35, the toolchain the VPS reported |

## Commands

Checkouts at the 001A pins (`rlt-rv` `d432ab1`, `oxilean` `fb610ff`). In containers the checkouts were mounted
read-only and OxiLean was cloned inside the container first.

```sh
sh backends/nanoda/build.sh pinned OUT                              # in rlt-rv; E01, E05, E07, E09
RUSTUP_TOOLCHAIN=1.97.0  bash rlt-oxi-001/baseline.sh OUT --skip-tests   # in oxilean; E02, E04, E06, E08, E10
RUSTUP_TOOLCHAIN=1.100.0 bash rlt-oxi-001/baseline.sh OUT --skip-tests   # E03, E11
CARGO_ENCODED_RUSTFLAGS= sh backends/nanoda/build.sh pinned OUT      # E12
CARGO_PROFILE_RELEASE_DEBUG=1 sh backends/nanoda/build.sh pinned OUT # E13
RUSTUP_TOOLCHAIN=1.100.0 sh backends/nanoda/build.sh pinned OUT      # E14: refused by the script
```

Image for `jammy-emulation`:

```sh
docker build --build-arg BASE=ubuntu:22.04@sha256:f8094bc50f643efc04935a4bc01e4050c7e117cfaefc6653c8215aa876f7762f \
  --build-arg APT_SNAPSHOT=20261217T000000Z -t rlt-leanqec-r1:jammy-emulation research/rlt-leanqec-contrib-001a-r1/container
```

## What the experiments show

| Question | Experiments | Answer |
|---|---|---|
| Does the 001A recipe reproduce the registered digests on a 001A-type machine? | E01, E02 | yes, both |
| Does the pinned container reproduce them? | E07, E08 | yes, both |
| Can the VPS digests be produced on purpose? | E09, E11 | yes, both, byte for byte |
| Does the Rust toolchain change OxiLean? | E02 vs E03, E10 vs E11 | yes: 20 sections differ (code generation) |
| Does Ubuntu 22.04 change the executables with Rust 1.97.0? | E01 vs E09, E02 vs E10 | yes, in `.comment` and `.note.gnu.build-id` only; every loadable section is identical |
| Does a minor Ubuntu 24.04 update change them? | E01 vs E05, E02 vs E06 | yes, the same two sections: the gcc-13 security update `~24.04.2` (published between the 2026-12-01 and 2026-12-15 snapshots) changes the `GCC:` string |
| Does the build path or a cached `target/` matter? | E04 (other path, cache from a 1.100.0 build); E01 vs E07 (different temporary paths) | no |
| Do environment variables matter? | E12, E13 | yes, when set: `CARGO_ENCODED_RUSTFLAGS` overrides the scripts' path remapping, `CARGO_PROFILE_*` changes the profile. Not shown to have been set on the VPS |
| Which objects carry the `GCC:` string? | `crt_object_comments_host_noble` | `crtbeginS.o` and `crtendS.o` (package libgcc-N-dev). `Scrt1.o`, `crti.o`, `crtn.o` carry none |
| Does GNU ld matter? | `.comment` of every build | no: rustc 1.97.0 links with its bundled rust-lld (`Linker: LLD 22.1.6`) |
