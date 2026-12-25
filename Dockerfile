# Airflow image for the planning pipeline (docs: Airflow Docker image, "Extending the image")
FROM apache/airflow:3.4.0

# System libraries: LightGBM needs libgomp1; the SQL Server driver that dbt uses needs the other three
USER root
RUN apt-get update \
  && apt-get install -y --no-install-recommends libgomp1 libltdl7 libkrb5-3 libgssapi-krb5-2 \
  && apt-get autoremove -yqq --purge \
  && apt-get clean \
  && rm -rf /var/lib/apt/lists/*
USER airflow

# The pipeline's packages get their own environment, like fpct on the laptop,
# so they can't clash with the package versions Airflow pins
COPY requirements.txt /
RUN python -m venv /opt/airflow/venv \
    && /opt/airflow/venv/bin/pip install --no-cache-dir -r /requirements.txt