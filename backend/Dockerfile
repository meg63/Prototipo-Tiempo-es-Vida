FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Archivos estáticos del admin, servidos por WhiteNoise cuando DJANGO_DEBUG=False.
RUN python manage.py collectstatic --noinput

# Producción (Cloud Run inyecta PORT). docker-compose reemplaza este comando por runserver.
CMD exec gunicorn core.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 8 --timeout 0
