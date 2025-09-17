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
import re
import requests
import base64
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

class WhatsappSendMessage(models.TransientModel):
    """Este modelo se utiliza para enviar mensajes de WhatsApp a través de Odoo."""
    _name = 'whatsapp.send.message'
    _description = "Enviar Whatsapp Mensagem"

    user_id = fields.Many2one('res.partner', string="Contato", required=True)
    mobile = fields.Char(related='user_id.mobile', required=True, string="Número do WhatsApp")
    message = fields.Text(string="Mensagem", required=True)
    attachment_ids = fields.Many2many('ir.attachment', string="Anexar Arquivo")

    @api.constrains('mobile')
    def _check_mobile_format(self):
        """Valida el formato del número de móvil"""
        for record in self:
            if record.mobile:
                # Eliminar todos los caracteres no numéricos
                clean_number = re.sub(r'[^0-9]', '', record.mobile)
                if len(clean_number) < 10:
                    raise ValidationError(_("O número de telefone deve ter pelo menos 10 dígitos"))

    def check_whatsapp_account(self):
        """Verifica si hay una cuenta de WhatsApp configurada"""
        company = self.env.user.company_id
        if not company.evolution_api_url or not company.evolution_global_token or not company.evolution_api_instance:
            raise UserError(_("Configuração da API Evolution incompleta na empresa"))

    def prepare_media(self, attachment, message_text):
        """Prepara archivos y texto para la API de WhatsApp según la especificación oficial"""
        try:
            # 1. Colectar metadatos básicos
            mime_type = attachment.mimetype
            file_name = attachment.name
            media_type = 'document'
            
            # 2. Determinar tipo de medio correcto
            type_mapping = {
                'image': ['image/jpeg', 'image/png', 'image/webp', 'image/gif'],
                'video': ['video/mp4', 'video/3gp', 'video/avi', 'video/mov'],
                'audio': ['audio/mp3', 'audio/wav', 'audio/ogg', 'audio/m4a'],
                'document': ['application/pdf', 'text/plain', 'application/msword', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']
            }
            
            for key, types in type_mapping.items():
                if mime_type in types:
                    media_type = key
                    break

            # 3. Preparar contenido de la media
            if attachment.url:
                media_content = attachment.url
                _logger.info(f"Usando URL: {media_content[:50]}...")
            else:
                # Datos en base64 SIN prefijo data URI
                media_content = attachment.datas.decode('utf-8')
                _logger.debug(f"Base64 generado: {media_content[:30]}...")

            # 4. Validar formato final
            if not (media_content.startswith('http') or len(media_content) > 256):
                raise ValueError("Formato de media inválido")

            # Retornar la media y el texto (mensaje)
            return {
                "media": media_content,  # Solo base64 o URL
                "mediatype": media_type,
                "mimetype": mime_type,
                "fileName": file_name,
                "caption": message_text  # Colocando el texto de la mensaje en caption
            }

        except Exception as e:
            _logger.error(f"Falha na preparação: {str(e)}")
            return None

    def action_send_message(self):
        """Envía el mensaje usando Evolution API"""
        self.ensure_one()
        
        if not self.mobile:
            raise ValidationError(_("❌ Número de telefone é obrigatório"))
        
        if not self.message:
            raise ValidationError(_("❌ Mensagem é obrigatória"))
        
        company = self.env.company
        if not company.evolution_api_url or not company.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        # Buscar la cuenta WhatsApp activa
        whatsapp_account = self.env['blue.whatsapp.account'].search([
            ('company_id', '=', company.id),
            ('active', '=', True)
        ], limit=1)
        
        if not whatsapp_account:
            raise UserError(_("❌ Nenhuma conta WhatsApp configurada para esta empresa"))
        
        if not whatsapp_account.evolution_instance_id:
            raise UserError(_("❌ A instância WhatsApp não foi sincronizada.\n\nUse 'Sincronizar Instância' na conta WhatsApp primeiro."))
        
        try:
            # Preparar el número de teléfono
            phone_number = self.mobile.replace('+', '').replace(' ', '').replace('-', '')
            
            # Enviar mensaje usando el nuevo método
            result = whatsapp_account.action_send_message_via_webhook(
                phone_number=phone_number,
                message_text=self.message,
                media_url=self.attachment_ids[0].url if self.attachment_ids else None
            )
            
            # Crear registro de mensaje
            try:
                message_data = {
                    'partner_id': self.partner_id.id,
                    'message': self.message,
                    'whatsapp_account_id': whatsapp_account.id,
                    'reference': self.reference,
                    'user_id': self.user_id.id,
                    'state': 'sent',
                    'sent_at': fields.Datetime.now(),
                }
                
                # Agregar campo mobile si existe
                if hasattr(self.env['blue.whatsapp.message'], 'mobile'):
                    message_data['mobile'] = self.mobile
                
                message_record = self.env['blue.whatsapp.message'].create(message_data)
                _logger.info("Mensagem de correo criada: %s", message_record.id)
                
            except Exception as e:
                _logger.error("Erro ao criar registro de mensagem: %s", str(e))
                # No fallar si hay error al crear el registro
            
            # Mostrar notificación de éxito
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Mensagem Enviada'),
                    'message': _('✅ Mensagem enviada com sucesso!\n\nResultado: %s') % str(result),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            _logger.error("Erro ao enviar mensagem: %s", str(e))
            raise UserError(_("❌ Erro ao enviar mensagem: %s") % str(e))

