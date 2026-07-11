FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive

WORKDIR /app

RUN apt-get update \
		&& apt-get install -y --no-install-recommends curl gnupg apt-transport-https unixodbc-dev ca-certificates \
		&& mkdir -p /etc/apt/keyrings \
		&& curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
		&& curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list \
			> /etc/apt/sources.list.d/mssql-release.list \
		&& apt-get update \
		&& ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
		&& rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

EXPOSE 8000

CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8000"]
