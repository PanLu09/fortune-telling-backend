# build the project docker image
FROM python:3.13-slim

ARG OPENAI_BASE_URL
ARG OPENAI_API_KEY
ARG DATABASE_URL

WORKDIR /app

# Install system dependencies for OpenCV
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements.txt first to leverage Docker cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy rest of the application
COPY . .

# Create necessary directories
RUN mkdir -p logs

# Make sure assets directory is included
VOLUME /app/assets

ENV OPENAI_API_KEY=$OPENAI_API_KEY
ENV OPENAI_BASE_URL=$OPENAI_BASE_URL
ENV DATABASE_URL=$DATABASE_URL

# Expose the port
EXPOSE 80

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "80"]