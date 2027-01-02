FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS base

# Cross-compile the upstream source with locked, patched Go dependencies.
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS git-lfs
ARG TARGETARCH
WORKDIR /src
ADD --checksum=sha256:6ab3e7ffa03014f3ca574f06c1df835ccf9e8c079a3c5c1134b95bdff9c106c0 https://codeload.github.com/git-lfs/git-lfs/tar.gz/refs/tags/v3.8.1 /tmp/source.tar.gz
RUN tar -xzf /tmp/source.tar.gz --strip-components=1 -C /src
COPY git-lfs/go.mod git-lfs/go.sum ./
RUN go mod download && go mod verify
RUN --network=none CGO_ENABLED=0 GOOS=linux GOARCH=$TARGETARCH GOTOOLCHAIN=local \
    go build -mod=readonly -trimpath -buildvcs=false \
    -ldflags="-s -w -X github.com/git-lfs/git-lfs/v3/config.Vendor=Simplarix" -o /git-lfs .

FROM base AS npm

RUN apt-get update \
    && apt-get install -y --no-install-recommends patch \
    && rm -rf /var/lib/apt/lists/*

ADD --checksum=sha256:ee5fc68e724c4bdba38db9d96d9c661d4e736e4be7001ae44d2fbbaa52159514 https://registry.npmjs.org/npm/-/npm-11.21.3.tgz /tmp/npm.tar.gz
ADD --checksum=sha256:ec9d0170c69c3818bb0b3216105076fb4d74bf53de0bc7706b2b31d25d028b76 https://registry.npmjs.org/tar/-/tar-8.2.1.tgz /tmp/tar.tar.gz
COPY npm-security.patch npm-init-template.cjs /tmp/

RUN --network=none set -eu; \
    mkdir /npm; \
    tar -xzf /tmp/npm.tar.gz -C /npm --strip-components=1 --no-same-owner; \
    cd /npm; \
    patch --batch --forward --fuzz=0 -p1 < /tmp/npm-security.patch; \
    install -m 644 /tmp/npm-init-template.cjs node_modules/init-package-json/lib/runner-init-template.cjs; \
    rm -rf node_modules/promzard node_modules/tar; \
    mkdir node_modules/tar; \
    tar -xzf /tmp/tar.tar.gz -C node_modules/tar --strip-components=1 --no-same-owner

FROM base AS downloads

ARG TARGETARCH
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl python3 xz-utils \
    && rm -rf /var/lib/apt/lists/*

RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) arch=x64; runner_sha=54f810059f43463d2caf9d57fec2fc04fab8f57fd207c6d77be57ff7f07ba11f; node_sha=e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17 ;; \
      arm64) arch=arm64; runner_sha=e281e58381a03c67a5f4387b0323ac57c879e24872a46e14570b1ef0690f49d0; node_sha=1d72b6c0f94bed300f455af7a57c373b1b899cf6768c51176b336a200db5de31 ;; \
      *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    runner=2.339.1; node=24.24.0; \
    curl -fsSL --retry 3 -o /tmp/runner.tar.gz "https://github.com/actions/runner/releases/download/v${runner}/actions-runner-linux-${arch}-${runner}.tar.gz"; \
    curl -fsSL --retry 3 -o /tmp/node.tar.xz "https://nodejs.org/dist/v${node}/node-v${node}-linux-${arch}.tar.xz"; \
    printf '%s  %s\n' "$runner_sha" /tmp/runner.tar.gz "$node_sha" /tmp/node.tar.xz | sha256sum -c -; \
    mkdir /actions-runner; \
    tar -xzf /tmp/runner.tar.gz -C /actions-runner --no-same-owner; \
    rm -rf /actions-runner/externals/node20 /actions-runner/externals/node24 /actions-runner/externals/node24_alpine /actions-runner/externals/node20_alpine; \
    mkdir /actions-runner/externals/node24; \
    tar -xJf /tmp/node.tar.xz -C /actions-runner/externals/node24 --strip-components=1 --no-same-owner; \
    rm -rf /actions-runner/externals/node24/lib/node_modules/npm; \
    printf 'v%s\n' "$node" > /runner-node-version

FROM base

LABEL org.opencontainers.image.source="https://github.com/Simplarix/dokploy-actions-runner"

RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl git jq libgcc-s1 libgssapi-krb5-2 \
        libicu74 liblttng-ust1t64 libssl3t64 libstdc++6 procps python3 sudo tini \
        unzip xz-utils zip zlib1g \
    && rm -rf /var/lib/apt/lists/* \
    && printf '%s\n' 'runner ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/runner \
    && chmod 0440 /etc/sudoers.d/runner \
    && visudo -cf /etc/sudoers.d/runner \
    && useradd --create-home --uid 1001 --shell /bin/bash runner \
    && install -d -o runner -g runner /actions-runner /_work /opt/hostedtoolcache

COPY --from=downloads /actions-runner/ /actions-runner/
COPY --from=npm /npm/ /actions-runner/externals/node24/lib/node_modules/npm/
COPY --from=git-lfs /git-lfs /usr/local/bin/git-lfs
COPY --from=git-lfs /src/LICENSE.md /usr/local/share/doc/git-lfs/LICENSE.md
COPY --from=downloads /runner-node-version /etc/runner-node-version
COPY --chmod=755 entrypoint.sh token.sh /
RUN chown runner:runner /actions-runner

ENV PATH=/actions-runner/externals/node24/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    HOME=/home/runner \
    AGENT_TOOLSDIRECTORY=/opt/hostedtoolcache
WORKDIR /actions-runner
USER runner
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
CMD ["./bin/Runner.Listener", "run", "--startuptype", "service"]
