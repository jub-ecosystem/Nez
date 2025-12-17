FROM python:3.11-slim

WORKDIR /app

# Copy package files first for better caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Install Docker CLI so the container can run `docker` when the host socket is mounted
RUN apt-get update \
	&& apt-get install -y --no-install-recommends docker.io \
	&& rm -rf /var/lib/apt/lists/*

# Copy rest of the source
COPY . /app

EXPOSE 8080

CMD ["python", "webapp.py"]
