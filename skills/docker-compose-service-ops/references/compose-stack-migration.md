# Porting a compose stack into a convention-bound deployment repo

Moving a service stack from a development project into a customer deployment
repo. The target repo's conventions win — you are not copying the source
project's layout.

## 1. Read the target's conventions first

Before writing anything, establish:

- which directory holds GLOBAL config (read directly by every service)
- which directory holds PER-SERVICE files (initialized into a runtime dir at install)
- which single file the installer actually consumes
- how images arrive: pre-built tar, or `build:` at install time
- how the entry script invokes compose (one file per service? multi-service? `-p` project names?)

Mirror what the target's EXISTING services already do. A new service that
looks like it "belongs at the package root" still goes where the other
services' files live.

## 2. Multi-service vs one-file-per-service

Decide by reading the entry script's compose invocation, not by the source
project's layout. A repo that loops

    docker-compose -f docker-compose-<name>.yml -p <name> up -d

over a name list can host a multi-service file as long as that filename is
in the list and `-p` matches it.

`depends_on` works BETWEEN services in one file. It cannot express a
dependency ACROSS files — for that, either put the services in one file or
use a staged start script.

## 3. Replace build with pre-built images

Remove `build:` sections and pin image tags. Ship the delivery path for the
tar alongside.

Pitfall: the source project's own compose file may not parse standalone. A
variable with no default (typically a host model dir) makes
`docker compose build` fail with `1 error(s) decoding` before any build
starts. Supply a placeholder for variables that only affect runtime mounts:

    export HPS_VLM_MODEL_HOST_DIR=${HPS_VLM_MODEL_HOST_DIR:-/tmp/placeholder}

## 4. Build machine vs target machine

Typical split: build on a machine with the sources, ship a tar, load on the
target.

```bash
# build machine
docker compose build
docker save -o <out>.tar <image-a> <image-b>

# target machine
docker load -i <out>.tar
```

Pitfall: check whether the commits you need exist on the SOURCE's remote
before cloning to build. `git log origin/<branch>..HEAD` lists unpushed
commits; if the feature being ported lives only there, a fresh clone yields
images missing that feature. Build from the local checkout, then verify the
artifact actually contains the feature (e.g. grep the image for the new
config or file).

Pitfall: the build script must also ensure the tar is self-sufficient. If
the compose file references a public base image, either include it in the
tar (`INCLUDE_BASE=1`) or the target needs network access it may not have.

## 5. Verify the tar round-trip

Do not trust that `docker save` produced a complete artifact.

```bash
# on the target, after removing the images
docker image rm <image-a>
docker load -i <out>.tar
docker images | grep <image-a>
docker compose up -d
```

Then check the stack actually works: hit the service's health endpoint and a
real request. A tar that loads but whose stack cannot serve is not a
verified deliverable.

## 6. Model / runtime assets

Model downloads are a separate delivery axis from images. Provide a fetch
script that:

- downloads to a configurable target (default + `--target` override)
- verifies with sha256
- fails loudly when a file is missing rather than continuing

Keep the download script separate from the image build script: models are
large and often downloaded on the target with network access, while images
are built elsewhere.

## 7. Config placement

Per-service runtime config goes into the target's per-service source
directory; the install script copies it into the runtime config dir,
matching how the target repo already initializes its other services.

Model DEFINITION files (inference descriptors, metadata) belong with that
per-service config, not in a separate ad-hoc models/ directory at the
package root — the target repo's habit is `conf/<service>/`.

Pitfall: creating a second copy of a global config file with a variant
suffix (e.g. `<name>.<variant>.unify`) to hold one service's alternate
values. Global config is global — a variant file is dead weight nothing
reads, and it drifts out of sync. Alternate values belong as additional KEYS
inside the one global file.

## 8. Entry script integration

Add the new stack to the entry script's service list so it participates in
the standard start/stop/status lifecycle, instead of requiring a separate
command. Keep the compose invocation consistent with the other services.

## 9. Documentation

Ship a README next to the deployment package covering: build, load, deploy,
model preparation, and how the new address keys appear in the global config.
The address-key table is the contract with the consuming services — see
`release-branch-feature-porting` for the cross-repo key-name verification.
