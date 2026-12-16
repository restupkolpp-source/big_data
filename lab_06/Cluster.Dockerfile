FROM alpine/helm:3.17.2 AS helm
FROM docker:27-cli
COPY --from=helm /usr/bin/helm /usr/local/bin/helm
RUN apk add --no-cache curl bash python3
RUN curl -fsSL --retry 3 https://kind.sigs.k8s.io/dl/v0.27.0/kind-linux-amd64 -o /usr/local/bin/kind && chmod +x /usr/local/bin/kind
RUN curl -fsSL --retry 3 https://dl.k8s.io/release/v1.32.2/bin/linux/amd64/kubectl -o /usr/local/bin/kubectl && chmod +x /usr/local/bin/kubectl
WORKDIR /lab
ENV KIND_EXPERIMENTAL_DOCKER_NETWORK=accidents06
ENTRYPOINT ["bash"]
