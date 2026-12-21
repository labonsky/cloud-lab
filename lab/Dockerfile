# Supply the running Debian Kolla Glance API image by immutable digest.
ARG BASE
FROM ${BASE}
ARG REVISION
LABEL org.opencontainers.image.revision="${REVISION}"
RUN . /etc/os-release && test "$ID:$VERSION_ID" = "debian:13" && /var/lib/kolla/venv/bin/python -c 'from importlib.metadata import version; print(version("glance"))'
