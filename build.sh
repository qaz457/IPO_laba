#!/usr/bin/env bash
# Render запускает этот скрипт при каждом деплое (Build Command: ./build.sh)

set -o errexit  # остановить при любой ошибке

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py shell -c "
from myapp.models import Product
if not Product.objects.exists():
    from django.core.management import call_command
    call_command('loaddata', 'initial_data.json')
    print('Fixtures loaded')
else:
    print('DB already has data, skipping fixtures')
"
python manage.py shell -c "
import os
from django.contrib.auth.models import User
u = os.environ.get('DJANGO_SUPERUSER_USERNAME', 'admin')
p = os.environ.get('DJANGO_SUPERUSER_PASSWORD', '')
e = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')
if p and not User.objects.filter(username=u).exists():
    User.objects.create_superuser(u, e, p)
"
python manage.py shell -c "
from django.contrib.auth.models import User
u = User.objects.filter(username='admin').first()
if u and not u.email:
    u.email = 'musik.09@list.ru'
    u.save()
    print('Email updated')
"