FROM ubuntu:focal

RUN apt-get update \
    && apt-get install -y \
    net-tools \
    iputils-ping \
    iproute2 \
    python3 \
    python3-pip \
    && apt-get autoremove

# Set the working directory to /app
WORKDIR /app

# Copy the current directory contents into the container at /app
COPY pyproject.toml README.md ./
COPY covid_client ./covid_client
COPY run.py ./
COPY tests ./tests

RUN pip install --upgrade pip

EXPOSE 5000

CMD ["python3", "run.py"]
