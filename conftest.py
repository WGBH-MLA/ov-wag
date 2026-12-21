from os import environ as env

env['DJANGO_SETTINGS_MODULE'] = 'ov_wag.settings.test'
env['DB_HOST'] = 'localhost'
env['DB_PORT'] = '5432'
env['DB_NAME'] = 'ov'
env['DB_USER'] = 'postgres'
env['DB_PASSWORD'] = 'postgres'
