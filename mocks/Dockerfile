FROM python:3.13-slim
RUN pip install --no-cache-dir fastapi==0.165.2 uvicorn==0.56.0
WORKDIR /srv
COPY app.py .
COPY feeds feeds
EXPOSE 8100
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8100"]
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 \
    /lambda-adapter /opt/extensions/lambda-adapter
ENV AWS_LWA_PORT=8100 \
    AWS_LWA_READINESS_CHECK_PATH=/health \
    AWS_LWA_INVOKE_MODE=response_stream \
    PYTHONUNBUFFERED=1
