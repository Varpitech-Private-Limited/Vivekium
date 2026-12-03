# Placeholder application image for the rebuild (phase 2). One image serves the api, web and worker
# Lambda functions and the ECS media task.
FROM public.ecr.aws/lambda/python:3.15-arm64@sha256:adcb139bbce465d473a4f6f0345cbc59f251b299ecfaed6256522531f63f1810

# The base image lags the distribution's security fixes, and pip (with the
# libraries it bundles) is needed only to build, never to run.
RUN dnf -y upgrade --refresh --releasever=latest \
    && dnf clean all \
    && rm -rf /var/cache/dnf

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements.txt --target "${LAMBDA_TASK_ROOT}" \
    && rm /tmp/requirements.txt \
    && python -m pip uninstall -y pip setuptools

# Aurora presents a certificate from the Amazon RDS CA, which is not in the system trust store.
ADD https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem ${LAMBDA_TASK_ROOT}/rds-global-bundle.pem

COPY handler.py ${LAMBDA_TASK_ROOT}/

# Lambda already runs images as an unprivileged user; ECS honours this line for the media task.
USER 1000:1000

CMD ["handler.api"]
