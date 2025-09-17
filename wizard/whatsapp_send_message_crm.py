# -*- coding: utf-8 -*-
import json
import logging
import re
import requests
import base64
from odoo import models, fields
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)
class WhatsappSendMessage(models.TransientModel):
    """Este modelo é usado para enviar mensagens do WhatsApp através do Odoo."""
    _name = 'whatsapp.send.message.crm'
    _description = "Whatsapp Wizard"

    lead_id = fields.Many2one('crm.lead', string="Lead")
    mobile = fields.Char(related='lead_id.mobile', required=True, string="Número do WhatsApp")
    message = fields.Text(string="Mensagem", required=True)
    attachments_ids = fields.Many2many('ir.attachment', string="Anexar Arquivo")

    def check_whatsapp_account(self):
        pass

    def prepare_media(self, attachment, message_text):
        """Prepara arquivos e texto para API do WhatsApp de acordo com a especificação oficial"""
        try:
            mime_type = attachment.mimetype
            file_name = attachment.name
            media_type = 'document'

            # Determinar tipo de mídia
            type_mapping = {
                'image': ['image/jpeg', 'image/png', 'image/webp'],
                'video': ['video/mp4', 'video/3gp'],
                'document': ['application/pdf', 'text/plain']
            }
            for key, types in type_mapping.items():
                if mime_type in types:
                    media_type = key
                    break

            # Preparar conteúdo da mídia
            if attachment.url:
                media_content = attachment.url
            else:
                media_content = attachment.datas.decode('utf-8')

            if not (media_content.startswith('http') or len(media_content) > 256):
                raise ValueError("Formato de mídia inválido")

            return {
                "media": media_content,
                "mediatype": media_type,
                "mimetype": mime_type,
                "fileName": file_name,
                "caption": message_text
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
                    'partner_id': self.lead_id.partner_id.id,
                    'message': self.message,
                    'whatsapp_account_id': whatsapp_account.id,
                    'reference': self.id,
                    'user_id': self.env.user.id,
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
