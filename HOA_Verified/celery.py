from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from decouple import config


# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'HOA_Verified.settings')

app = Celery('HOA_Verified')

# Using Redis as the broker (update this line)
app.conf.update(
    broker_url="redis://redis:6379/1",  # 'redis' is the container name or host
    result_backend="redis://redis:6379/2",  # Redis result backend
    accept_content=['json'],  # Accept only JSON serialized tasks
    task_serializer='json',  # Serialize tasks as JSON
    result_serializer='json',  # Serialize results as JSON
    timezone='UTC',  # Default timezone
    enable_utc=True,  # Enable UTC timezone
    broker_transport_options={
        'retry_on_timeout': True,
        'max_retries': 5,  # Set the number of retries for Redis connection
        'visibility_timeout': 3600,  # Optional: task visibility timeout
    }
)

# Use the settings from Django (if you still want to load other Celery settings from Django)
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django app configs.
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print('Request: {0!r}'.format(self.request))