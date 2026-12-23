import logging
from django.apps import AppConfig
from django.conf import settings

logger = logging.getLogger(__name__)


class SalesConfig(AppConfig):
    name = 'sales'

    def ready(self):
        if settings.RESEND_API_KEY:
            logger.info('Correo configurado con Resend (HTTPS).')
        elif settings.EMAIL_HOST:
            logger.info('Correo configurado con SMTP (%s).', settings.EMAIL_HOST)
        else:
            logger.warning('SIN proveedor de correo: RESEND_API_KEY y EMAIL_HOST están vacíos; las facturas NO se enviarán.')
