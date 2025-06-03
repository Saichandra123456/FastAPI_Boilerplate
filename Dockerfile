FROM python:3.9.4-buster

WORKDIR /app

COPY . /app

COPY requirements.txt /app

RUN pip install -r requirements.txt --no-cache-dir

# EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]