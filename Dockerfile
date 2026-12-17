FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd -u 10001 -m web && install -d -o web -m 700 /app/.local
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER web
CMD ["sh","-ec","umask 077; python manage.py migrate --noinput && python manage.py seed && exec waitress-serve --listen=0.0.0.0:8000 pizza.wsgi:application"]
