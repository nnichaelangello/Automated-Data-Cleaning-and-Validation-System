FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV FORMA_BIND_ADDRESS=0.0.0.0
EXPOSE 8765
ENTRYPOINT ["python", "pipeline.py"]
CMD ["--studio"]
