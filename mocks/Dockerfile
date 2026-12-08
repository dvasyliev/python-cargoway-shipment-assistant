FROM python:3.13-slim
RUN pip install --no-cache-dir fastapi==0.165.2 uvicorn==0.56.0
WORKDIR /srv
COPY app.py .
COPY feeds feeds
EXPOSE 8100
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8100"]
