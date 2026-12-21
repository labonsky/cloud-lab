# BASE is the Glance API image Kolla already runs, given by digest.
ARG BASE
FROM ${BASE}
ARG RELEASE
ARG REVISION
ARG PATCH=""
USER root
RUN . /etc/os-release && test "$ID:$VERSION_ID" = "debian:13"
RUN if [ -n "$PATCH" ]; then /var/lib/kolla/venv/bin/pip install --no-cache-dir --no-deps "$PATCH"; fi \
    && /var/lib/kolla/venv/bin/python -c 'import glance' \
    && echo "$RELEASE" > /etc/lab-release
USER glance
LABEL org.opencontainers.image.version="${RELEASE}" org.opencontainers.image.revision="${REVISION}"
