# -*- coding: utf-8 -*-
#############################################################################
#
#    BlueConnect Solutions Ltda.
#
#    Copyright (C) 2024-TODAY BlueConnect Solutions (<https://www.conexaoazul.com>)
#    Author: Diego Santos (diego.blueconenct@gmail.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################

import json
import logging
from odoo import http
from odoo.http import request
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)

class EvolutionWebhookController(http.Controller):
    """Controlador para manejar webhooks de la API Evolution"""

    @http.route('/evolution/webhook', type='json', auth='public', methods=['POST'], csrf=False)
    def receive_webhook(self):
        """Recibe y procesa webhooks de la API Evolution"""
        try:
            payload = request.jsonrequest
            _logger.info(f"Received Evolution Webhook: {json.dumps(payload, indent=4)}")
            
            instance_id = payload.get('instance_id')
            event_type = payload.get('event_type')
            event_data = payload.get('event_data', {})
            
            if not instance_id:
                raise ValidationError("instance_id is required in webhook payload")
            
            if not event_type:
                raise ValidationError("event_type is required in webhook payload")
            
            # Buscar la cuenta de WhatsApp asociada
            account = request.env['blue.whatsapp.account'].sudo().search([
                ('evolution_instance_id', '=', instance_id)
            ], limit=1)
            
            if not account:
                _logger.warning(f"Instance with ID {instance_id} not found in any WhatsApp account")
                return {'status': 'warning', 'message': f'Instance {instance_id} not found'}

            # Procesar eventos según su tipo
            try:
                if event_type == 'application.startup':
                    self._handle_application_startup(account, event_data)
                elif event_type == 'qrcode.updated':
                    self._handle_qrcode_update(account, event_data)
                elif event_type == 'connection.update':
                    self._handle_connection_update(account, event_data)
                elif event_type == 'messages.upsert':
                    self._handle_message_upsert(account, event_data)
                elif event_type == 'messages.update':
                    self._handle_message_update(account, event_data)
                elif event_type == 'messages.delete':
                    self._handle_message_delete(account, event_data)
                elif event_type == 'new.jwt':
                    self._handle_new_jwt(account, event_data)
                else:
                    _logger.info(f"Unhandled event type: {event_type}")
                    
            except Exception as e:
                _logger.error(f"Error processing event {event_type}: {str(e)}")
                return {'status': 'error', 'message': f'Error processing event: {str(e)}'}
            
            return {'status': 'success', 'message': 'Webhook processed successfully'}

        except ValidationError as e:
            _logger.error(f"ValidationError: {str(e)}")
            return {'status': 'error', 'message': str(e)}
        except Exception as e:
            _logger.error(f"Exception in Evolution Webhook processing: {str(e)}")
            return {'status': 'error', 'message': 'Internal Server Error'}

    def _handle_application_startup(self, account, event_data):
        """Maneja el evento de inicio de aplicación"""
        try:
            account.evolution_instance_status = 'running'
            _logger.info(f"Application startup handled for instance {account.evolution_instance_id}")
        except Exception as e:
            _logger.error(f"Error handling application startup: {str(e)}")
            raise

    def _handle_qrcode_update(self, account, event_data):
        """Maneja la actualización del código QR"""
        try:
            qrcode_data = event_data.get('qrcode')
            if qrcode_data:
                # Aquí podrías almacenar el código QR si es necesario
                _logger.info(f"QR code updated for instance {account.evolution_instance_id}")
            else:
                _logger.warning("QR code data not found in event")
        except Exception as e:
            _logger.error(f"Error handling QR code update: {str(e)}")
            raise

    def _handle_connection_update(self, account, event_data):
        """Maneja la actualización del estado de conexión"""
        try:
            status = event_data.get('status')
            if status:
                account.evolution_instance_status = status
                _logger.info(f"Connection status updated to {status} for instance {account.evolution_instance_id}")
            else:
                _logger.warning("Status not found in connection update event")
        except Exception as e:
            _logger.error(f"Error handling connection update: {str(e)}")
            raise

    def _handle_message_upsert(self, account, event_data):
        """Maneja la inserción/actualización de mensajes"""
        try:
            _logger.info(f"Handling message upsert for account {account.id}")
            # Aquí implementarías la lógica para manejar nuevos mensajes
            # Por ejemplo, crear registros en blue.whatsapp.message
        except Exception as e:
            _logger.error(f"Error handling message upsert: {str(e)}")
            raise

    def _handle_message_update(self, account, event_data):
        """Maneja la actualización de mensajes"""
        try:
            _logger.info(f"Handling message update for account {account.id}")
            # Implementar lógica para actualizar mensajes existentes
        except Exception as e:
            _logger.error(f"Error handling message update: {str(e)}")
            raise

    def _handle_message_delete(self, account, event_data):
        """Maneja la eliminación de mensajes"""
        try:
            _logger.info(f"Handling message deletion for account {account.id}")
            # Implementar lógica para marcar mensajes como eliminados
        except Exception as e:
            _logger.error(f"Error handling message deletion: {str(e)}")
            raise

    def _handle_new_jwt(self, account, event_data):
        """Maneja la recepción de nuevos tokens JWT"""
        try:
            jwt_token = event_data.get('jwt')
            if jwt_token:
                # Aquí podrías almacenar el token JWT si es necesario
                _logger.info(f"JWT token updated for instance {account.evolution_instance_id}")
            else:
                _logger.warning("JWT token not found in event")
        except Exception as e:
            _logger.error(f"Error handling new JWT: {str(e)}")
            raise

    @http.route('/evolution/test_connection', type='http', auth='user')
    def test_connection(self):
        """Ruta simple para probar la conexión y asegurar que el servidor sea accesible"""
        try:
            return """
            <html>
                <head><title>Evolution API Webhook Test</title></head>
                <body>
                    <h1>✅ Evolution API Webhook está funcionando correctamente</h1>
                    <p>El servidor está accesible y procesando webhooks.</p>
                    <p>Timestamp: {}</p>
                </body>
            </html>
            """.format(request.env['ir.datetime'].now())
        except Exception as e:
            return f"Error: {str(e)}"

    @http.route('/evolution/health', type='http', auth='public')
    def health_check(self):
        """Endpoint de salud para monitoreo"""
        try:
            # Verificar que el modelo esté disponible
            account_count = request.env['blue.whatsapp.account'].sudo().search_count([])
            
            return json.dumps({
                'status': 'healthy',
                'timestamp': request.env['ir.datetime'].now().isoformat(),
                'accounts_count': account_count,
                'message': 'Evolution API integration is working correctly'
            })
        except Exception as e:
            _logger.error(f"Health check failed: {str(e)}")
            return json.dumps({
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': request.env['ir.datetime'].now().isoformat()
            })


